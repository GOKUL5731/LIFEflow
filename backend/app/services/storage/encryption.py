import os
import base64
from typing import Tuple
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend

class VaultEncryption:
    def __init__(self, master_key_base64: str):
        if not master_key_base64 or master_key_base64 == "generate_a_secure_random_32_byte_base64_key_here":
            # For development safety fallback if not configured properly
            self.key = b"0" * 32
        else:
            try:
                decoded = base64.b64decode(master_key_base64)
                if len(decoded) != 32:
                    raise ValueError("Key must be 32 bytes for AES-256")
                self.key = decoded
            except Exception:
                self.key = b"0" * 32

    def encrypt_file(self, input_path: str, output_path: str) -> Tuple[str, str]:
        """Encrypts a file with AES-256-GCM. Returns (nonce_hex, ciphertext_hash_hex)"""
        nonce = os.urandom(12)
        cipher = Cipher(algorithms.AES(self.key), modes.GCM(nonce), backend=default_backend())
        encryptor = cipher.encryptor()
        
        with open(input_path, 'rb') as f_in, open(output_path, 'wb') as f_out:
            ciphertext = encryptor.update(f_in.read()) + encryptor.finalize()
            # GCM Tag must be stored to authenticate on decryption.
            # We append it to the end of the ciphertext for storage.
            f_out.write(ciphertext)
            f_out.write(encryptor.tag)
            
        import hashlib
        hasher = hashlib.sha256()
        with open(output_path, 'rb') as f_out_hash:
            hasher.update(f_out_hash.read())
            
        return nonce.hex(), hasher.hexdigest()

    def decrypt_file(self, input_path: str, output_path: str, nonce_hex: str):
        """Decrypts an AES-256-GCM encrypted file."""
        nonce = bytes.fromhex(nonce_hex)
        with open(input_path, 'rb') as f_in:
            data = f_in.read()
            ciphertext = data[:-16]
            tag = data[-16:]
            
        cipher = Cipher(algorithms.AES(self.key), modes.GCM(nonce, tag), backend=default_backend())
        decryptor = cipher.decryptor()
        
        plaintext = decryptor.update(ciphertext) + decryptor.finalize()
        
        with open(output_path, 'wb') as f_out:
            f_out.write(plaintext)
