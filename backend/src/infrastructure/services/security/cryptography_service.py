import json
from typing import Any, Dict

from src.application.interfaces.i_cryptography_service import ICryptographyService
from src.infrastructure.services.security.key_holder import key_holder


class CryptographyService(ICryptographyService):
    def encrypt_data(self, data: Dict[str, Any]) -> str:
        json_data = json.dumps(data, default=str, separators=(",", ":"))
        return key_holder.require_fernet().encrypt(json_data.encode()).decode()

    def decrypt_data(self, encrypted_data: str) -> Dict[str, Any]:
        decrypted = key_holder.require_fernet().decrypt(encrypted_data.encode())
        return json.loads(decrypted.decode())

    def encrypt_string(self, auth_data: str) -> str:
        return key_holder.require_fernet().encrypt(auth_data.encode()).decode()

    def decrypt_string(self, encrypted_auth: str) -> str:
        return key_holder.require_fernet().decrypt(encrypted_auth.encode()).decode()
