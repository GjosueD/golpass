from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import func, select

from app.base_datos import motor
from app.modelos import boletos, compras, partidos, usuarios
from app.seguridad.sesiones import (
    COOKIE, autenticar, cerrar_sesion, exigir_rol, sesion_actual,
)

router = APIRouter(prefix="/api", tags=["Acceso"])


class Credenciales(BaseModel):
    correo: str = Field(min_length=1, max_length=254)
    clave: SecretStr = Field(min_length=1, max_length=256)


@router.post("/sesion", summary="Iniciar sesiÃ³n")
def entrar(datos: Credenciales, response: Response):
    return autenticar(datos.correo, datos.clave.get_secret_value(), response)


@router.delete("/sesion", status_code=204, summary="Cerrar sesiÃ³n")
def salir(cuenta=Depends(sesion_actual)):
    cerrar_sesion(cuenta["sesion_id"])
    respuesta = Response(status_code=204)
    respuesta.delete_cookie(COOKIE)
    return respuesta


@router.get("/sesion", summary="Consultar mi cuenta")
def perfil(cuenta=Depends(sesion_actual)):
    return {campo: cuenta[campo] for campo in ("nombre", "correo", "rol")}


@router.get("/aficionado", summary="Consultar mi nÃºmero de entradas")
def aficionado(cuenta=Depends(exigir_rol("aficionado"))):
    # Contamos Ãºnicamente los boletos de quien iniciÃ³ sesiÃ³n.
    with motor.connect() as conexion:
        cantidad = conexion.scalar(
            select(func.count()).select_from(boletos.join(compras))
            .where(compras.c.usuario_id == cuenta["id"])
        )
    return {"entradas": cantidad}


@router.get("/administracion", summary="Consultar el resumen de administraciÃ³n")
def administracion(cuenta=Depends(exigir_rol("administrador"))):
    with motor.connect() as conexion:
        return {
            "partidos": conexion.scalar(select(func.count()).select_from(partidos)),
            "aficionados": conexion.scalar(
                select(func.count()).select_from(usuarios).where(usuarios.c.rol == "aficionado")
            ),
        }
