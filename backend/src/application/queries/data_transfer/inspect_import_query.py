from __future__ import annotations

from dataclasses import dataclass

from src.application.common.data_transfer.envelope import DataFileCodec
from src.application.common.data_transfer.importer import DataImporter
from src.application.common.failure import Failure
from src.application.dto.data_transfer.responses import ImportPreviewDTO
from src.domain.interfaces.i_data_transfer_repository import IDataTransferRepository


@dataclass(frozen=True)
class InspectImportQuery:
    content: str
    password: str | None = None


class InspectImportQueryHandler:
    def __init__(self, repository: IDataTransferRepository, codec: DataFileCodec) -> None:
        self._codec = codec
        self._importer = DataImporter(repository)

    async def handle(self, query: InspectImportQuery) -> ImportPreviewDTO | Failure:
        header = self._codec.peek(query.content)
        if isinstance(header, Failure):
            return header

        if header.encrypted and not query.password:
            return ImportPreviewDTO(
                encrypted=True,
                requires_password=True,
                exported_at=header.exported_at,
                app_version=header.app_version,
                items=[],
            )

        decoded = await self._codec.decode(query.content, query.password)
        if isinstance(decoded, Failure):
            return decoded

        return ImportPreviewDTO(
            encrypted=header.encrypted,
            requires_password=False,
            exported_at=header.exported_at,
            app_version=header.app_version,
            items=await self._importer.preview(decoded.payload),
        )
