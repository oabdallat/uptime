from abc import ABC, abstractmethod

from src.application.dto.notification.responses import CredentialExpiryNotificationDTO, ProjectDownDTO


class IEmailService(ABC):
    @abstractmethod
    async def send_project_down(self, notification: ProjectDownDTO, recipients: list[str]) -> bool:
        ...

    @abstractmethod
    async def send_credentials_expiring(
        self, notification: CredentialExpiryNotificationDTO, recipients: list[str]
    ) -> bool:
        ...
