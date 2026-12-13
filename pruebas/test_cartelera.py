from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.base_datos import motor
from app.main import app
from app.modelos import localidades, partidos
from app.inicializar import CLAVE_DEMO


@pytest.fixture
def cliente():
    assert motor.url.database == "golpass_pruebas"
    with TestClient(app) as navegador:
        yield navegador


def entrar(cliente, nombre):
    respuesta = cliente.post("/api/sesion", json={
        "correo": f"{nombre}@golpass.test", "clave": CLAVE_DEMO,
    })
    assert respuesta.status_code == 200


def encuentro():
    return {
        "local": "Deportivo Quito",
        "visitante": "Aucas",
        "estadio": "Olímpico Atahualpa",
        "inicio": (datetime.now(timezone.utc) + timedelta(days=4)).isoformat(),
        "localidades": [
            {"nombre": nombre, "capacidad": cupo, "precio_centavos": precio}
            for nombre, cupo, precio in [
                ("Tribuna", 8, 1975), ("General", 23, 850), ("Palco", 1, 3500),
            ]
        ],
    }


def test_cartelera_exige_sesion(cliente):
    assert cliente.get("/api/partidos").status_code == 401


def test_publicacion_y_consulta(cliente):
    entrar(cliente, "admin")
    datos = encuentro()
    alta = cliente.post("/api/partidos", json=datos)
    assert alta.status_code == 201
    cliente.delete("/api/sesion")
    entrar(cliente, "ana")
    eventos = cliente.get("/api/partidos").json()
    fechas = [datetime.fromisoformat(p["inicio"]) for p in eventos]
    assert fechas == sorted(fechas)
    evento = next(p for p in eventos if p["id"] == alta.json()["id"])
    for campo in ("local", "visitante", "estadio"):
        assert datos[campo] == evento[campo]
    assert datetime.fromisoformat(evento["inicio"]) == datetime.fromisoformat(datos["inicio"])
    assert evento["desde_centavos"] == 850
    assert [(z["nombre"], z["disponibles"], z["precio_centavos"])
            for z in evento["localidades"]] == [
        ("General", 23, 850), ("Tribuna", 8, 1975), ("Palco", 1, 3500),
    ]


def test_precio_minimo_y_partidos_ya_iniciados(cliente):
    entrar(cliente, "admin")
    partido_id = cliente.post("/api/partidos", json=encuentro()).json()["id"]

    def consultar():
        return next((p for p in cliente.get("/api/partidos").json() if p["id"] == partido_id), None)

    # Una localidad agotada no debe rebajar el precio anunciado.
    zonas = localidades.update().where(localidades.c.partido_id == partido_id)
    with motor.begin() as conexion:
        conexion.execute(zonas.where(localidades.c.nombre == "General").values(disponibles=0))
    assert consultar()["desde_centavos"] == 1975
    with motor.begin() as conexion:
        conexion.execute(zonas.values(disponibles=0))
    assert consultar()["desde_centavos"] is None
    with motor.begin() as conexion:
        conexion.execute(partidos.update().where(partidos.c.id == partido_id).values(
            inicio=datetime.now(timezone.utc) - timedelta(minutes=10),
        ))
    assert consultar() is None


@pytest.mark.parametrize("caso", ["equipos", "pasado", "repetida", "precio", "cupo", "faltante"])
def test_alta_invalida_no_cambia_cartelera(cliente, caso):
    entrar(cliente, "admin")
    datos = encuentro()
    if caso == "equipos":
        datos["local"] = " AUCAS "
    elif caso == "pasado":
        datos["inicio"] = "2020-01-01T17:00:00-05:00"
    elif caso == "repetida":
        datos["localidades"][0]["nombre"] = "Palco"
    elif caso == "precio":
        datos["localidades"][1]["precio_centavos"] = 0
    elif caso == "cupo":
        datos["localidades"][2]["capacidad"] = -1
    else:
        datos["localidades"].pop()
    antes = cliente.get("/api/partidos").json()
    assert cliente.post("/api/partidos", json=datos).status_code == 422
    assert cliente.get("/api/partidos").json() == antes
