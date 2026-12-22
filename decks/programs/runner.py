"""Start the process of a program script, with no access to the machine of the server.

A script is hostile input. It never runs in the server process, and it never runs without a
sandbox: a platform that has none runs no program. Another runner, such as one that starts a
container, has the same ``start`` method.
"""

import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Protocol

from decks import limits

SANDBOX_EXEC = Path("/usr/bin/sandbox-exec")
# The system calls of System V shared memory, semaphores and message queues (251 to 265). Their
# objects outlive the process, and `(deny ipc-sysv*)` does not stop them.
SYSV_IPC = " ".join(f"(syscall-number {number})" for number in range(251, 266))
CHILD = Path(__file__).with_name("child.py")


class ProgramRunner(Protocol):
    async def start(self) -> asyncio.subprocess.Process:
        """Start a process that runs ``child.py`` and talks on its standard streams."""
        ...


class ProcessRunner:
    """Run the child as a local process with an empty environment."""

    def command(self, source: str) -> list[str]:
        raise NotImplementedError

    async def start(self) -> asyncio.subprocess.Process:
        return await asyncio.create_subprocess_exec(
            *self.command(CHILD.read_text(encoding="utf-8")),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
            env={},
            cwd="/",
            limit=limits.PROGRAM_OUTPUT_BYTES.value,  # the longest line
        )


class SandboxExecRunner(ProcessRunner):
    """Run the child under a macOS sandbox profile that denies all that Python does not need.

    It can read the Python installation and the system libraries, and nothing else: no network,
    no write, no other process.
    """

    def __init__(self, python: Path | None = None) -> None:
        prefix = Path(sys.base_prefix).resolve()
        self._version = f"python{sys.version_info.major}.{sys.version_info.minor}"
        self._python = python or Path(os.path.realpath(prefix / "bin" / self._version))
        self._library = prefix / "lib"

    @property
    def profile(self) -> str:
        python = json.dumps(str(self._python))
        standard = json.dumps(str(self._library / self._version))
        shared = json.dumps(str(self._library / f"lib{self._version}.dylib"))
        # `process-info*`: without this rule, `sysctl` gives the environment of the server, also
        # though the profile denies by default. The dynamic loader reads the entry `/`.
        return (
            "(version 1)(deny default)(deny process-info*)"
            f"(deny syscall-unix {SYSV_IPC})"
            f"(allow process-exec (literal {python}))"
            f'(allow file-read* (literal "/") (literal {python}) (literal {shared})'
            f' (subpath {standard}) (subpath "/usr/lib"))'
        )

    def command(self, source: str) -> list[str]:
        python = str(self._python)
        return [str(SANDBOX_EXEC), "-p", self.profile, python, "-I", "-S", "-B", "-c", source]


def sandbox_runner() -> ProgramRunner | None:
    """The runner of this platform, or ``None`` when it has no sandbox."""
    if sys.platform == "darwin" and SANDBOX_EXEC.exists():
        return SandboxExecRunner()
    return None
