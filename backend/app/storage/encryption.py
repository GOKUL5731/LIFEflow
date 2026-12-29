import os
from dataclasses import dataclass
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.config import settings
from app.storage.filesystem import sha256_bytes


@dataclass
class EncryptionResult:
    encrypted_path: Path
    nonce_hex: str
    ciphertext_hash: str
    key_reference: str
    encryption_version: str = "v1"
    algorithm: str = "AES-256-GCM"


def get_or_create_development_key() -> bytes:
    key_file = settings.encryption_key_file
    key_file.parent.mkdir(parents=True, exist_ok=True)
    if key_file.exists():
        return key_file.read_bytes()
    key = AESGCM.generate_key(bit_length=256)
    key_file.write_bytes(key)
    return key


def encrypt_file_for_backup(source: Path, owner_id: str) -> EncryptionResult:
    key = get_or_create_development_key()
    nonce = os.urandom(12)
    ciphertext = AESGCM(key).encrypt(nonce, source.read_bytes(), None)
    target = settings.storage_root / owner_id / "encrypted-backups" / f"{source.name}.lifeflow.enc"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(ciphertext)
    return EncryptionResult(
        encrypted_path=target,
        nonce_hex=nonce.hex(),
        ciphertext_hash=sha256_bytes(ciphertext),
        key_reference="local-dev-key-store",
    )


def decrypt_backup(encrypted_path: Path, nonce_hex: str) -> bytes:
    key = get_or_create_development_key()
    return AESGCM(key).decrypt(bytes.fromhex(nonce_hex), encrypted_path.read_bytes(), None)

