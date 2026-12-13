import logging
from time import perf_counter

from opentelemetry.exporter.otlp.proto.http.log_exporter import OTLPLogExporter
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.logs import SeverityNumber
from opentelemetry.sdk.logs import LoggerProvider
from opentelemetry.sdk.logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.trace import SpanKind, StatusCode

from app.observabilidad.trazas import actual


def resultado_compra(estado):
    # Un reintento devuelve el recibo anterior y no aumenta las entradas vendidas.
    if estado == 201:
        return "aprobada"
    if estado == 200:
        return "reintento"
    if estado >= 500:
        return "error"
    return "rechazada"


class Telemetria:
    def __init__(self, version, *, trazas=None, lector=None, registros=None):
        # Docker ejecuta una sola copia. Al reiniciar, sus contadores sustituyen a los anteriores.
        recurso = Resource.create({
            "service.name": "golpass", "service.version": version, "service.instance.id": "golpass-app",
        })
        # Los envíos se agrupan en segundo plano para que el aficionado no espere a Grafana.
        self.trazas = TracerProvider(resource=recurso)
        self.trazas.add_span_processor(BatchSpanProcessor(
            trazas or OTLPSpanExporter(timeout=3), schedule_delay_millis=800,
        ))
        self.trazador = self.trazas.get_tracer("golpass")
        self.registros = LoggerProvider(resource=recurso)
        self.registros.add_log_record_processor(BatchLogRecordProcessor(
            registros or OTLPLogExporter(timeout=3), schedule_delay_millis=800,
        ))
        self.diario = self.registros.get_logger("golpass")
        lector = lector or PeriodicExportingMetricReader(
            OTLPMetricExporter(timeout=3), export_interval_millis=3000,
        )
        self.metricas = MeterProvider(resource=recurso, metric_readers=[lector])
        medidor = self.metricas.get_meter("golpass")
        self.solicitudes = medidor.create_counter("golpass_solicitudes")
        self.duracion = medidor.create_histogram("golpass_duracion", unit="ms")
        self.compras = medidor.create_counter("golpass_compras")
        self.entradas = medidor.create_counter("golpass_entradas")
        self.entradas.add(0)
        for resultado in ("aprobada", "rechazada", "reintento", "error"):
            self.compras.add(0, {"resultado": resultado})

    def cerrar(self):
        self.metricas.shutdown()
        self.registros.shutdown()
        self.trazas.shutdown()

    async def atender(self, request, continuar):
        inicio = perf_counter()
        ficha = {"trazador": self.trazador, "venta": {}}
        token = actual.set(ficha)
        try:
            with self.trazador.start_as_current_span(
                "Solicitud", kind=SpanKind.SERVER, record_exception=False, set_status_on_exception=False,
            ) as tramo:
                referencia = format(tramo.get_span_context().trace_id, "032x")
                request.state.referencia = referencia
                respuesta = await continuar(request)
                try:
                    self.registrar(request, respuesta.status_code, tramo, ficha["venta"], inicio)
                except Exception as fallo:
                    # La compra ya terminó. Un fallo del informe no debe cambiar su resultado.
                    logging.getLogger("golpass").warning("Error de telemetría: %s", type(fallo).__name__)
                return respuesta
        finally:
            actual.reset(token)

    def registrar(self, request, estado, tramo, venta, inicio):
        # Las rutas se agrupan por su plantilla, sin identificadores de personas ni boletos.
        ruta = getattr(request.scope.get("route"), "path", "desconocida")
        nombre = f"{request.method} {ruta}"
        duracion = (perf_counter() - inicio) * 1000
        etiquetas = {"ruta": ruta, "metodo": request.method, "estado": str(estado)}
        self.solicitudes.add(1, etiquetas)
        self.duracion.record(duracion, {"ruta": ruta, "metodo": request.method})
        tramo.update_name(nombre)
        tramo.set_attributes({
            "http.route": ruta, "http.request.method": request.method, "http.response.status_code": estado,
        })
        if estado >= 400:
            tramo.set_status(StatusCode.ERROR)

        mensaje = nombre
        if nombre == "POST /api/compras":
            resultado = resultado_compra(estado)
            venta["resultado"] = resultado
            self.compras.add(1, {"resultado": resultado})
            if resultado == "aprobada":
                self.entradas.add(venta["cantidad"])
            tramo.set_attributes({f"golpass.{k}": v for k, v in venta.items()})
            mensaje = f"Compra {resultado}" if resultado != "reintento" else "Reintento de compra"
            for clave in ("partido", "localidad", "cantidad", "motivo"):
                if clave in venta:
                    mensaje += f" · {clave}={venta[clave]}"

        nivel = SeverityNumber.ERROR if estado >= 500 else (
            SeverityNumber.WARN if estado >= 400 else SeverityNumber.INFO
        )
        self.diario.emit(
            body=f"{mensaje} · HTTP {estado} · {duracion:.1f} ms",
            severity_number=nivel, severity_text=nivel.name,
            attributes={**etiquetas, **venta, "duracion_ms": round(duracion, 2)},
        )
