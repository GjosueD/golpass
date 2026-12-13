from argon2 import PasswordHasher
from argon2.exceptions import VerificationError

_protector = PasswordHasher()


def proteger(clave: str) -> str:
    # Guardamos una huella de la contraseÃ±a para poder comprobarla sin conservar el texto.
    return _protector.hash(clave)


def coincide(huella: str, clave: str) -> bool:
    try:
        return _protector.verify(huella, clave)
    except VerificationError:
        return False
