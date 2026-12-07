from pydantic import BaseModel, ValidationError


def parse_output[T: BaseModel](output: object, model: type[T]) -> T | None:
    """Return a tool output as ``model``, or ``None`` when it is not that model.

    A tool returns JSON text. A failed call returns the text of ``tool_error``, which is not JSON
    of ``model``.
    """
    if not isinstance(output, str):
        return None
    try:
        return model.model_validate_json(output)
    except ValidationError:
        return None
