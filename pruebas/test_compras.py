from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.base_datos import motor
from app.inicializar import CLAVE_DEMO
from app.main import app
from app.modelos import boletos, compras, localidades, usuarios
from app.repositorios.ventas import CajaPostgres
from app.servicios.compras import REGLAS, CompraRechazada, PagoAprobado, Pedido, comprar
from app.servicios.partidos import registrar_partido


@pytest.fixture
def navegador():
    assert motor.url.database == "golpass_pruebas"
    with TestClient(app, raise_server_exceptions=False) as cliente:
        yield cliente


def entrar(cliente, persona):
    datos = {"correo": persona + "@golpass.test", "clave": CLAVE_DEMO}
    assert cliente.post("/api/sesion", json=datos).status_code == 200


def nueva_zona(cupo=5, dias=7):
    with motor.begin() as conexion:
        partido = registrar_partido(
            conexion, "Aucas", "Emelec", "Prueba " + uuid4().hex,
            datetime.now(timezone.utc) + timedelta(days=dias),
            [("General", 1000, 10), ("Tribuna", 2000, cupo), ("Palco", 3500, 1)],
        )
        return conexion.scalar(select(localidades.c.id).where(
            localidades.c.partido_id == partido, localidades.c.nombre == "Tribuna",
        ))


def pedido(zona, cantidad=1):
    return {"localidad_id": zona, "cantidad": cantidad, "clave_solicitud": str(uuid4())}


def verificar(zona, cupos, ventas, entradas, total):
    # Comprobamos los registros reales después de terminar cada solicitud.
    with motor.connect() as conexion:
        assert conexion.scalar(
            select(localidades.c.disponibles).where(localidades.c.id == zona)
        ) == cupos
        assert conexion.execute(
            select(func.count(), func.coalesce(func.sum(compras.c.total_centavos), 0))
            .where(compras.c.localidad_id == zona)
        ).one() == (ventas, total)
        assert conexion.scalar(
            select(func.count()).select_from(boletos.join(compras))
            .where(compras.c.localidad_id == zona)
        ) == entradas


def test_compra_y_reintento(navegador):
    entrar(navegador, "ana")
    zona = nueva_zona()
    datos = pedido(zona, 2)
    venta = navegador.post("/api/compras", json=datos)
    assert venta.status_code == 201
    recibo = venta.json()
    assert recibo["total_centavos"] == 4000
    assert len(set(recibo["codigos"])) == 2
    repetida = navegador.post("/api/compras", json=datos)
    assert repetida.status_code == 200
    assert repetida.json() == recibo
    assert navegador.post("/api/compras", json={**datos, "cantidad": 1}).status_code == 409
    assert navegador.post("/api/compras", json={**datos, "pago": "rechazado"}).status_code == 409
    otra_zona = nueva_zona()
    assert navegador.post("/api/compras", json={**datos, "localidad_id": otra_zona}).status_code == 409
    verificar(otra_zona, 5, 0, 0, 0)
    verificar(zona, 3, 1, 2, 4000)


def test_regla_adicional_solo_para_una_compra(navegador):
    # Para un partido especial probamos un límite de una entrada por compra.
    # Los demás partidos siguen usando las reglas habituales.
    def limite(pedido, oferta):
        if pedido.cantidad > 1:
            raise CompraRechazada("Solo una entrada por compra.")

    zona = nueva_zona()
    with motor.connect() as conexion:
        ana = conexion.scalar(select(usuarios.c.id).where(usuarios.c.correo == "ana@golpass.test"))
    solicitud = Pedido(ana, zona, 2, uuid4())
    with pytest.raises(CompraRechazada, match="Solo una entrada"), motor.begin() as conexion:
        comprar(solicitud, CajaPostgres(conexion), PagoAprobado(), reglas=(*REGLAS, limite))
    verificar(zona, 5, 0, 0, 0)

    with motor.begin() as conexion:
        comprar(solicitud, CajaPostgres(conexion), PagoAprobado())
    verificar(zona, 3, 1, 2, 4000)


def test_rechazo_revierte_la_venta(navegador):
    entrar(navegador, "ana")
    zona = nueva_zona()
    datos = {**pedido(zona, 2), "pago": "rechazado"}
    respuesta = navegador.post("/api/compras", json=datos)
    assert respuesta.status_code == 409
    assert "rechazado" in respuesta.json()["detail"]
    verificar(zona, 5, 0, 0, 0)


def test_fallo_despues_de_emitir(navegador, monkeypatch, caplog):
    entrar(navegador, "luis")
    zona = nueva_zona()
    emitir = CajaPostgres.emitir

    def interrumpir(caja, compra_id, cantidad):
        emitir(caja, compra_id, cantidad)
        raise RuntimeError("Fallo de prueba tras emitir las entradas")

    datos = pedido(zona, 2)
    with monkeypatch.context() as cambio:
        cambio.setattr(CajaPostgres, "emitir", interrumpir)
        error = navegador.post("/api/compras", json=datos)
    assert error.status_code == 500
    assert error.json()["referencia"] == error.headers["X-Request-ID"]
    assert error.json()["referencia"] in caplog.text
    assert "Fallo de prueba" not in error.text + caplog.text
    assert datos["clave_solicitud"] not in caplog.text
    verificar(zona, 5, 0, 0, 0)
    # Si la persona vuelve a intentar la operación después del fallo, solo paga una vez.
    assert navegador.post("/api/compras", json=datos).status_code == 201
    verificar(zona, 3, 1, 2, 4000)


def test_permisos_compra(navegador):
    zona = nueva_zona()
    assert navegador.post("/api/compras", json=pedido(zona)).status_code == 401
    entrar(navegador, "admin")
    assert navegador.post("/api/compras", json=pedido(zona)).status_code == 403
    verificar(zona, 5, 0, 0, 0)


def test_validaciones(navegador):
    entrar(navegador, "ana")
    zona = nueva_zona()
    for cantidad in (0, -1, 1.5, True):
        assert navegador.post("/api/compras", json=pedido(zona, cantidad)).status_code == 422
    assert navegador.post("/api/compras", json=pedido(zona, 6)).status_code == 409
    assert navegador.post("/api/compras", json=pedido(2147483647)).status_code == 404
    assert navegador.post("/api/compras", json={**pedido(zona), "total_centavos": 1}).status_code == 422
    pasado = nueva_zona(dias=-1)
    assert navegador.post("/api/compras", json=pedido(pasado)).status_code == 409
    verificar(zona, 5, 0, 0, 0)
    verificar(pasado, 5, 0, 0, 0)


@pytest.mark.parametrize("mismo_intento", [False, True])
def test_ultima_entrada(navegador, mismo_intento):
    zona = nueva_zona(cupo=1)
    datos = pedido(zona)
    salida = Barrier(2, timeout=10)

    def confirmar(persona, solicitud):
        # Dos ventanas independientes esperan a estar listas antes de comprar.
        cliente = TestClient(app)
        try:
            entrar(cliente, persona)
            salida.wait()
            return cliente.post("/api/compras", json=solicitud)
        finally:
            cliente.close()

    with ThreadPoolExecutor(max_workers=2) as grupo:
        una = grupo.submit(confirmar, "ana", datos)
        otra = grupo.submit(confirmar, "ana" if mismo_intento else "luis",
                            datos if mismo_intento else pedido(zona))
        respuestas = [una.result(), otra.result()]
    estados = sorted(r.status_code for r in respuestas)
    if mismo_intento:
        assert estados == [200, 201]
        assert respuestas[0].json() == respuestas[1].json()
    else:
        assert estados == [201, 409]
    verificar(zona, 0, 1, 1, 2000)
