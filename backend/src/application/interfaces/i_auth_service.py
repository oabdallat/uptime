from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from src.domain.entities.aggregates.endpoint.endpoint import Endpoint
from src.domain.entities.project_environment import ProjectEnvironment
from src.domain.enums.auth_type_enum import AuthTypeEnum

AuthSource = ProjectEnvironment | Endpoint


@dataclass(frozen=True)
class RequestAuth:
    """What authentication adds to an outgoing request."""

    headers: dict[str, str] = field(default_factory=dict)
    query_params: dict[str, str] = field(default_factory=dict)


NO_AUTH = RequestAuth()


class IAuthService(ABC):
    @abstractmethod
    def stored_refresh_token(self, environment: ProjectEnvironment) -> str | None:
        """The environment's cached refresh token in clear text, or None if none is stored."""

    @abstractmethod
    async def with_auth_retry[T](
        self,
        source: AuthSource,
        verify: bool,
        send: Callable[[RequestAuth], Awaitable[T]],
        is_unauthorized: Callable[[T], bool],
    ) -> T:
        """Calls ``send`` with the source's credentials; on a 401 renews token-based ones and retries."""

    @abstractmethod
    async def authenticate_once(
        self, auth_type: AuthTypeEnum, config: dict[str, Any], verify: bool
    ) -> RequestAuth:
        """Credentials for settings that aren't saved (nothing is cached)."""
