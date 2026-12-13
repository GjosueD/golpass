from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field

from app.base_datos import motor
from app.repositorios.ventas import CajaPostgres
from app.seguridad.sesiones import exigir_rol
from app.servicios.compras import (
    CompraRechazada, LocalidadInexistente, PagoAprobado, PagoDenegado, Pedido, Recibo, comprar,
)

router = APIRouter(prefix="/api", tags=["Compras"])


class SolicitudCompra(BaseModel):
    model_config = ConfigDict(extra="forbid")
    localidad_id: int = Field(gt=0, le=2_147_483_647, strict=True)
    cantidad: int = Field(gt=0, le=2_147_483_647, strict=True)
    clave_solicitud: UUID
    pago: Literal["aprobado", "rechazado"] = "aprobado"


@router.post(
    "/compras", status_code=201, summary="Comprar entradas con pago simulado",
    responses={200: {"description": "La compra ya se había confirmado"},
               409: {"description": "La compra no se pudo completar"}},
)
def confirmar(datos: SolicitudCompra, response: Response,
              cuenta=Depends(exigir_rol("aficionado"))) -> Recibo:
    pedido = Pedido(cuenta["id"], datos.localidad_id, datos.cantidad, datos.clave_solicitud)
    pago = PagoAprobado() if datos.pago == "aprobado" else PagoDenegado()
    try:
        # Atomicidad. Solo se confirma la venta cuando el pago y todos los boletos
        # están listos. Si algo falla, también se devuelve el cupo descontado.
        with motor.begin() as conexion:
            recibo, nueva = comprar(pedido, CajaPostgres(conexion), pago)
    except LocalidadInexistente as error:
        raise HTTPException(404, str(error)) from None
    except CompraRechazada as error:
        raise HTTPException(409, str(error)) from None
    if not nueva:
        # Solo se guardan compras aprobadas. Un rechazo con la misma clave
        # corresponde a una petición distinta, nunca a un reintento de la anterior.
        if datos.pago != "aprobado":
            raise HTTPException(409, "Este intento ya corresponde a otra compra.")
        response.status_code = 200
    return recibo
