import logging
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import InterfaceError, OperationalError, TimeoutError as EsperaAgotada
from starlette.exceptions import HTTPException

from app.observabilidad.trazas import anotar_venta
from app.servicios.compras import CompraRechazada, LocalidadInexistente

registro = logging.getLogger("golpass.errores")


def mensaje_validacion(request: Request, error: RequestValidationError) -> str:
    # Indicamos qué revisar sin repetir los datos recibidos, en especial la contraseña.
    fallo = error.errors()[0]
    campo = fallo["loc"][-1] if fallo["loc"] else ""
    if fallo["type"] == "json_invalid":
        return "No se pudieron leer los datos enviados. Revisa el formato."
    if request.url.path == "/api/sesion":
        return "Revisa el correo y la contraseña."
    if request.url.path == "/api/compras":
        return {
            "cantidad": "La cantidad de entradas debe ser un número entero positivo.",
            "localidad_id": "Selecciona una localidad válida.",
            "clave_solicitud": "La referencia de compra no es válida. Revisa Mis entradas.",
            "pago": "Selecciona un resultado válido para el pago simulado.",
        }.get(campo, "Revisa los datos de la compra.")
    if campo in ("partido_id", "boleto_id"):
        return "El identificador debe ser un número entero positivo."
    return {
        "inicio": "Revisa la fecha y la zona horaria del partido.",
        "precio_centavos": "El precio debe ser positivo y expresado en centavos enteros.",
        "capacidad": "El cupo debe ser un número entero positivo.",
        "localidades": "Indica las tres localidades.",
    }.get(campo, "Revisa los equipos, el estadio, la fecha y las tres localidades.")


def respuesta(estado: int, detalle: str) -> JSONResponse:
    return JSONResponse({"detail": detalle}, status_code=estado)


def instalar_manejo_errores(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def datos_invalidos(request: Request, error: RequestValidationError):
        if request.url.path == "/api/compras":
            anotar_venta(motivo="datos inválidos")
        return respuesta(422, mensaje_validacion(request, error))

    @app.exception_handler(HTTPException)
    async def error_http(request: Request, error: HTTPException):
        detalle = {
            "Not Found": "No se encontró la página solicitada.",
            "Method Not Allowed": "La operación solicitada no está disponible.",
        }.get(error.detail, error.detail)
        return JSONResponse({"detail": detalle}, status_code=error.status_code, headers=error.headers)

    @app.exception_handler(CompraRechazada)
    async def venta_rechazada(request: Request, error: CompraRechazada):
        anotar_venta(motivo=str(error))
        return respuesta(404 if isinstance(error, LocalidadInexistente) else 409, str(error))

    @app.middleware("http")
    async def identificar_solicitud(request: Request, call_next):
        # La referencia permite encontrar el fallo sin guardar credenciales ni códigos QR.
        referencia = getattr(request.state, "referencia", None) or uuid4().hex
        request.state.referencia = referencia
        try:
            resultado = await call_next(request)
        except Exception as error:
            temporal = isinstance(error, (OperationalError, InterfaceError, EsperaAgotada))
            estado = 503 if temporal else 500
            detalle = (
                "El servicio no está disponible por el momento. Intenta de nuevo en unos segundos."
                if temporal else "Ocurrió un error inesperado al procesar la solicitud."
            )
            ruta = getattr(request.scope.get("route"), "path", "desconocida")
            registro.error(
                "referencia=%s metodo=%s ruta=%s estado=%d tipo=%s",
                referencia, request.method, ruta, estado, type(error).__name__,
            )
            resultado = JSONResponse(
                {"detail": detalle, "referencia": referencia}, status_code=estado,
                headers={"Retry-After": "3"} if temporal else None,
            )
        resultado.headers["X-Request-ID"] = referencia
        if not request.url.path.startswith("/static/"):
            resultado.headers["Cache-Control"] = "no-store"
        return resultado
