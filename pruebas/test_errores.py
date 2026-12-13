from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from app.base_datos import motor
from app.inicializar import CLAVE_DEMO
from app.main import app
from app.modelos import localidades
from app.servicios.partidos import registrar_partido


@pytest.fixture
def cliente():
    assert motor.url.database == "golpass_pruebas"
    with TestClient(app) as navegador:
        datos = {"correo": "ana@golpass.test", "clave": CLAVE_DEMO}
        assert navegador.post("/api/sesion", json=datos).status_code == 200
        yield navegador


def test_respuestas_de_partidos(cliente):
    assert cliente.get("/api/partidos/2147483647").status_code == 404
    assert cliente.get("/api/partidos/0").status_code == 422
    assert cliente.get("/api/partidos/abc").status_code == 422
    with motor.begin() as conexion:
        pasado = registrar_partido(
            conexion, "Aucas", "Emelec", uuid4().hex,
            datetime.now(timezone.utc) - timedelta(hours=1),
            [("Palco", 3500, 1)],
        )
    assert cliente.get(f"/api/partidos/{pasado}").status_code == 409


def test_consultar_cupos_actualizados(cliente):
    with motor.begin() as conexion:
        partido = registrar_partido(
            conexion, "Liga de Quito", "Emelec", uuid4().hex,
            datetime.now(timezone.utc) + timedelta(days=2),
            [("Palco", 3500, 1)],
        )
        zona = conexion.scalar(select(localidades.c.id).where(localidades.c.partido_id == partido))
    ruta = f"/api/partidos/{partido}"
    assert cliente.get(ruta).json()["localidades"][0]["disponibles"] == 1
    datos = {"cantidad": 1, "localidad_id": zona, "clave_solicitud": str(uuid4())}
    assert cliente.post("/api/compras", json=datos).status_code == 201
    assert cliente.get(ruta).json()["localidades"][0]["disponibles"] == 0
    datos["clave_solicitud"] = str(uuid4())
    respuesta = cliente.post("/api/compras", json=datos)
    assert respuesta.status_code == 409
    assert "agotaron" in respuesta.json()["detail"]


def test_error_temporal_sin_datos_privados(cliente, monkeypatch, caplog):
    def interrumpir():
        raise OperationalError("consulta privada", {}, RuntimeError("dato interno"))

    with monkeypatch.context() as cambio:
        cambio.setattr(motor, "connect", interrumpir)
        fallo = cliente.get("/api/entradas")
    assert fallo.status_code == 503
    assert fallo.headers["Retry-After"] == "3"
    assert fallo.json()["referencia"] == fallo.headers["X-Request-ID"]
    assert fallo.json()["referencia"] in caplog.text
    for dato in ("consulta privada", "dato interno", CLAVE_DEMO, cliente.cookies["golpass_sesion"]):
        assert dato not in caplog.text + fallo.text
    assert cliente.get("/api/entradas").status_code == 200


@pytest.mark.parametrize("campo,valor,pista", [
    ("cantidad", -1, "cantidad"),
    ("localidad_id", 0, "localidad"),
    ("clave_solicitud", "inválida", "referencia"),
    ("pago", "incorrecto", "pago"),
])
def test_mensaje_indica_que_corregir(cliente, campo, valor, pista):
    datos = {"cantidad": 1, "localidad_id": 1, "clave_solicitud": str(uuid4())}
    datos[campo] = valor
    respuesta = cliente.post("/api/compras", json=datos)
    assert respuesta.status_code == 422
    assert pista in respuesta.json()["detail"]


def test_errores_no_repiten_el_contenido_recibido(cliente):
    privado = "ejemplo-privado" * 24
    respuesta = cliente.post("/api/sesion", json={"correo": "prueba", "clave": privado})
    assert respuesta.status_code == 422
    assert privado not in respuesta.text
    rota = cliente.post("/api/sesion", content=b'{"clave":', headers={"Content-Type": "application/json"})
    assert rota.status_code == 422
    assert "formato" in rota.json()["detail"]


def test_error_de_origen_y_metodo(cliente):
    respuesta = cliente.delete("/api/sesion", headers={"Origin": "https://ejemplo.test"})
    assert respuesta.status_code == 403
    assert respuesta.headers["Cache-Control"] == "no-store"
    assert cliente.get("/api/sesion").status_code == 200
    metodo = cliente.get("/api/compras")
    assert metodo.status_code == 405
    assert "POST" in metodo.headers["Allow"]
