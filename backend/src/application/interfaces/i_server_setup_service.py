from abc import ABC, abstractmethod

from src.application.dto.server_setup.requests import DatabaseChoiceRequest


class IServerSetupService(ABC):
    @abstractmethod
    def is_required(self) -> bool:
        """True until the first-run setup (database and admin account) has been completed."""

    @abstractmethod
    def database_kind(self) -> str:
        """`sqlite` or `postgresql`: the database the process is connected to now."""

    @abstractmethod
    def verify_code(self, code: str) -> bool:
        """The one-time code printed in the server log, which proves the caller controls the server."""

    @abstractmethod
    async def test_database(self, database: DatabaseChoiceRequest) -> str | None:
        """None when the database accepts a connection, otherwise the reason it does not."""

    @abstractmethod
    async def complete(self, database: DatabaseChoiceRequest, username: str, password: str) -> str | None:
        """Switches to the database, creates the schema and the admin. Returns an i18n key on failure."""
