from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from opentelemetry.sdk.logs.export import InMemoryLogRecordExporter
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from sqlalchemy import select

from app.base_datos import motor
from app.inicializar import CLAVE_DEMO
from app.main import app
from app.modelos import localidades
from app.observabilidad.telemetria import Telemetria
from app.repositorios.ventas import CajaPostgres
from app.servicios.partidos import registrar_partido


@pytest.fixture
def seguimiento():
    assert motor.url.database == "golpass_pruebas"
    trazas = InMemorySpanExporter()
    registros = InMemoryLogRecordExporter()
    lector = InMemoryMetricReader()
    with TestClient(app) as cliente:
        # Revisamos lo que recibiría Grafana sin enviar los datos de prueba a la aplicación principal.
        app.state.telemetria = Telemetria(app.version, trazas=trazas, registros=registros, lector=lector)
        cuenta = {"correo": "ana@golpass.test", "clave": CLAVE_DEMO}
        assert cliente.post("/api/sesion", json=cuenta).status_code == 200
        with motor.begin() as conexion:
            partido = registrar_partido(
                conexion, "Aucas", "Emelec", uuid4().hex,
                datetime.now(timezone.utc) + timedelta(days=2), [("General", 1000, 5)],
            )
            zona = conexion.scalar(select(localidades.c.id).where(localidades.c.partido_id == partido))
        pedido = {"localidad_id": zona, "cantidad": 2, "clave_solicitud": str(uuid4())}
        yield cliente, pedido, trazas, registros, lector


def leer(trazas, registros, lector):
    app.state.telemetria.trazas.force_flush()
    app.state.telemetria.registros.force_flush()
    eventos = [fila.log_record for fila in registros.get_finished_logs()]
    medidas = {
        medida.name: medida.data.data_points
        for recurso in lector.get_metrics_data().resource_metrics
        for grupo in recurso.scope_metrics for medida in grupo.metrics
    }
    return trazas.get_finished_spans(), eventos, medidas


def test_compra_reintento_y_rechazo(seguimiento):
    cliente, pedido, trazas, registros, lector = seguimiento
    aprobada = cliente.post("/api/compras?dato=texto-privado", json=pedido)
    repetida = cliente.post("/api/compras", json=pedido)
    rechazo = dict(pedido, pago="rechazado", clave_solicitud=str(uuid4()))
    rechazada = cliente.post("/api/compras", json=rechazo)
    assert [r.status_code for r in (aprobada, repetida, rechazada)] == [201, 200, 409]
    pasos, eventos, medidas = leer(trazas, registros, lector)
    assert medidas["golpass_entradas"][0].value == 2
    assert {p.attributes["resultado"]: p.value for p in medidas["golpass_compras"]} == {
        "aprobada": 1, "rechazada": 1, "reintento": 1, "error": 0,
    }
    assert sum(p.value for p in medidas["golpass_solicitudes"]) == 4
    assert sum(p.count for p in medidas["golpass_duracion"]) == 4
    for respuesta, resultado in [(aprobada, "aprobada"), (repetida, "reintento"), (rechazada, "rechazada")]:
        referencia = int(respuesta.headers["X-Request-ID"], 16)
        evento, = [e for e in eventos if e.trace_id == referencia]
        assert evento.attributes["resultado"] == resultado
        assert evento.attributes["partido"] > 0
        assert evento.attributes["localidad"] == "General"
        assert evento.attributes["cantidad"] == 2
        nombres = {p.name for p in pasos if p.context.trace_id == referencia}
        assert {"POST /api/compras", "Procesar compra", "PostgreSQL · SELECT"} <= nombres
        assert ("Pago simulado" in nombres) == (resultado != "reintento")
        assert ("Emitir entradas" in nombres) == (resultado == "aprobada")

    datos = str([(e.body, e.attributes) for e in eventos]) + str([p.to_json() for p in pasos]) + str(medidas)
    for privado in [CLAVE_DEMO, "ana@golpass.test", cliente.cookies["golpass_sesion"], "texto-privado",
                    pedido["clave_solicitud"], rechazo["clave_solicitud"], *aprobada.json()["codigos"]]:
        assert privado not in datos


def test_fallo_de_emision_sin_venta_ni_detalles_privados(seguimiento, monkeypatch):
    cliente, pedido, trazas, registros, lector = seguimiento

    def interrumpir(*args):
        raise RuntimeError("mensaje privado de prueba")

    monkeypatch.setattr(CajaPostgres, "emitir", interrumpir)
    fallo = cliente.post("/api/compras", json=pedido)
    assert fallo.status_code == 500
    assert fallo.json()["referencia"] == fallo.headers["X-Request-ID"]
    referencia = int(fallo.json()["referencia"], 16)
    pasos, eventos, medidas = leer(trazas, registros, lector)
    evento, = [e for e in eventos if e.trace_id == referencia]
    assert evento.attributes["resultado"] == "error"
    assert any(p.name == "Emitir entradas" and not p.status.is_ok for p in pasos)
    assert medidas["golpass_entradas"][0].value == 0
    assert "mensaje privado" not in str(evento.body) + str(evento.attributes) + str([p.to_json() for p in pasos])
