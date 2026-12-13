"""Tablas de GolPass y reglas que deben respetarse en cada operaciÃ³n."""

from uuid import uuid4

from sqlalchemy import (
    BigInteger, CheckConstraint, Column, DateTime, ForeignKey, Integer,
    MetaData, String, Table, UniqueConstraint, Uuid, func,
)

tablas = MetaData()

usuarios = Table(
    "usuarios", tablas,
    Column("id", Integer, primary_key=True),
    Column("nombre", String(80), nullable=False),
    Column("correo", String(254), nullable=False, unique=True),
    Column("clave_protegida", String(255), nullable=False),
    Column("rol", String(20), nullable=False),
    CheckConstraint("rol IN ('aficionado', 'administrador')"),
    CheckConstraint("correo = lower(trim(correo)) AND correo <> ''"),
)

# Una persona puede entrar desde varios dispositivos y salir de uno solo.
sesiones = Table(
    "sesiones", tablas,
    Column("id", Uuid, primary_key=True),
    Column("usuario_id", ForeignKey("usuarios.id"), nullable=False),
    Column("vence", DateTime(timezone=True), nullable=False),
    Column("revocada", DateTime(timezone=True)),
)

partidos = Table(
    "partidos", tablas,
    Column("id", Integer, primary_key=True),
    Column("local", String(80), nullable=False),
    Column("visitante", String(80), nullable=False),
    Column("estadio", String(120), nullable=False),
    Column("inicio", DateTime(timezone=True), nullable=False),
    CheckConstraint("lower(trim(local)) <> lower(trim(visitante))"),
    CheckConstraint("trim(local) <> '' AND trim(visitante) <> '' AND trim(estadio) <> ''"),
    UniqueConstraint("estadio", "inicio"),
)

localidades = Table(
    "localidades", tablas,
    Column("id", Integer, primary_key=True),
    Column("partido_id", ForeignKey("partidos.id"), nullable=False),
    Column("nombre", String(20), nullable=False),
    Column("precio_centavos", Integer, nullable=False),
    Column("capacidad", Integer, nullable=False),
    Column("disponibles", Integer, nullable=False),
    UniqueConstraint("partido_id", "nombre"),
    CheckConstraint("nombre IN ('General', 'Tribuna', 'Palco')"),
    CheckConstraint("precio_centavos > 0 AND capacidad > 0"),
    CheckConstraint("disponibles BETWEEN 0 AND capacidad"),
)

# La compra conserva el precio original aunque cambie despuÃ©s el valor de la entrada.
compras = Table(
    "compras", tablas,
    Column("id", Integer, primary_key=True),
    Column("usuario_id", ForeignKey("usuarios.id"), nullable=False),
    Column("localidad_id", ForeignKey("localidades.id"), nullable=False),
    Column("cantidad", Integer, nullable=False),
    Column("precio_centavos", Integer, nullable=False),
    Column("total_centavos", BigInteger, nullable=False),
    Column("fecha", DateTime(timezone=True), server_default=func.now(), nullable=False),
    Column("clave_solicitud", Uuid, nullable=False),
    UniqueConstraint("usuario_id", "clave_solicitud"),
    CheckConstraint("cantidad > 0 AND precio_centavos > 0"),
    CheckConstraint("total_centavos = cantidad::bigint * precio_centavos"),
)

boletos = Table(
    "boletos", tablas,
    Column("id", Integer, primary_key=True),
    Column("compra_id", ForeignKey("compras.id"), nullable=False),
    Column("codigo", Uuid, default=uuid4, unique=True, nullable=False),
)
