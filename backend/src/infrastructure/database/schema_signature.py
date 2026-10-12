from __future__ import annotations

import hashlib
from collections.abc import Callable, Iterable
from typing import Any

_IGNORED_TABLES = ("alembic_version",)

RowFetcher = Callable[[str], Iterable[tuple[Any, ...]]]


def schema_signature(fetch: RowFetcher) -> str:
    tables = [
        row[0]
        for row in fetch(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )
        if row[0] not in _IGNORED_TABLES
    ]
    lines = []
    for table in tables:
        for _cid, name, column_type, not_null, _default, primary_key in fetch(
            f'PRAGMA table_info("{table}")'
        ):
            lines.append(f"{table}.{name}:{column_type}:{not_null}:{primary_key}")
    return hashlib.sha256("\n".join(sorted(lines)).encode("utf-8")).hexdigest()
