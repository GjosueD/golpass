import os
from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe
from uuid import UUID, uuid4

import jwt
from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy import func, select

from app.base_datos import motor
from app.modelos import sesiones, usuarios
from app.seguridad.claves import coincide, proteger

COOKIE = "golpass_sesion"
DURACION = timedelta(minutes=60)
# Sin una clave propia, reiniciar la aplicaciÃ³n obliga a volver a iniciar sesiÃ³n.
CLAVE = os.getenv("JWT_SECRET") or token_urlsafe(48)
if len(CLAVE.encode()) < 32:
    raise RuntimeError("JWT_SECRET debe tener al menos 32 bytes.")

_HUELLA_AUXILIAR = proteger(token_urlsafe())


def autenticar(correo: str, clave: str, respuesta: Response) -> dict:
    with motor.connect() as conexion:
        cuenta = conexion.execute(
            select(usuarios).where(usuarios.c.correo == correo.strip().lower())
        ).mappings().one_or_none()

    # Damos la misma respuesta para no revelar si el correo estÃ¡ registrado.
    huella = cuenta["clave_protegida"] if cuenta else _HUELLA_AUXILIAR
    if not coincide(huella, clave) or not cuenta:
        raise HTTPException(401, "Correo o contraseÃ±a incorrectos.")

    identificador = uuid4()
    ahora = datetime.now(timezone.utc)
    vence = ahora + DURACION
    comprobante = jwt.encode(
        {"sub": str(cuenta["id"]), "jti": str(identificador), "iat": ahora, "exp": vence},
        CLAVE, algorithm="HS256",
    )
    with motor.begin() as conexion:
        conexion.execute(sesiones.delete().where(sesiones.c.vence <= func.now()))
        conexion.execute(sesiones.insert().values(
            id=identificador, usuario_id=cuenta["id"], vence=vence,
        ))
    respuesta.set_cookie(
        COOKIE, comprobante, max_age=int(DURACION.total_seconds()),
        httponly=True, samesite="strict", secure=os.getenv("COOKIE_SECURE") == "1",
    )
    return {"nombre": cuenta["nombre"], "rol": cuenta["rol"]}


def sesion_actual(request: Request):
    mensaje = "Inicia sesiÃ³n para continuar."
    try:
        datos = jwt.decode(
            request.cookies.get(COOKIE, ""), CLAVE, algorithms=["HS256"],
            options={"require": ["sub", "jti", "iat", "exp"]},
        )
        identificador = UUID(datos["jti"])
        usuario_id = int(datos["sub"])
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise HTTPException(401, mensaje) from None

    # Consultamos el permiso actual de la persona y comprobamos que no haya salido.
    consulta = select(
        sesiones.c.id.label("sesion_id"), usuarios.c.id, usuarios.c.nombre,
        usuarios.c.rol, usuarios.c.correo,
    ).select_from(sesiones.join(usuarios)).where(
        sesiones.c.id == identificador, sesiones.c.usuario_id == usuario_id,
        sesiones.c.revocada.is_(None), sesiones.c.vence > func.now(),
    )
    with motor.connect() as conexion:
        cuenta = conexion.execute(consulta).mappings().one_or_none()
    if not cuenta:
        raise HTTPException(401, mensaje)
    return cuenta


def exigir_rol(rol: str):
    def comprobar(cuenta=Depends(sesion_actual)):
        if cuenta["rol"] != rol:
            raise HTTPException(403, "Tu cuenta no tiene permiso para esta acciÃ³n.")
        return cuenta

    return comprobar


def cerrar_sesion(identificador: UUID) -> None:
    # Marcamos la sesiÃ³n como cerrada incluso si alguien conservÃ³ una copia.
    with motor.begin() as conexion:
        conexion.execute(
            sesiones.update().where(sesiones.c.id == identificador).values(revocada=func.now())
        )
