from abc import ABC, abstractmethod

from src.application.dto.notification.responses import ProjectDownDTO


class IEmailService(ABC):
    @abstractmethod
    async def send_project_down(self, notification: ProjectDownDTO, recipients: list[str]) -> bool:
        ...
