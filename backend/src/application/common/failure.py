from dataclasses import dataclass


@dataclass(frozen=True)
class Failure:
    code: str
    http_status: int = 400

    @classmethod
    def unauthorized(cls, code: str) -> "Failure":
        return cls(code=code, http_status=401)

    @classmethod
    def forbidden(cls, code: str) -> "Failure":
        return cls(code=code, http_status=403)

    @classmethod
    def not_found(cls, code: str) -> "Failure":
        return cls(code=code, http_status=404)

    @classmethod
    def conflict(cls, code: str) -> "Failure":
        return cls(code=code, http_status=409)

    @classmethod
    def locked(cls, code: str) -> "Failure":
        return cls(code=code, http_status=423)
