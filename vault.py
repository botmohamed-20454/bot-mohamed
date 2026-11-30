"""تشفير المحفظة: Fernet + مفتاح مشتق بـ PBKDF2HMAC (SHA256, 200000 دورة) من VAULT_KEY."""
import base64
import hashlib
import os

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes

# ملح ثابت باش نفس VAULT_KEY كتعطي نفس مفتاح التشفير (باش تنفك التشفير من بعد إعادة التشغيل)
_SALT = b"bot-mohamed-vault-salt"


def _fernet():
    key_material = os.environ.get("VAULT_KEY") or "change-me-in-production"
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=_SALT, iterations=200000)
    key = base64.urlsafe_b64encode(kdf.derive(key_material.encode()))
    return Fernet(key)


def encrypt(text):
    """كنشفرو نص وكنرجعوه bytes."""
    return _fernet().encrypt(text.encode())


def decrypt(blob):
    """كنفكو التشفير ديال bytes وكنرجعو نص."""
    return _fernet().decrypt(bytes(blob)).decode()
