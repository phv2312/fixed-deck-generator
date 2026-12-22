"""List the caps, the holds and the overrides of the user.

uv run python -m decks.audit [--projects projects]
"""

import argparse
import asyncio
from pathlib import Path

from decks import limits
from decks.models.holds import HOLD_RULES
from decks.repos import ProjectRepositories
from decks.settings import Settings
from decks.storages.local import LocalStorage


class Audit:
    """What the application may do, what stops it, and what the users let pass."""

    def __init__(self, repositories: ProjectRepositories) -> None:
        self._repositories = repositories

    @staticmethod
    def caps() -> list[str]:
        caps = {n: v for n, v in vars(limits).items() if isinstance(v, limits.Cap)}
        return [f"{name} = {cap.value}: {cap.reason}" for name, cap in caps.items()]

    @staticmethod
    def holds() -> list[str]:
        return [
            f"{code.value} ({rule.kind}): {rule.reason}; {rule.way_forward}"
            for code, rule in HOLD_RULES.items()
        ]

    async def overrides(self) -> dict[str, int]:
        """How often the user let a hold pass, for each project that did it."""
        counts = {}
        for project_id in await self._repositories.ids():
            repos = await self._repositories.for_project(project_id)
            if count := len((await repos.review.log()).overrides):
                counts[project_id] = count
        return counts

    async def report(self) -> str:
        overrides = await self.overrides()
        lines = [
            "Caps (the defaults; some DECKS_* settings change them)",
            *self.caps(),
            "",
            "Holds",
            *self.holds(),
            "",
            "Overrides",
        ]
        lines += [f"{project}: {count}" for project, count in overrides.items()]
        lines.append(f"total: {sum(overrides.values())}")
        return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--projects", type=Path, default=Settings().projects_root)
    root = parser.parse_args().projects
    repositories = ProjectRepositories(LocalStorage(root), lambda pid: LocalStorage(root / pid))
    print(asyncio.run(Audit(repositories).report()))


if __name__ == "__main__":
    main()
