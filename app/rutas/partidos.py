from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.exc import IntegrityError

from app.base_datos import motor
from app.modelos import partidos
from app.seguridad.sesiones import exigir_rol, sesion_actual
from app.servicios.partidos import consultar_cartelera, registrar_partido

router = APIRouter(prefix="/api", tags=["Partidos"])


@router.get("/partidos", summary="Consultar los próximos partidos y sus localidades")
def cartelera(cuenta=Depends(sesion_actual)):
    with motor.connect() as conexion:
        return consultar_cartelera(conexion)


@router.get("/partidos/{partido_id}", summary="Comprobar horario y cupos antes de elegir")
def detalle(partido_id: int = Path(gt=0, le=2_147_483_647), cuenta=Depends(sesion_actual)):
    with motor.connect() as conexion:
        eventos = consultar_cartelera(conexion, partido_id)
        if eventos:
            return eventos[0]
        if conexion.scalar(partidos.select().where(partidos.c.id == partido_id)) is None:
            raise HTTPException(404, "No se encontró el partido.")
        raise HTTPException(409, "El partido ya comenzó. La venta está cerrada.")


class Localidad(BaseModel):
    nombre: Literal["General", "Tribuna", "Palco"]
    precio_centavos: int = Field(gt=0, le=2_147_483_647, strict=True)
    capacidad: int = Field(gt=0, le=2_147_483_647, strict=True)


class Partido(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    local: str = Field(min_length=1, max_length=80)
    visitante: str = Field(min_length=1, max_length=80)
    estadio: str = Field(min_length=1, max_length=120)
    inicio: AwareDatetime
    localidades: list[Localidad] = Field(min_length=3, max_length=3)

    @model_validator(mode="after")
    def comprobar(self):
        if self.inicio <= datetime.now(timezone.utc):
            raise ValueError("La fecha debe ser futura.")
        if self.local.casefold() == self.visitante.casefold():
            raise ValueError("Los equipos deben ser distintos.")
        if len({zona.nombre for zona in self.localidades}) != 3:
            raise ValueError("Indica General, Tribuna y Palco una sola vez.")
        return self


@router.post("/partidos", status_code=201, summary="Registrar un partido como administrador")
def crear_partido(datos: Partido, cuenta=Depends(exigir_rol("administrador"))):
    zonas = [(z.nombre, z.precio_centavos, z.capacidad) for z in datos.localidades]
    try:
        with motor.begin() as conexion:
            partido_id = registrar_partido(
                conexion, datos.local, datos.visitante, datos.estadio, datos.inicio, zonas,
            )
    except IntegrityError as error:
        if getattr(error.orig, "sqlstate", None) != "23505":
            raise
        raise HTTPException(409, "Ya hay un partido en ese estadio a esa hora.") from None
    return {"id": partido_id}
