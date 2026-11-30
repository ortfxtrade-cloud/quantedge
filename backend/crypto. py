import os
from cryptography.fernet import Fernet

_fernet = Fernet(os.environ["FERNET_KEY"].encode())

def encrypt(plaintext: str) -> bytes:
    return _fernet.encrypt(plaintext.encode())

def decrypt(token: bytes) -> str:
    return _fernet.decrypt(token).decode()
