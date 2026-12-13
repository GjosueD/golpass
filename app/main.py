import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response, status
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.base_datos import comprobar_conexion, motor
from app.errores import instalar_manejo_errores
from app.inicializar import CLAVE_DEMO, CUENTAS, preparar_base
from app.observabilidad.telemetria import Telemetria
from app.rutas import acceso, compras, consultas, partidos

DEMO = os.getenv("GOLPASS_DEMO") == "1"


@asynccontextmanager
async def inicio(app: FastAPI):
    preparar_base(DEMO)
    app.state.telemetria = Telemetria(app.version) if os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT") else None
    try:
        yield
    finally:
        if app.state.telemetria:
            app.state.telemetria.cerrar()
        motor.dispose()


app = FastAPI(title="GolPass", version="0.7.0", lifespan=inicio)
app.include_router(acceso.router)
app.include_router(partidos.router)
app.include_router(compras.router)
app.include_router(consultas.router)
app.mount("/static", StaticFiles(directory="app/static"), name="static")
plantillas = Jinja2Templates(directory="app/plantillas")


@app.middleware("http")
async def cuidar_sesion(request: Request, call_next):
    # Solo la propia página puede enviar cambios desde el navegador.
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        origen = request.headers.get("origin")
        if origen and origen != str(request.base_url).rstrip("/"):
            return JSONResponse({"detail": "Origen no permitido."}, status_code=403)
    return await call_next(request)


instalar_manejo_errores(app)


@app.middleware("http")
async def observar(request: Request, call_next):
    # Las comprobaciones de Docker y la descarga de imágenes no cuentan como uso de la API.
    seguimiento = getattr(request.app.state, "telemetria", None)
    if seguimiento and request.url.path.startswith("/api/"):
        return await seguimiento.atender(request, call_next)
    return await call_next(request)


@app.get("/", include_in_schema=False)
def inicio_web(request: Request):
    return plantillas.TemplateResponse(request, "inicio.html", {
        "cuentas": CUENTAS if DEMO else [], "clave": CLAVE_DEMO if DEMO else "",
    })


@app.get("/salud", summary="Comprobar la conexión de GolPass con PostgreSQL",
         responses={503: {"description": "La base de datos no responde"}})
def salud(response: Response) -> dict[str, str]:
    # La aplicación necesita consultar los cupos antes de aceptar una venta.
    if not comprobar_conexion():
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"estado": "no disponible", "postgresql": "sin conexión"}
    return {"estado": "operativo", "postgresql": "conectado"}
