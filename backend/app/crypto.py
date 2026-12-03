"""Cifrado en reposo.

Todo el contenido personal (textos, análisis, perfiles, audios) se guarda cifrado con
AES-256-GCM. La clave maestra NO vive en la base de datos: llega por variable de entorno
o por un fichero de secreto fuera del volumen de datos. De ella se derivan con HKDF
sub-claves independientes para campos de BD, ficheros y HMAC.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import os

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

FIELD_PREFIX = "h1:"
FILE_MAGIC = b"HRC1"


class CryptoError(Exception):
    pass


def _decode_key(raw: str) -> bytes:
    raw = raw.strip()
    for decoder in (base64.urlsafe_b64decode, base64.b64decode):
        try:
            padded = raw + "=" * (-len(raw) % 4)
            key = decoder(padded)
            if len(key) == 32:
                return key
        except (binascii.Error, ValueError):
            continue
    try:
        key = bytes.fromhex(raw)
        if len(key) == 32:
            return key
    except ValueError:
        pass
    raise CryptoError("La clave maestra debe ser de 32 bytes en base64 o hex")


def _derive(master: bytes, label: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=b"horaculo-v1", info=label).derive(master)


def generate_master_key() -> str:
    return base64.urlsafe_b64encode(os.urandom(32)).decode().rstrip("=")


class Vault:
    def __init__(self, master_key: str):
        master = _decode_key(master_key)
        self._fields = AESGCM(_derive(master, b"fields"))
        self._files = AESGCM(_derive(master, b"files"))
        self._hmac_key = _derive(master, b"hmac")
        # huella para detectar que la clave no coincide con la BD existente
        self.fingerprint = hashlib.sha256(_derive(master, b"fingerprint")).hexdigest()[:32]

    # --- Campos de texto ---------------------------------------------------
    def encrypt_text(self, plaintext: str, aad: str) -> str:
        nonce = os.urandom(12)
        ct = self._fields.encrypt(nonce, plaintext.encode("utf-8"), aad.encode())
        return FIELD_PREFIX + base64.b64encode(nonce + ct).decode()

    def decrypt_text(self, token: str, aad: str) -> str:
        if not token.startswith(FIELD_PREFIX):
            raise CryptoError("Valor sin cifrar o formato desconocido")
        blob = base64.b64decode(token[len(FIELD_PREFIX):])
        try:
            return self._fields.decrypt(blob[:12], blob[12:], aad.encode()).decode("utf-8")
        except Exception as exc:  # InvalidTag
            raise CryptoError("No se pudo descifrar (¿clave maestra distinta?)") from exc

    # --- Ficheros (audio) ----------------------------------------------------
    def encrypt_bytes(self, data: bytes, aad: str) -> bytes:
        nonce = os.urandom(12)
        return FILE_MAGIC + nonce + self._files.encrypt(nonce, data, aad.encode())

    def decrypt_bytes(self, blob: bytes, aad: str) -> bytes:
        if not blob.startswith(FILE_MAGIC):
            raise CryptoError("Fichero no cifrado por Horaculo")
        nonce = blob[4:16]
        try:
            return self._files.decrypt(nonce, blob[16:], aad.encode())
        except Exception as exc:
            raise CryptoError("No se pudo descifrar el fichero") from exc

    # --- HMAC (claves de búsqueda para límites de intentos) -----------------------------
    def mac(self, value: str) -> str:
        return hmac.new(self._hmac_key, value.encode(), hashlib.sha256).hexdigest()


_vault: Vault | None = None


def init_vault(master_key: str) -> Vault:
    global _vault
    _vault = Vault(master_key)
    return _vault


def vault() -> Vault:
    if _vault is None:
        raise CryptoError("Vault no inicializado")
    return _vault
