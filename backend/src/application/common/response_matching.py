from typing import Any

import jsonschema


def matches_json_shape(expected: Any, actual: Any) -> bool:
    if expected is None:
        return True
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return False
        return all(k in actual and matches_json_shape(v, actual[k]) for k, v in expected.items())
    if isinstance(expected, list):
        if not isinstance(actual, list):
            return False
        if not expected:
            return True
        return all(matches_json_shape(expected[0], item) for item in actual)
    if isinstance(expected, bool):
        # bool must be checked before int/float — bool is an int subclass.
        return isinstance(actual, bool)
    if isinstance(expected, (int, float)):
        return isinstance(actual, (int, float)) and not isinstance(actual, bool)
    return type(expected) is type(actual)


def check_json_schema(schema: Any) -> None:
    """Raise ValueError unless `schema` is a usable JSON Schema (so a check can't fail on it later)."""
    if not isinstance(schema, dict):
        raise ValueError("expected_response must be a JSON Schema object")
    try:
        jsonschema.Draft202012Validator.check_schema(schema)
    except jsonschema.SchemaError as exc:
        raise ValueError(f"expected_response is not a valid JSON Schema: {exc.message}") from exc


def validate_json_schema(schema: dict[str, Any], actual: Any) -> list[str]:
    validator = jsonschema.Draft202012Validator(schema)
    return [error.message for error in validator.iter_errors(actual)]
