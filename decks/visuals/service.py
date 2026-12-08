import asyncio

from decks.models.theme import ThemeName
from decks.repos.assets import AssetRepository
from decks.visuals.checker import SvgChecker
from decks.visuals.exceptions import VisualError
from decks.visuals.models import (
    PICTURE_SIZE,
    VisualIssue,
    VisualKind,
    VisualManifest,
    VisualResult,
)
from decks.visuals.rasterizer import Rasterizer

CONTENT_WARNING = "content_not_verified: numbers and labels are not checked; treat it as a draft"


class VisualService:
    def __init__(
        self,
        assets: AssetRepository,
        rasterizer: Rasterizer | None = None,
        checker: SvgChecker | None = None,
    ) -> None:
        self._assets = assets
        self._rasterizer = rasterizer or Rasterizer()
        self._checker = checker or SvgChecker()
        self._lock = asyncio.Lock()

    @property
    def available(self) -> bool:
        return self._rasterizer.available

    async def check(self, svg: str, theme: ThemeName) -> list[VisualIssue]:
        pixels = PICTURE_SIZE
        issues = self._checker.static(svg, pixels)
        if any(i.severity == "error" for i in issues):
            return issues
        try:
            measurement = await self._rasterizer.measure(svg, pixels, theme)
        except VisualError as exc:
            return [
                *issues,
                VisualIssue(
                    code="render_failed",
                    severity="error",
                    message=str(exc),
                    suggestion="Simplify the SVG and try again.",
                ),
            ]
        return [*issues, *self._checker.geometry(measurement, pixels)]

    async def save(
        self, kind: VisualKind, alt: str, svg: str, theme: ThemeName, parent: str | None = None
    ) -> VisualResult:
        issues = await self.check(svg, theme)
        if any(i.severity == "error" for i in issues):
            return VisualResult(ok=False, issues=issues)
        try:
            png = await self._rasterizer.render(svg, PICTURE_SIZE, theme)
        except VisualError as exc:
            failure = VisualIssue(
                code="render_failed",
                severity="error",
                message=str(exc),
                suggestion="Simplify the SVG and try again.",
            )
            return VisualResult(ok=False, issues=[*issues, failure])
        warnings = [CONTENT_WARNING, *(i.message for i in issues)]
        async with self._lock:
            visual_id = await self._assets.next_id()
            manifest = VisualManifest(
                id=visual_id, kind=kind, alt=alt, theme=theme, warnings=warnings, parent=parent
            )
            await self._assets.save(manifest, svg, png)
        width, height = PICTURE_SIZE
        return VisualResult(
            ok=True,
            id=visual_id,
            path=self._assets.relative_path(visual_id),
            alt=alt,
            width=width,
            height=height,
            warnings=warnings,
        )

    async def sync(self, theme: ThemeName) -> list[str]:
        warnings: list[str] = []
        for manifest in await self._assets.manifests():
            if manifest.theme == theme:
                continue
            svg = await self._assets.svg(manifest.id)
            if svg is None:
                warnings.append(f"asset {manifest.id}: the SVG source is missing")
                continue
            try:
                png = await self._rasterizer.render(svg, PICTURE_SIZE, theme)
            except VisualError as exc:
                warnings.append(f"asset {manifest.id}: {exc}")
                continue
            await self._assets.save_png(manifest.model_copy(update={"theme": theme}), png)
        return warnings

    async def prune(self, in_use: set[str]) -> list[str]:
        """Delete the pictures that an edit made and that nothing uses. Return their ids.

        A picture that did not come from an edit stays: the plan may still name it.
        """
        gone = [m.id for m in await self._assets.manifests() if m.parent and m.id not in in_use]
        for visual_id in gone:
            await self._assets.delete(visual_id)
        return gone

    async def usable(self, path: str) -> bool:
        return await self._assets.exists(path)
