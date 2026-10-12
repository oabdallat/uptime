from abc import ABC, abstractmethod


class IOsNotifier(ABC):
    @abstractmethod
    async def notify(self, title: str, message: str) -> bool:
        """Shows a desktop notification. False when it could not be shown."""
