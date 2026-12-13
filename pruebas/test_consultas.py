from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.base_datos import motor
from app.inicializar import CLAVE_DEMO
from app.main import app
from app.modelos import localidades
from app.servicios.partidos import registrar_partido


@pytest.fixture
def cliente():
    assert motor.url.database == "golpass_pruebas"
    with TestClient(app) as navegador:
        yield navegador


def entrar(cliente, nombre):
    datos = {"correo": nombre + "@golpass.test", "clave": CLAVE_DEMO}
    assert cliente.post("/api/sesion", json=datos).status_code == 200


def encuentro():
    with motor.begin() as conexion:
        evento = registrar_partido(
            conexion, "Emelec", "Aucas", "Estadio " + uuid4().hex,
            datetime.now(timezone.utc) + timedelta(days=10),
            [("General", 1000, 10), ("Tribuna", 2000, 5), ("Palco", 3500, 1)],
        )
        zonas = conexion.execute(
            select(localidades.c.nombre, localidades.c.id).where(localidades.c.partido_id == evento)
        )
        return evento, dict(zonas.all())


def comprar(cliente, zona, cantidad):
    datos = {"localidad_id": zona, "cantidad": cantidad, "clave_solicitud": str(uuid4())}
    respuesta = cliente.post("/api/compras", json=datos)
    assert respuesta.status_code == 201
    return respuesta.json()


def test_boletos_y_qr_privados(cliente):
    _, zonas = encuentro()
    entrar(cliente, "ana")
    recibo = comprar(cliente, zonas["Tribuna"], 2)
    entradas = [e for e in cliente.get("/api/entradas").json()
                if e["compra_id"] == recibo["compra_id"]]
    assert [e["codigo"] for e in entradas] == recibo["codigos"]
    assert all(e["localidad"] == "Tribuna" and e["precio_centavos"] == 2000 for e in entradas)
    rutas = [f"/api/entradas/{e['id']}/qr" for e in entradas]
    imagenes = [cliente.get(ruta) for ruta in rutas]
    for respuesta in imagenes:
        assert respuesta.status_code == 200
        assert respuesta.headers["content-type"] == "image/png"
        assert respuesta.headers["cache-control"] == "no-store"
        assert respuesta.content.startswith(b"\x89PNG")
    assert imagenes[0].content != imagenes[1].content
    assert cliente.get(rutas[0]).content == imagenes[0].content
    cliente.delete("/api/sesion")
    assert cliente.get(rutas[0]).status_code == 401
    entrar(cliente, "luis")
    assert cliente.get(rutas[0]).status_code == 404
    assert not any(e["codigo"] in recibo["codigos"] for e in cliente.get("/api/entradas").json())


def test_permisos_de_consulta(cliente):
    assert cliente.get("/api/entradas").status_code == 401
    assert cliente.get("/api/administracion/ventas").status_code == 401
    entrar(cliente, "admin")
    assert cliente.get("/api/entradas").status_code == 403
    assert cliente.get("/api/entradas/1/qr").status_code == 403
    cliente.delete("/api/sesion")
    entrar(cliente, "ana")
    assert cliente.get("/api/administracion/ventas").status_code == 403


def test_ventas_sin_duplicar_ingresos(cliente):
    partido, zonas = encuentro()
    sin_ventas, _ = encuentro()
    entrar(cliente, "ana")
    compra = comprar(cliente, zonas["Tribuna"], 2)
    rechazo = cliente.post("/api/compras", json={
        "localidad_id": zonas["General"], "cantidad": 2,
        "clave_solicitud": str(uuid4()), "pago": "rechazado",
    })
    assert rechazo.status_code == 409
    cliente.delete("/api/sesion")
    entrar(cliente, "luis")
    comprar(cliente, zonas["Palco"], 1)
    cliente.delete("/api/sesion")
    entrar(cliente, "admin")
    respuesta = cliente.get("/api/administracion/ventas")
    assert respuesta.status_code == 200
    assert compra["codigos"][0] not in respuesta.text
    informes = {fila["id"]: fila for fila in respuesta.json()}
    detalle = informes[partido]["localidades"]
    assert [(z["nombre"], z["vendidas"], z["disponibles"], z["ingresos_centavos"])
            for z in detalle] == [
        ("General", 0, 10, 0), ("Tribuna", 2, 3, 4000), ("Palco", 1, 0, 3500),
    ]
    assert sum(z["ingresos_centavos"] for z in detalle) == 7500
    assert len(informes[sin_ventas]["localidades"]) == 3
    assert all(z["vendidas"] == z["ingresos_centavos"] == 0
               for z in informes[sin_ventas]["localidades"])
