class VaultAlreadyProtectedError(Exception):
    def __init__(self) -> None:
        super().__init__("A master password is already set.")


class VaultNotProtectedError(Exception):
    def __init__(self) -> None:
        super().__init__("No master password is set.")
