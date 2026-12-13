from sqlalchemy import Connection, case, func, select

from app.modelos import compras, localidades, partidos


def ventas_por_partido(conexion: Connection) -> list[dict]:
    # S · El informe suma cada compra una sola vez, aunque incluya varios boletos.
    ventas = (
        select(
            compras.c.localidad_id,
            func.sum(compras.c.cantidad).label("vendidas"),
            func.sum(compras.c.total_centavos).label("ingresos"),
        )
        .group_by(compras.c.localidad_id)
        .subquery()
    )
    orden = case({"General": 1, "Tribuna": 2, "Palco": 3}, value=localidades.c.nombre)
    # Incluimos también las localidades que aún no tienen ventas.
    consulta = (
        select(
            partidos, localidades.c.nombre, localidades.c.capacidad, localidades.c.disponibles,
            ventas.c.vendidas, ventas.c.ingresos,
        )
        .select_from(partidos.join(localidades).outerjoin(
            ventas, ventas.c.localidad_id == localidades.c.id,
        ))
        .order_by(partidos.c.inicio, partidos.c.id, orden)
    )
    informe = {}
    for fila in conexion.execute(consulta).mappings():
        evento = informe.setdefault(fila["id"], {
            "id": fila["id"], "local": fila["local"], "visitante": fila["visitante"],
            "inicio": fila["inicio"], "estadio": fila["estadio"], "localidades": [],
        })
        evento["localidades"].append({
            "nombre": fila["nombre"], "capacidad": fila["capacidad"],
            "disponibles": fila["disponibles"], "vendidas": fila["vendidas"] or 0,
            "ingresos_centavos": int(fila["ingresos"] or 0),
        })
    return list(informe.values())
