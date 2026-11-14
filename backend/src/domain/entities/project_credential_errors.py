class DuplicateCredentialNameError(Exception):
    def __init__(self, name: str) -> None:
        super().__init__(f"A credential named '{name}' already exists on this environment.")


class CredentialNotFoundError(Exception):
    def __init__(self, credential_id: str) -> None:
        super().__init__(f"No credential '{credential_id}' on this environment.")
