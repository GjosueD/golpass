from io import BytesIO
from uuid import UUID

import segno
from sqlalchemy import Connection, func, select

from app.modelos import boletos, compras, localidades, partidos


def entradas_de(conexion: Connection, usuario_id: int) -> list[dict]:
    # Cada boleto conserva el precio al que se compró su entrada.
    consulta = (
        select(
            boletos.c.id, boletos.c.codigo, compras.c.id.label("compra_id"),
            compras.c.precio_centavos, localidades.c.nombre.label("localidad"),
            partidos.c.local, partidos.c.visitante, partidos.c.estadio, partidos.c.inicio,
            (partidos.c.inicio <= func.now()).label("iniciado"),
        )
        .select_from(boletos.join(compras).join(localidades).join(partidos))
        .where(compras.c.usuario_id == usuario_id)
        .order_by(compras.c.id.desc(), boletos.c.id)
    )
    return [dict(fila) for fila in conexion.execute(consulta).mappings()]


def codigo_propio(conexion: Connection, usuario_id: int, boleto_id: int) -> UUID | None:
    # Conocer el número de otra entrada no da derecho a ver su código.
    return conexion.scalar(
        select(boletos.c.codigo).select_from(boletos.join(compras))
        .where(boletos.c.id == boleto_id, compras.c.usuario_id == usuario_id)
    )


def dibujar_qr(codigo: UUID) -> bytes:
    # S · Responsabilidad única. Aquí solo dibujamos el QR a partir del código.
    # Cambiar su tamaño no modifica el precio, el cupo ni la compra.
    salida = BytesIO()
    segno.make_qr(str(codigo), error="m").save(salida, kind="png", scale=8, border=4)
    return salida.getvalue()
