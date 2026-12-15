"""Write `docs/slide-catalog/` from the builder registry and the sample of each kind.

    uv run python -m examples.build_slide_catalog

Each family gets one page. Each kind shows a preview, the description for the LLM and the
parameters that an LLM must supply. The preview is the sample slide, drawn by Chrome.
"""

import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from types import ModuleType
from typing import Any

from decks.builders import FAMILIES, REGISTRY
from decks.builders.base import BaseBuilder
from decks.builders.templates import TemplateLibrary
from decks.models.theme import DEFAULT_THEME
from decks.render.htmldoc.services import HtmlRenderer
from decks.visuals.exceptions import ChromeNotFoundError
from decks.visuals.rasterizer import Rasterizer

CATALOG_DIR = Path(__file__).resolve().parent.parent / "docs" / "slide-catalog"
PREVIEW_SIZE = "1280,720"
CHROME_TIMEOUT = 60


class CatalogWriter:
    def __init__(
        self, directory: Path = CATALOG_DIR, library: TemplateLibrary | None = None
    ) -> None:
        self._dir = directory
        self._library = library or TemplateLibrary()
        self._chrome = Rasterizer.find_chrome()

    def write(self) -> None:
        if self._chrome is None:
            raise ChromeNotFoundError
        shutil.rmtree(self._dir, ignore_errors=True)
        self._dir.mkdir(parents=True)
        for family in FAMILIES:
            self._preview_family(family)
            (self._dir / f"{family.FAMILY}.md").write_text(self._family_page(family))
        (self._dir / "README.md").write_text(self._index())

    def _blurb(self, family: ModuleType) -> str:
        first = (family.__doc__ or "").splitlines()[0]
        return first.split(": ", 1)[-1].strip()

    def _index(self) -> str:
        rows = [
            f"| [{f.FAMILY}]({f.FAMILY}.md) | {self._blurb(f)} | {len(f.BUILDERS)} |"
            for f in FAMILIES
        ]
        return "\n".join(
            [
                "# Slide catalog",
                "",
                "A generator makes these pages from the builder registry. Each family page shows "
                "its slides with a preview, the LLM-facing description, and the parameters that "
                "an LLM must supply.",
                "",
                "Do not edit these pages. Change the builder or the spec model, then run "
                "`uv run python -m examples.build_slide_catalog`.",
                "",
                "| family | description | slides |",
                "|---|---|---:|",
                *rows,
                "",
            ]
        )

    def _family_page(self, family: ModuleType) -> str:
        name = family.FAMILY
        rows = [self._row(name, builder) for builder in family.BUILDERS]
        return "\n".join(
            [
                f"# {name}",
                "",
                "[← All families](README.md)",
                "",
                f"{self._blurb(family)}",
                "",
                "| slide | preview & description | parameters |",
                "|---|---|---|",
                *rows,
                "",
            ]
        )

    def _row(self, family: str, builder: type[BaseBuilder]) -> str:
        kind = builder.TYPE
        image = f"images/{family}/{kind}.png"
        preview = (
            f'<a href="{image}"><img src="{image}" alt="{kind} slide preview" '
            'width="480" loading="lazy"></a>'
        )
        params = "<br>".join(self._parameters(builder.SPEC.model_json_schema()))
        return f"| `{kind}` | {preview}<br>{builder.DESCRIPTION} | {params} |"

    def _parameters(self, schema: dict[str, Any]) -> list[str]:
        defs = schema.get("$defs", {})
        lines: list[str] = []
        self._walk(schema, defs, "", lines)
        return lines

    def _walk(
        self, schema: dict[str, Any], defs: dict[str, Any], prefix: str, out: list[str]
    ) -> None:
        required = set(schema.get("required", []))
        for name, field in schema.get("properties", {}).items():
            if name == "type" and not prefix:
                continue
            path = f"{prefix}{name}"
            note = "required" if name in required else "optional"
            if name not in required and "default" in field:
                note += f", default: {json.dumps(field['default'])}"
            text = self._described(field, defs)
            out.append(f"`{path}` ({self._type(field, defs)}, {note}): {text}")
            item = self._item(field, defs)
            if item is not None:
                self._walk(item, defs, f"{path}[].", out)
            elif (inner := self._object(field, defs)) is not None:
                self._walk(inner, defs, f"{path}.", out)

    def _resolve(self, field: dict[str, Any], defs: dict[str, Any]) -> dict[str, Any]:
        if "$ref" in field:
            return defs[field["$ref"].rsplit("/", 1)[-1]]
        return field

    def _described(self, field: dict[str, Any], defs: dict[str, Any]) -> str:
        return field.get("description") or self._resolve(field, defs).get("description", "")

    def _variants(self, field: dict[str, Any]) -> list[dict[str, Any]]:
        return [v for v in field.get("anyOf", []) if v.get("type") != "null"] or [field]

    def _item(self, field: dict[str, Any], defs: dict[str, Any]) -> dict[str, Any] | None:
        for variant in self._variants(field):
            if variant.get("type") == "array":
                inner = self._resolve(variant.get("items", {}), defs)
                if "properties" in inner:
                    return inner
        return None

    def _object(self, field: dict[str, Any], defs: dict[str, Any]) -> dict[str, Any] | None:
        for variant in self._variants(field):
            inner = self._resolve(variant, defs)
            if "properties" in inner and variant.get("type") != "array":
                return inner
        return None

    def _type(self, field: dict[str, Any], defs: dict[str, Any]) -> str:
        parts = []
        for variant in field.get("anyOf", [field]):
            resolved = self._resolve(variant, defs)
            if "enum" in resolved:
                parts.append(" | ".join(json.dumps(v) for v in resolved["enum"]))
            elif resolved.get("type") == "array":
                inner = self._resolve(resolved.get("items", {}), defs)
                parts.append(f"list[{self._name(inner)}]")
            elif variant.get("type") == "null":
                parts.append("None")
            else:
                parts.append(self._name(resolved))
        return " | ".join(parts)

    def _name(self, schema: dict[str, Any]) -> str:
        if "properties" in schema:
            return schema.get("title", "object")
        return schema.get("type", "any")

    def _preview_family(self, family: ModuleType) -> None:
        target = self._dir / "images" / family.FAMILY
        target.mkdir(parents=True)
        with tempfile.TemporaryDirectory() as scratch:
            for builder in family.BUILDERS:
                kind = builder.TYPE
                if REGISTRY.family_of(kind) != family.FAMILY:
                    continue
                deck = self._library.preview(kind, DEFAULT_THEME)
                html = Path(scratch) / f"{kind}.html"
                html.write_text(HtmlRenderer(deck).slide_document(0), encoding="utf-8")
                self._shoot(html, target / f"{kind}.png")

    def _shoot(self, html: Path, png: Path) -> None:
        assert self._chrome is not None
        subprocess.run(
            [
                self._chrome,
                "--headless=new",
                "--hide-scrollbars",
                f"--window-size={PREVIEW_SIZE}",
                f"--screenshot={png}",
                html.as_uri(),
            ],
            check=True,
            capture_output=True,
            timeout=CHROME_TIMEOUT,
        )


if __name__ == "__main__":
    CatalogWriter().write()
