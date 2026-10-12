class EndpointNotFoundError(Exception):
    def __init__(self, endpoint_id: str | None = None) -> None:
        detail = (
            f"Endpoint with ID '{endpoint_id}' not found." if endpoint_id else "Endpoint not found."
        )
        super().__init__(detail)
