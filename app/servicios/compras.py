from dataclasses import dataclass
from typing import Callable, Protocol
from uuid import UUID

from app.observabilidad.trazas import paso


class CompraRechazada(Exception):
    """La compra no se puede completar y cualquier descuento debe deshacerse."""


class LocalidadInexistente(CompraRechazada):
    pass


@dataclass(frozen=True)
class Pedido:
    usuario_id: int
    localidad_id: int
    cantidad: int
    clave_solicitud: UUID


@dataclass(frozen=True)
class Oferta:
    nombre: str
    disponibles: int
    precio_centavos: int
    iniciado: bool


@dataclass(frozen=True)
class Recibo:
    compra_id: int
    localidad_id: int
    cantidad: int
    precio_centavos: int
    total_centavos: int
    codigos: list[UUID]


class Pago(Protocol):
    def aprobar(self, total_centavos: int) -> bool: ...


# L · Sustitución de Liskov. Ambos simuladores reciben el importe y responden sí o no.
# Podemos cambiar de simulador y la compra sigue los mismos pasos.
class PagoAprobado:
    def aprobar(self, total_centavos: int) -> bool:
        return True


class PagoDenegado:
    def aprobar(self, total_centavos: int) -> bool:
        return False


# I · Segregación de interfaces. La caja solo se ocupa de vender entradas.
# Para cobrar no necesita saber cómo publicar partidos ni preparar informes.
class Caja(Protocol):
    def buscar_anterior(self, pedido: Pedido) -> Recibo | None: ...
    def bloquear_localidad(self, localidad_id: int) -> Oferta: ...
    def registrar(self, pedido: Pedido, precio: int) -> int: ...
    def emitir(self, compra_id: int, cantidad: int) -> list[UUID]: ...


def verificar_horario(pedido: Pedido, oferta: Oferta) -> None:
    if oferta.iniciado:
        raise CompraRechazada("El partido ya comenzó. La venta está cerrada.")


def verificar_cupo(pedido: Pedido, oferta: Oferta) -> None:
    if pedido.cantidad <= 0:
        raise CompraRechazada("Elige al menos una entrada.")
    if not oferta.disponibles:
        raise CompraRechazada(f"Se agotaron las entradas de {oferta.nombre}.")
    if pedido.cantidad > oferta.disponibles:
        raise CompraRechazada(f"Cupo insuficiente. Entradas disponibles: {oferta.disponibles}.")


# O · Abierto/cerrado. Podemos añadir un límite por compra a la lista de reglas
# sin cambiar los pasos para cobrar y emitir las entradas.
REGLAS = (verificar_horario, verificar_cupo)


def comprar(
    pedido: Pedido, caja: Caja, pago: Pago,
    reglas: tuple[Callable[[Pedido, Oferta], None], ...] = REGLAS,
) -> tuple[Recibo, bool]:
    # D · Inversión de dependencias. La venta recibe la caja y el medio de pago.
    # Así podemos cambiar quién guarda la compra sin reescribir las reglas de venta.
    with paso("Comprobar reintento"):
        anterior = caja.buscar_anterior(pedido)
    if anterior:
        if (anterior.localidad_id, anterior.cantidad) != (pedido.localidad_id, pedido.cantidad):
            raise CompraRechazada("Este intento ya corresponde a otra compra.")
        return anterior, False

    with paso("Validar horario y cupo"):
        oferta = caja.bloquear_localidad(pedido.localidad_id)
        for regla in reglas:
            regla(pedido, oferta)

    # El precio siempre viene de la localidad que acabamos de consultar.
    total = oferta.precio_centavos * pedido.cantidad
    with paso("Descontar cupo y registrar venta"):
        compra_id = caja.registrar(pedido, oferta.precio_centavos)
    with paso("Pago simulado"):
        if not pago.aprobar(total):
            raise CompraRechazada("Pago simulado rechazado. No se descontaron entradas.")
    with paso("Emitir entradas"):
        codigos = caja.emitir(compra_id, pedido.cantidad)
    return Recibo(
        compra_id, pedido.localidad_id, pedido.cantidad, oferta.precio_centavos, total, codigos,
    ), True
