"""The reply of a model to a call of a program."""

import json

from pydantic import JsonValue

JSON_TYPES: dict[str, type | tuple[type, ...]] = {
    "object": dict,
    "array": list,
    "string": str,
    "integer": int,
    "number": (int, float),
    "boolean": bool,
    "null": type(None),
}


class ReplySchema:
    """The part of JSON Schema that a program uses: type, properties, required, items, enum."""

    def __init__(self, schema: dict[str, JsonValue]) -> None:
        self._schema = schema

    @property
    def text(self) -> str:
        return json.dumps(self._schema, ensure_ascii=False)

    def parse(self, reply: str) -> JsonValue:
        """The JSON value of ``reply``. Raise ``ValueError`` when it does not fit."""
        text = reply.strip().removeprefix("```json").removeprefix("```").removesuffix("```")
        value = json.loads(text)
        self._check(value, self._schema, "answer")
        return value

    def _check(self, value: JsonValue, schema: object, where: str) -> None:
        if not isinstance(schema, dict):
            return
        name = schema.get("type")
        kind = JSON_TYPES.get(name) if isinstance(name, str) else None
        if kind and (not isinstance(value, kind) or (kind is not bool and type(value) is bool)):
            message = f"{where} is not of type {name}"
            raise ValueError(message)
        options = schema.get("enum")
        if isinstance(options, list) and value not in options:
            message = f"{where} is not one of {options}"
            raise ValueError(message)
        properties, required = schema.get("properties"), schema.get("required")
        if isinstance(value, dict):
            for key in required if isinstance(required, list) else []:
                if key not in value:
                    message = f"{where} has no {key}"
                    raise ValueError(message)
            for key, part in properties.items() if isinstance(properties, dict) else []:
                if key in value:
                    self._check(value[key], part, f"{where}.{key}")
        if isinstance(value, list):
            for number, item in enumerate(value):
                self._check(item, schema.get("items"), f"{where}[{number}]")
