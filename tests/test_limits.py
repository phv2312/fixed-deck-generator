import ast
from pathlib import Path

from decks import limits

PACKAGE = Path(limits.__file__).parent
# Numbers that describe the slide or a file format. They bound no work, cost or time.
NOT_CAPS = {"CANVAS_W", "CANVAS_H", "TAKE_TOP", "MIN_FONT", "CHROME_BAR", "JPEG_QUALITY"}
CAP_ARGUMENTS = {"max_length", "le"}


def _is_number(node: ast.expr | None) -> bool:
    """A number that is written out, also as a product such as ``10 * 1024``."""
    if isinstance(node, ast.BinOp):
        return _is_number(node.left) and _is_number(node.right)
    return isinstance(node, ast.Constant) and type(node.value) in (int, float)


def _loose_caps(path: Path) -> list[str]:
    """The numbers in ``path`` that bound something and are not in the limits module."""
    found = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Assign | ast.AnnAssign):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            names = [t.id for t in targets if isinstance(t, ast.Name)]
            if _is_number(node.value):
                found += [n for n in names if n.isupper() and n not in NOT_CAPS]
        elif isinstance(node, ast.keyword) and node.arg in CAP_ARGUMENTS:
            if _is_number(node.value):
                found.append(f"{node.arg} at line {node.value.lineno}")
    return found


def test_every_cap_has_a_reason() -> None:  # FR-30
    caps = {name: value for name, value in vars(limits).items() if isinstance(value, limits.Cap)}

    assert caps
    assert [name for name, cap in caps.items() if not cap.reason.strip()] == []


def test_no_cap_is_outside_the_limits_module() -> None:  # FR-30
    loose = {
        str(path.relative_to(PACKAGE)): found
        for path in PACKAGE.rglob("*.py")
        if path.name != "limits.py" and (found := _loose_caps(path))
    }

    assert loose == {}
