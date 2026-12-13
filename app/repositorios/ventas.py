from uuid import UUID

from sqlalchemy import Connection, func, select

from app.modelos import boletos, compras, localidades, partidos, usuarios
from app.observabilidad.trazas import anotar_venta
from app.servicios.compras import LocalidadInexistente, Oferta, Pedido, Recibo


class CajaPostgres:
    def __init__(self, conexion: Connection):
        self.conexion = conexion

    def buscar_anterior(self, pedido: Pedido) -> Recibo | None:
        # Dos envíos de una misma persona se revisan por turno, incluso si cambia de zona.
        self.conexion.execute(
            select(usuarios.c.id).where(usuarios.c.id == pedido.usuario_id).with_for_update()
        )
        anterior = self.conexion.execute(select(
            compras, localidades.c.nombre, localidades.c.partido_id,
        ).select_from(compras.join(localidades)).where(
            compras.c.usuario_id == pedido.usuario_id,
            compras.c.clave_solicitud == pedido.clave_solicitud,
        )).mappings().first()
        if anterior is None:
            return None
        anotar_venta(partido=anterior["partido_id"], localidad=anterior["nombre"])

        codigos = self.conexion.scalars(
            select(boletos.c.codigo).where(boletos.c.compra_id == anterior["id"])
            .order_by(boletos.c.id)
        )
        return Recibo(
            anterior["id"], anterior["localidad_id"], anterior["cantidad"],
            anterior["precio_centavos"], anterior["total_centavos"], list(codigos),
        )

    def bloquear_localidad(self, localidad_id: int) -> Oferta:
        # Aislamiento. Si otra persona está comprando la última entrada, esperamos
        # a que termine y revisamos cuántas quedan antes de continuar.
        zona = self.conexion.execute(
            select(localidades).where(localidades.c.id == localidad_id).with_for_update()
        ).mappings().first()
        if zona is None:
            raise LocalidadInexistente("No se encontró la localidad.")
        anotar_venta(partido=zona["partido_id"], localidad=zona["nombre"])
        # Se comprueba la hora después de la espera para no vender fuera de plazo.
        iniciado = self.conexion.scalar(
            select(partidos.c.inicio <= func.clock_timestamp())
            .where(partidos.c.id == zona["partido_id"])
        )
        return Oferta(zona["nombre"], zona["disponibles"], zona["precio_centavos"], iniciado)

    def registrar(self, pedido: Pedido, precio: int) -> int:
        self.conexion.execute(
            localidades.update().where(localidades.c.id == pedido.localidad_id)
            .values(disponibles=localidades.c.disponibles - pedido.cantidad)
        )
        return self.conexion.scalar(compras.insert().values(
            usuario_id=pedido.usuario_id, localidad_id=pedido.localidad_id,
            cantidad=pedido.cantidad, clave_solicitud=pedido.clave_solicitud,
            precio_centavos=precio, total_centavos=precio * pedido.cantidad,
        ).returning(compras.c.id))

    def emitir(self, compra_id: int, cantidad: int) -> list[UUID]:
        # Una compra de grupo genera un código diferente para cada aficionado.
        filas = self.conexion.execute(
            boletos.insert().returning(boletos.c.id, boletos.c.codigo),
            [{"compra_id": compra_id} for _ in range(cantidad)],
        )
        return [codigo for _, codigo in sorted(filas)]
