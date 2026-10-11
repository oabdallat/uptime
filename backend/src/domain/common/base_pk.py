from uuid import UUID, uuid4

from sqlalchemy import Integer, Uuid
from sqlalchemy.orm import Mapped, mapped_column

ID_SORT_ORDER = -100


class UUIDPK:
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4, index=True, sort_order=ID_SORT_ORDER
    )


class IntPK:
    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, index=True, sort_order=ID_SORT_ORDER
    )
