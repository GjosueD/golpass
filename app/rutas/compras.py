from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field

from app.base_datos import motor
from app.observabilidad.trazas import anotar_venta, paso
from app.repositorios.ventas import CajaPostgres
from app.seguridad.sesiones import exigir_rol
from app.servicios.compras import (
    CompraRechazada, PagoAprobado, PagoDenegado, Pedido, Recibo, comprar,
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
    anotar_venta(cantidad=pedido.cantidad, localidad_id=pedido.localidad_id)
    # Atomicidad. Solo se confirma la venta cuando el pago y todos los boletos
    # están listos. Si algo falla, también se devuelve el cupo descontado.
    with paso("Procesar compra"), motor.begin() as conexion:
        recibo, nueva = comprar(pedido, CajaPostgres(conexion), pago)
    if not nueva:
        # Solo se guardan compras aprobadas. Un rechazo con la misma clave
        # corresponde a una petición distinta, nunca a un reintento de la anterior.
        if datos.pago != "aprobado":
            raise CompraRechazada("Este intento ya corresponde a otra compra.")
        response.status_code = 200
    return recibo
