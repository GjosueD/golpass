from datetime import datetime, timedelta, timezone

from sqlalchemy import select, text

from app.base_datos import motor
from app.modelos import partidos, tablas, usuarios
from app.seguridad.claves import proteger
from app.servicios.partidos import registrar_partido

CUENTAS = [
    ("Ana Torres", "ana@golpass.test", "aficionado"),
    ("Luis Vega", "luis@golpass.test", "aficionado"),
    ("Valeria Ruiz", "admin@golpass.test", "administrador"),
]
CLAVE_DEMO = "GolPass2026!"

ENCUENTROS = [
    ("Liga de Quito", "Barcelona SC", "Rodrigo Paz Delgado", 14),
    ("Emelec", "Independiente del Valle", "George Capwell", 21),
]


def preparar_base(demo: bool) -> None:
    with motor.begin() as conexion:
        # Si la aplicaciÃ³n arranca dos veces a la vez, cada una espera su turno.
        conexion.execute(text("SELECT pg_advisory_xact_lock(7062026)"))
        tablas.create_all(conexion)
        if not demo:
            return

        for nombre, correo, rol in CUENTAS:
            if not conexion.scalar(select(usuarios.c.id).where(usuarios.c.correo == correo)):
                conexion.execute(usuarios.insert().values(
                    nombre=nombre, correo=correo, rol=rol, clave_protegida=proteger(CLAVE_DEMO),
                ))

        # Al reiniciar, conservamos tanto la fecha inicial como los cupos ya vendidos.
        for local, visitante, estadio, dias in ENCUENTROS:
            existe = select(partidos.c.id).where(
                partidos.c.local == local, partidos.c.visitante == visitante,
                partidos.c.estadio == estadio,
            )
            if not conexion.scalar(existe):
                inicio = (datetime.now(timezone.utc) + timedelta(days=dias)).replace(
                    hour=22, minute=0, second=0, microsecond=0,
                )
                registrar_partido(conexion, local, visitante, estadio, inicio, [
                    ("General", 1000, 10), ("Tribuna", 2000, 5), ("Palco", 3500, 1),
                ])
