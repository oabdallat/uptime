from abc import ABC, abstractmethod


class IAutostartService(ABC):
    @abstractmethod
    def is_available(self) -> bool:
        ...

    @abstractmethod
    def is_enabled(self) -> bool: ...

    @abstractmethod
    def set_enabled(self, enabled: bool) -> None:
        ...
