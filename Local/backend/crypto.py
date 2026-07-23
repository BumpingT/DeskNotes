"""
DeskNotes — Password encryption using stdlib only (hashlib + hmac + base64 + os.urandom)
DeskNotes — 纯标准库实现的密码加密（hashlib + hmac + base64 + os.urandom）

Scheme / 加密方案:
  - Key derivation: PBKDF2-HMAC-SHA256 (100,000 iterations)
    密钥派生：PBKDF2-HMAC-SHA256（10万次迭代）
  - Encryption: HMAC-SHA256 based stream cipher (CTR mode equivalent)
    加密：基于 HMAC-SHA256 的流密码（等效 CTR 模式）
  - Integrity: HMAC-SHA256 tag appended
    完整性校验：附加 HMAC-SHA256 标签
"""
import hashlib
import hmac
import base64
import os

# ---- Constants（常量） ----
PBKDF2_ITERATIONS = 100000    # PBKDF2 迭代次数
SALT_BYTES = 16               # 盐值字节数
KEY_BYTES = 32                # 256 位密钥
HMAC_KEY_INFO = b"desknotes-enc-key"      # HMAC 加密密钥派生信息
HMAC_AUTH_INFO = b"desknotes-auth-key"    # HMAC 认证密钥派生信息
STREAM_NONCE = b"DeskNotesCTR01"          # 16 字节固定应用 nonce


def _derive_keys(master_password: str, salt: bytes):
    """Derive encryption key and HMAC auth key from master password + salt.
       从主密码 + 盐值派生加密密钥和 HMAC 认证密钥。
    """
    raw = hashlib.pbkdf2_hmac(
        "sha256",
        master_password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
        dklen=KEY_BYTES * 2,
    )
    enc_key = raw[:KEY_BYTES]      # 前 32 字节：加密密钥
    auth_key = raw[KEY_BYTES:]     # 后 32 字节：认证密钥
    return enc_key, auth_key


def _hmac_stream(enc_key: bytes, plaintext_len: int) -> bytes:
    """Generate a keystream of plaintext_len bytes using HMAC-SHA256 in CTR mode.
       使用 HMAC-SHA256 CTR 模式生成指定长度的密钥流。
    """
    keystream = b""
    counter = 0
    while len(keystream) < plaintext_len:
        counter_bytes = counter.to_bytes(4, "big")
        block = hmac.new(enc_key, STREAM_NONCE + counter_bytes, "sha256").digest()
        keystream += block
        counter += 1
    return keystream[:plaintext_len]


def encrypt(master_password: str, plaintext: str) -> str:
    """
    Encrypt plaintext.
    加密明文。

    Returns base64-encoded string: salt(16) + ciphertext + hmac_tag(32)
    返回 base64 编码字符串：salt(16) + 密文 + hmac_tag(32)
    """
    salt = os.urandom(SALT_BYTES)
    enc_key, auth_key = _derive_keys(master_password, salt)

    plain_bytes = plaintext.encode("utf-8")
    keystream = _hmac_stream(enc_key, len(plain_bytes))
    ciphertext = bytes(a ^ b for a, b in zip(plain_bytes, keystream))  # XOR 加密

    tag = hmac.new(auth_key, salt + ciphertext, "sha256").digest()      # 完整性标签

    payload = salt + ciphertext + tag
    return base64.b64encode(payload).decode("ascii")


def decrypt(master_password: str, encrypted: str) -> str:
    """
    Decrypt and verify integrity.
    解密并验证完整性。

    Returns plaintext, or raises ValueError on tamper detection.
    返回明文，若数据被篡改则抛出 ValueError。
    """
    payload = base64.b64decode(encrypted)
    if len(payload) < SALT_BYTES + 32:
        raise ValueError("Invalid encrypted payload")

    salt = payload[:SALT_BYTES]
    tag = payload[-32:]
    ciphertext = payload[SALT_BYTES:-32]

    enc_key, auth_key = _derive_keys(master_password, salt)

    expected_tag = hmac.new(auth_key, salt + ciphertext, "sha256").digest()
    if not hmac.compare_digest(tag, expected_tag):
        raise ValueError("Decryption failed: data integrity check failed (wrong password or tampered data)")

    keystream = _hmac_stream(enc_key, len(ciphertext))
    plain_bytes = bytes(a ^ b for a, b in zip(ciphertext, keystream))
    return plain_bytes.decode("utf-8")


def hash_password(password: str) -> str:
    """Hash a password for storage (e.g., app lock).
       对密码进行哈希存储（例如用于应用锁）。
    """
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return base64.b64encode(salt + dk).decode("ascii")


def verify_password(stored: str, provided: str) -> bool:
    """Verify a password against its stored hash.
       验证密码与存储的哈希是否匹配。
    """
    payload = base64.b64decode(stored)
    salt = payload[:16]
    dk = payload[16:]
    check = hashlib.pbkdf2_hmac("sha256", provided.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return hmac.compare_digest(dk, check)
