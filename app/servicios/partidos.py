from datetime import datetime

from sqlalchemy import Connection

from app.modelos import localidades, partidos


def registrar_partido(
    conexion: Connection, local: str, visitante: str, estadio: str,
    inicio: datetime, zonas: list[tuple[str, int, int]],
) -> int:
    # Guardamos el partido junto con sus localidades para que ninguna quede fuera.
    partido_id = conexion.scalar(
        partidos.insert().values(
            local=local, visitante=visitante, estadio=estadio, inicio=inicio,
        ).returning(partidos.c.id)
    )
    conexion.execute(localidades.insert(), [
        dict(partido_id=partido_id, nombre=nombre, precio_centavos=precio,
             capacidad=cupo, disponibles=cupo)
        for nombre, precio, cupo in zonas
    ])
    return partido_id
