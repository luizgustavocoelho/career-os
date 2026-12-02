"""Encryption utilities for sensitive data at rest."""

import base64

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from app.config import settings


def _get_fernet() -> Fernet:
    """Get Fernet instance for encryption/decryption."""
    cfg = settings()
    if not cfg.encryption_key:
        # In development, generate a deterministic key from a fixed salt
        # In production, ENCRYPTION_KEY must be set in environment
        if cfg.environment == "production":
            raise RuntimeError("ENCRYPTION_KEY must be set in production environment")
        # Development fallback - deterministic but not secure
        salt = b"careeros-dev-salt"
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        key = base64.urlsafe_b64encode(kdf.derive(b"careeros-dev-password"))
        return Fernet(key)

    # Use provided encryption key
    key = cfg.encryption_key
    # Ensure key is 32 bytes base64 encoded
    if len(key) != 44:  # base64 encoded 32 bytes = 44 chars
        # Try to derive from provided key
        salt = b"careeros-key-derivation"
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        key = base64.urlsafe_b64encode(kdf.derive(key.encode())).decode()

    return Fernet(key.encode())


def encrypt_secret(plaintext: str) -> str:
    """Encrypt a secret (e.g., TOTP base32 secret) for storage."""
    f = _get_fernet()
    return f.encrypt(plaintext.encode()).decode()


def decrypt_secret(ciphertext: str) -> str:
    """Decrypt a secret for use."""
    f = _get_fernet()
    return f.decrypt(ciphertext.encode()).decode()


def generate_encryption_key() -> str:
    """Generate a new encryption key for production use."""
    return Fernet.generate_key().decode()
