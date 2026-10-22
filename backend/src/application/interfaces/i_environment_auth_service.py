from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable

from src.domain.entities.project_environment import ProjectEnvironment


class IEnvironmentAuthService(ABC):
    @abstractmethod
    async def with_auth_retry[T](
        self,
        environment: ProjectEnvironment,
        verify: bool,
        send: Callable[[dict[str, str]], Awaitable[T]],
        is_unauthorized: Callable[[T], bool],
    ) -> T:
        """Calls ``send`` with the environment's bearer header, renewing credentials and retrying on 401."""
