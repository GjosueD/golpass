from datetime import datetime

from sqlalchemy import Connection, case, func, select

from app.modelos import localidades, partidos


def consultar_cartelera(conexion: Connection, partido_id: int | None = None) -> list[dict]:
    # S · Responsabilidad única. Esta consulta prepara la cartelera sin cambiar los cupos.
    orden = case({"General": 1, "Tribuna": 2, "Palco": 3}, value=localidades.c.nombre)
    consulta = (
        select(
            partidos, localidades.c.id.label("localidad_id"), localidades.c.nombre,
            localidades.c.precio_centavos, localidades.c.disponibles,
        )
        .join_from(partidos, localidades)
        .where(partidos.c.inicio > func.now())
        .order_by(partidos.c.inicio, partidos.c.id, orden)
    )
    if partido_id is not None:
        consulta = consulta.where(partidos.c.id == partido_id)
    eventos = {}
    for fila in conexion.execute(consulta).mappings():
        evento = eventos.setdefault(fila["id"], {
            "id": fila["id"], "local": fila["local"], "visitante": fila["visitante"],
            "inicio": fila["inicio"], "estadio": fila["estadio"], "localidades": [],
        })
        evento["localidades"].append({
            "id": fila["localidad_id"], "nombre": fila["nombre"],
            "precio_centavos": fila["precio_centavos"], "disponibles": fila["disponibles"],
        })
    for evento in eventos.values():
        # El precio anunciado debe corresponder a una entrada que todavía se pueda elegir.
        evento["desde_centavos"] = min(
            (zona["precio_centavos"] for zona in evento["localidades"] if zona["disponibles"]),
            default=None,
        )
    return list(eventos.values())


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
