"""Envelope encryption for user-provided secrets (AES-256-GCM, versioned "v2:")."""

import base64
import hashlib
import logging
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import get_settings

logger = logging.getLogger(__name__)

ENVELOPE_PREFIX = "v2:"
_NONCE_BYTES = 12
_KEY_BYTES = 32


class CredentialCipherError(Exception):
    pass


def _derive_key(key_material: str) -> bytes:
    return hashlib.sha256(key_material.encode("utf-8")).digest()[:_KEY_BYTES]


def _primary_key() -> str:
    key = get_settings().model_credentials_key.get_secret_value()
    if not key:
        raise CredentialCipherError("MODEL_CREDENTIALS_KEY is not configured")
    return key


def _previous_keys() -> list[str]:
    raw = get_settings().model_credentials_previous_keys
    return [part.strip() for part in raw.split(",") if part.strip()]


def encrypt_secret(plaintext: str) -> str:
    key = _primary_key()
    nonce = os.urandom(_NONCE_BYTES)
    ciphertext = AESGCM(_derive_key(key)).encrypt(nonce, plaintext.encode("utf-8"), None)
    return ENVELOPE_PREFIX + base64.urlsafe_b64encode(nonce + ciphertext).decode("ascii")


def decrypt_secret(envelope: str) -> str:
    if not envelope.startswith(ENVELOPE_PREFIX):
        raise CredentialCipherError("unsupported secret envelope")
    try:
        payload = base64.urlsafe_b64decode(envelope[len(ENVELOPE_PREFIX) :])
    except ValueError as error:
        raise CredentialCipherError("invalid secret envelope") from error
    if len(payload) <= _NONCE_BYTES:
        raise CredentialCipherError("invalid secret envelope")
    nonce, ciphertext = payload[:_NONCE_BYTES], payload[_NONCE_BYTES:]
    for key_material in [_primary_key(), *_previous_keys()]:
        try:
            plaintext = AESGCM(_derive_key(key_material)).decrypt(nonce, ciphertext, None)
        except Exception:
            logger.debug("secret envelope decrypt attempt failed")
            continue
        return plaintext.decode("utf-8")
    raise CredentialCipherError("secret decryption failed")
