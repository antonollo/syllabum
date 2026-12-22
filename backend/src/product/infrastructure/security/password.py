from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

# Argon2id é um algoritmo memory-hard com salt aleatório embutido em cada hash,
# projetado para resistir a ataques de força bruta com GPU/ASIC.
_password_hasher = PasswordHash((Argon2Hasher(),))


def hash_password(plain_password: str) -> str:
    """Gera um hash Argon2id seguro para uma senha em texto puro."""
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verifica uma senha em texto puro contra um hash Argon2id armazenado."""
    return _password_hasher.verify(plain_password, password_hash)
