from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.base_datos import motor
from app.inicializar import CLAVE_DEMO, preparar_base
from app.main import app
from app.modelos import localidades, partidos, sesiones, usuarios
from app.seguridad.sesiones import CLAVE, COOKIE


@pytest.fixture
def cliente():
    # Evitamos que una prueba escriba partidos en la base de la demostraciÃ³n.
    assert motor.url.database == "golpass_pruebas"
    with TestClient(app) as navegador:
        yield navegador


def ingresar(cliente, nombre):
    datos = {"correo": nombre + "@golpass.test", "clave": CLAVE_DEMO}
    respuesta = cliente.post("/api/sesion", json=datos)
    assert respuesta.status_code == 200
    assert "HttpOnly" in respuesta.headers["set-cookie"]
    return respuesta.json()


def nuevo_partido():
    return {
        "local": "Deportivo Norte",
        "visitante": "AtlÃ©tico Sur",
        "estadio": "Estadio de pruebas",
        "inicio": (datetime.now(timezone.utc) + timedelta(days=5)).isoformat(),
        "localidades": [
            {"nombre": nombre, "capacidad": 25, "precio_centavos": 1200}
            for nombre in ["General", "Tribuna", "Palco"]
        ],
    }


def test_sin_sesion(cliente):
    for ruta in ("/api/sesion", "/api/aficionado", "/api/administracion"):
        assert cliente.get(ruta).status_code == 401
    assert cliente.post("/api/partidos", json=nuevo_partido()).status_code == 401


def test_clave_incorrecta(cliente):
    datos = {"correo": "ana@golpass.test", "clave": "incorrecta"}
    respuesta = cliente.post("/api/sesion", json=datos)
    assert respuesta.status_code == 401
    assert COOKIE not in cliente.cookies


@pytest.mark.parametrize("nombre", ["ana", "luis"])
def test_aficionado(cliente, nombre):
    assert ingresar(cliente, nombre)["rol"] == "aficionado"
    assert cliente.get("/api/sesion").json()["correo"] == nombre + "@golpass.test"
    assert cliente.get("/api/aficionado").status_code == 200
    assert cliente.get("/api/administracion").status_code == 403
    assert cliente.post("/api/partidos", json=nuevo_partido()).status_code == 403


def test_administrador(cliente):
    assert ingresar(cliente, "admin")["rol"] == "administrador"
    assert cliente.get("/api/aficionado").status_code == 403
    resumen = cliente.get("/api/administracion").json()
    datos = nuevo_partido()
    assert cliente.post("/api/partidos", json=datos).status_code == 201
    assert cliente.post("/api/partidos", json=datos).status_code == 409
    assert cliente.get("/api/administracion").json()["partidos"] == resumen["partidos"] + 1


def test_cerrar_invalida_la_sesion_anterior(cliente):
    ingresar(cliente, "ana")
    comprobante = cliente.cookies[COOKIE]
    assert cliente.delete("/api/sesion").status_code == 204
    assert COOKIE not in cliente.cookies
    # El acceso debe seguir cerrado aunque el navegador recuerde la antigua sesiÃ³n.
    cliente.cookies.set(COOKIE, comprobante)
    assert cliente.get("/api/sesion").status_code == 401


def test_vencimiento(cliente):
    ingresar(cliente, "luis")
    datos = jwt.decode(cliente.cookies[COOKIE], CLAVE, algorithms=["HS256"])
    # Simulamos que pasÃ³ la hora de vigencia sin hacer esperar a quien ejecuta la prueba.
    datos["iat"] -= 7200
    datos["exp"] -= 7200
    cliente.cookies.clear()
    cliente.cookies.set(COOKIE, jwt.encode(datos, CLAVE, algorithm="HS256"))
    assert cliente.get("/api/sesion").status_code == 401


def test_vencimiento_en_base(cliente):
    ingresar(cliente, "ana")
    datos = jwt.decode(cliente.cookies[COOKIE], CLAVE, algorithms=["HS256"])
    with motor.begin() as conexion:
        conexion.execute(
            sesiones.update().where(sesiones.c.id == UUID(datos["jti"])).values(vence=func.now())
        )
    assert cliente.get("/api/sesion").status_code == 401


def test_carga_inicial_repetible(cliente):
    def contar():
        with motor.connect() as conexion:
            return [
                conexion.scalar(select(func.count()).select_from(tabla))
                for tabla in (usuarios, partidos, localidades)
            ]

    antes = contar()
    preparar_base(True)
    assert antes == contar()
    assert antes[0] == 3 and antes[1] >= 2 and antes[2] == 3 * antes[1]


def test_rechaza_cupos_negativos(cliente):
    with pytest.raises(IntegrityError):
        with motor.begin() as conexion:
            conexion.execute(localidades.update().values(disponibles=-1))
