from fastapi import FastAPI, Response, status
from fastapi.responses import RedirectResponse

from app.base_datos import comprobar_conexion


app = FastAPI(title="GolPass", version="0.1.0")


@app.get("/", include_in_schema=False)
def inicio():
    return RedirectResponse("/docs")


@app.get("/salud", summary="Comprobar la conexión de GolPass con PostgreSQL",
         responses={503: {"description": "La base de datos no responde"}})
def salud(response: Response) -> dict[str, str]:
    # La aplicación necesita consultar los cupos antes de aceptar una venta.
    if not comprobar_conexion():
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"estado": "no disponible", "postgresql": "sin conexión"}
    return {"estado": "operativo", "postgresql": "conectado"}
