from __future__ import annotations

import dataclasses
import json
import types
from datetime import datetime
from typing import Any, ClassVar, Protocol, Union, get_args, get_origin, get_type_hints


class SettingsDataclass(Protocol):
    __dataclass_fields__: ClassVar[dict[str, dataclasses.Field[Any]]]


def group_name_for(settings_type: type[SettingsDataclass]) -> str:
    return settings_type.__name__


def hydrate[T: SettingsDataclass](settings_type: type[T], raw: dict[str, str]) -> T:
    instance = settings_type()
    hints = get_type_hints(settings_type)
    for field in dataclasses.fields(settings_type):
        if field.name not in raw:
            continue
        setattr(instance, field.name, _coerce(raw[field.name], hints[field.name]))
    return instance


def dehydrate[T: SettingsDataclass](instance: T) -> dict[str, str]:
    result: dict[str, str] = {}
    for field in dataclasses.fields(instance):
        value = getattr(instance, field.name)
        if value is None:
            continue
        result[field.name] = _stringify(value)
    return result


def _unwrap_optional(field_type: Any) -> Any:
    if get_origin(field_type) in (Union, types.UnionType):
        args = [a for a in get_args(field_type) if a is not type(None)]
        if len(args) == 1:
            return args[0]
    return field_type


def _coerce(value: str, field_type: Any) -> Any:
    field_type = _unwrap_optional(field_type)
    if field_type is bool:
        return value.strip().lower() == "true"
    if field_type is int:
        return int(value)
    if field_type is float:
        return float(value)
    if field_type is datetime:
        return datetime.fromisoformat(value)
    if get_origin(field_type) is list:
        return json.loads(value)
    return value


def _stringify(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, list):
        return json.dumps(value)
    return str(value)
