from src.infrastructure.services.security.key_holder import key_holder


class KeyHolderFieldCipher:
    @property
    def is_available(self) -> bool:
        return key_holder.is_unlocked()

    def encrypt(self, plaintext: str) -> str:
        return key_holder.require_fernet().encrypt(plaintext.encode()).decode()

    def decrypt(self, token: str) -> str:
        return key_holder.require_fernet().decrypt(token.encode()).decode()
