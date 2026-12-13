from contextlib import contextmanager
from contextvars import ContextVar

from opentelemetry.trace import SpanKind, StatusCode
from sqlalchemy import event

from app.base_datos import motor


# Cada solicitud tiene su propia ficha, incluso si dos personas compran a la vez.
actual = ContextVar("seguimiento", default=None)


def anotar_venta(**datos):
    ficha = actual.get()
    if ficha is not None:
        ficha["venta"].update(datos)


@contextmanager
def paso(nombre):
    ficha = actual.get()
    if ficha is None:
        yield
        return
    # Un fallo queda marcado sin copiar las contraseñas o el contenido de la consulta.
    with ficha["trazador"].start_as_current_span(
        nombre, record_exception=False, set_status_on_exception=False,
    ) as tramo:
        try:
            yield
        except Exception:
            tramo.set_status(StatusCode.ERROR)
            raise


@event.listens_for(motor, "before_cursor_execute")
def iniciar_consulta(conexion, cursor, sentencia, parametros, contexto, varios):
    ficha = actual.get()
    if ficha is None or contexto is None:
        return
    # Solo registramos el tipo de operación. Los valores de la consulta son privados.
    operacion = sentencia.lstrip().partition(" ")[0].upper()
    if operacion not in {"SELECT", "INSERT", "UPDATE", "DELETE"}:
        operacion = "SQL"
    contexto.tramo_golpass = ficha["trazador"].start_span(
        f"PostgreSQL · {operacion}", kind=SpanKind.CLIENT,
        attributes={"db.system.name": "postgresql", "db.operation.name": operacion},
    )


@event.listens_for(motor, "after_cursor_execute")
def terminar_consulta(conexion, cursor, sentencia, parametros, contexto, varios):
    tramo = getattr(contexto, "tramo_golpass", None)
    if tramo:
        tramo.end()


@event.listens_for(motor, "handle_error")
def consulta_fallida(error):
    tramo = getattr(error.execution_context, "tramo_golpass", None)
    if tramo and tramo.is_recording():
        tramo.set_status(StatusCode.ERROR)
        tramo.end()
