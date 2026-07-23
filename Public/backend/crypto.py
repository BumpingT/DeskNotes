"""
DeskNotes — Password encryption using AES-256-GCM (cryptography library)

Scheme:
  - Key derivation: PBKDF2-HMAC-SHA256 (100,000 iterations)
  - Encryption: AES-256-GCM (authenticated encryption)
  - Random nonce per encryption (12 bytes)
"""
import hashlib
import hmac
import base64
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes

# ---- Constants ----
PBKDF2_ITERATIONS = 100000
SALT_BYTES = 16
KEY_BYTES = 32      # AES-256
NONCE_BYTES = 12    # AES-GCM standard nonce size
TAG_BYTES = 16      # AES-GCM includes tag in ciphertext


def _derive_key(master_password: str, salt: bytes) -> bytes:
    """Derive a 32-byte AES-256 key from master password + salt using PBKDF2."""
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=KEY_BYTES,
        salt=salt,
        iterations=PBKDF2_ITERATIONS,
    )
    return kdf.derive(master_password.encode("utf-8"))


def encrypt(master_password: str, plaintext: str) -> str:
    """
    Encrypt plaintext with AES-256-GCM.

    Returns base64-encoded string: salt(16) + nonce(12) + ciphertext_with_tag(plaintext_len+16)
    """
    salt = os.urandom(SALT_BYTES)
    key = _derive_key(master_password, salt)
    nonce = os.urandom(NONCE_BYTES)
    aesgcm = AESGCM(key)
    ciphertext = aesgcm.encrypt(nonce, plaintext.encode("utf-8"), None)
    payload = salt + nonce + ciphertext
    return base64.b64encode(payload).decode("ascii")


def decrypt(master_password: str, encrypted: str) -> str:
    """
    Decrypt and verify integrity with AES-256-GCM.

    Returns plaintext, or raises ValueError on wrong password / tampered data.
    """
    payload = base64.b64decode(encrypted)
    if len(payload) < SALT_BYTES + NONCE_BYTES + TAG_BYTES + 1:
        raise ValueError("Invalid encrypted payload")

    salt = payload[:SALT_BYTES]
    nonce = payload[SALT_BYTES:SALT_BYTES + NONCE_BYTES]
    ciphertext = payload[SALT_BYTES + NONCE_BYTES:]

    key = _derive_key(master_password, salt)
    aesgcm = AESGCM(key)
    try:
        plain_bytes = aesgcm.decrypt(nonce, ciphertext, None)
    except Exception as e:
        raise ValueError(f"Decryption failed: {e}")
    return plain_bytes.decode("utf-8")


def hash_password(password: str) -> str:
    """Hash a password for storage (e.g., app lock)."""
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return base64.b64encode(salt + dk).decode("ascii")


def verify_password(stored: str, provided: str) -> bool:
    """Verify a password against its stored hash."""
    payload = base64.b64decode(stored)
    salt = payload[:16]
    dk = payload[16:]
    check = hashlib.pbkdf2_hmac("sha256", provided.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return hmac.compare_digest(dk, check)
