from pathlib import Path

import pytest
from pydantic_ai.workspaces import LocalWorkspaceBackend, Workspace

from decks.slides.chrome import Chrome


@pytest.fixture
def chrome(tmp_path: Path) -> Chrome:
    return Chrome(Workspace(LocalWorkspaceBackend(tmp_path)))
