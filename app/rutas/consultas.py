from fastapi import APIRouter, Depends, HTTPException, Path, Response

from app.base_datos import motor
from app.seguridad.sesiones import exigir_rol
from app.servicios.entradas import codigo_propio, dibujar_qr, entradas_de
from app.servicios.informes import ventas_por_partido

router = APIRouter(prefix="/api", tags=["Entradas y ventas"])


@router.get("/entradas", summary="Consultar mis entradas")
def mis_entradas(cuenta=Depends(exigir_rol("aficionado"))):
    with motor.connect() as conexion:
        return entradas_de(conexion, cuenta["id"])


@router.get("/entradas/{boleto_id}/qr", summary="Ver el QR de mi entrada",
            response_class=Response,
            responses={200: {"content": {"image/png": {}}}, 404: {"description": "Sin entrada"}})
def imagen_qr(boleto_id: int = Path(gt=0, le=2_147_483_647), cuenta=Depends(exigir_rol("aficionado"))):
    with motor.connect() as conexion:
        codigo = codigo_propio(conexion, cuenta["id"], boleto_id)
    if codigo is None:
        raise HTTPException(404, "No se encontró la entrada.")
    return Response(content=dibujar_qr(codigo), media_type="image/png")


@router.get("/administracion/ventas", summary="Consultar ventas por partido y localidad")
def ventas(cuenta=Depends(exigir_rol("administrador"))):
    with motor.connect() as conexion:
        return ventas_por_partido(conexion)
