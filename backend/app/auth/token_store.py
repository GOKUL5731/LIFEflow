import base64
import json
import secrets
from datetime import datetime
from pathlib import Path
from typing import Any

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC


class TokenStore:
    def __init__(self, encryption_key: bytes):
        self.cipher = Fernet(encryption_key)
    
    def encrypt_token(self, token_data: dict[str, Any]) -> str:
        json_data = json.dumps(token_data)
        return self.cipher.encrypt(json_data.encode()).decode()
    
    def decrypt_token(self, encrypted: str) -> dict[str, Any]:
        decrypted = self.cipher.decrypt(encrypted.encode())
        return json.loads(decrypted.decode())
    
    def store_token(self, storage_path: Path, token_data: dict[str, Any]) -> None:
        storage_path.parent.mkdir(parents=True, exist_ok=True)
        encrypted = self.encrypt_token(token_data)
        storage_path.write_text(encrypted)
    
    def load_token(self, storage_path: Path) -> dict[str, Any] | None:
        if not storage_path.exists():
            return None
        encrypted = storage_path.read_text()
        return self.decrypt_token(encrypted)
    
    def delete_token(self, storage_path: Path) -> None:
        if storage_path.exists():
            storage_path.unlink()


def derive_key(password: str, salt: bytes) -> bytes:
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=480000,
    )
    return base64.urlsafe_b64encode(kdf.derive(password.encode()))


def get_or_create_encryption_key(key_file: Path, password: str | None = None) -> bytes:
    if key_file.exists():
        return key_file.read_bytes()
    
    if password:
        salt = secrets.token_bytes(16)
        key = derive_key(password, salt)
        key_file.parent.mkdir(parents=True, exist_ok=True)
        key_file.write_bytes(key)
        return key
    
    key = Fernet.generate_key()
    key_file.parent.mkdir(parents=True, exist_ok=True)
    key_file.write_bytes(key)
    return key
