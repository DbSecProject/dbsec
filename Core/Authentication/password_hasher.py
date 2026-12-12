"""DEV implementation, owned by the Encryption member (M5). Keep these two function signatures."""

import hashlib
import hmac
import os

ITERATIONS = 200_000
SALT_BYTES = 16
KEY_BYTES = 32


def hash_password(password: str) -> bytes:
    """Return salt + derived key, ready to store in VARBINARY(512)."""
    salt = os.urandom(SALT_BYTES)
    key = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, ITERATIONS, dklen=KEY_BYTES
    )
    return salt + key


def verify_password(password: str, stored: bytes) -> bool:
    """Check a password against a stored salt + key value."""
    if not stored:
        return False

    stored = bytes(stored)  # pyodbc returns VARBINARY as bytearray
    if len(stored) != SALT_BYTES + KEY_BYTES:
        return False

    salt, expected = stored[:SALT_BYTES], stored[SALT_BYTES:]
    actual = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, ITERATIONS, dklen=KEY_BYTES
    )
    return hmac.compare_digest(actual, expected)
