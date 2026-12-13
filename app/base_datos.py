import os

from sqlalchemy import URL, create_engine, text
from sqlalchemy.exc import SQLAlchemyError


direccion = URL.create(
    "postgresql+psycopg",
    username=os.environ["POSTGRES_USER"],
    password=os.environ["POSTGRES_PASSWORD"],
    host=os.environ["POSTGRES_HOST"],
    database=os.environ["POSTGRES_DB"],
)
motor = create_engine(direccion, pool_pre_ping=True, connect_args={"connect_timeout": 3})


def comprobar_conexion() -> bool:
    # Preguntamos a la base de datos si responde sin modificar la información.
    try:
        with motor.connect() as conexion:
            return conexion.scalar(text("SELECT 1")) == 1
    except SQLAlchemyError:
        # Si PostgreSQL se detiene, la próxima comprobación volverá a intentarlo.
        return False
