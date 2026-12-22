import asyncio
import json
import sys
from pathlib import Path

import pytest
from pytest_mock import MockerFixture

from decks.programs.exceptions import ProgramFailedError
from decks.programs.models import Program
from decks.programs.runner import SandboxExecRunner, sandbox_runner
from decks.programs.session import ProgramSession

sandboxed = pytest.mark.skipif(sandbox_runner() is None, reason="needs macOS sandbox-exec")


async def run(script: str, *, silent_seconds: float = 20) -> object:
    program = Program(id="p", project_id="demo", goal="g", script=script, token_bound=1)

    async def answer(*_: object) -> str:
        return "ok"

    async def save(_: Program) -> None:
        pass

    session = ProgramSession(
        program, SandboxExecRunner(), answer=answer, save=save, silent_seconds=silent_seconds
    )
    async with asyncio.timeout(60):
        return await session.run()


def attempt(code: str) -> str:
    """A script whose result says how ``code`` ended."""
    return f"""
try:
{chr(10).join("    " + line for line in code.splitlines())}
    result = "allowed"
except BaseException as error:
    result = type(error).__name__
"""


@sandboxed
async def test_a_script_runs_and_calls_the_host() -> None:
    script = """
import json, re, math, asyncio, itertools, collections, datetime
first = task("a")
print("noise")
result = [first.result(), ask("b"), task("c", after=[first]).result()]
"""
    assert await run(script) == ["ok", "ok", "ok"]


@sandboxed
@pytest.mark.parametrize(
    "code",
    [
        "open('/etc/hosts').read()",
        "import os\nos.stat('/etc/hosts')",
        f"open({str(Path(__file__).resolve())!r}).read()",
        f"open({str(Path(__file__).parents[2] / 'pyproject.toml')!r}).read()",
        f"open({str(Path(__file__).parents[2] / '.env')!r}).read()",
        f"import os\nos.listdir({str(Path.home())!r})",
        "import socket\nsocket.create_connection(('127.0.0.1', 9))",
        "import socket\nsocket.socket().connect(('1.1.1.1', 443))",
        "import socket\nsocket.socket().bind(('127.0.0.1', 0))",
        "import socket\nsocket.socket(socket.AF_UNIX).connect('/var/run/mDNSResponder')",
        "import subprocess\nsubprocess.run(['/bin/ls'])",
        "import os\nos.fork()",
        "import os\nos.posix_spawn('/bin/ls', ['ls'], {})",
        "import os, sys\nos.execv('/bin/ls', ['ls'])",
        "open('/tmp/program_wrote_this', 'w')",
        "import os\nos.kill(os.getppid(), 0)",
    ],
    ids=[
        "read-host-file",
        "stat-host-file",
        "read-source",
        "read-project-file",
        "read-env-file",
        "list-home",
        "connect-local",
        "connect-internet",
        "listen",
        "unix-socket",
        "subprocess",
        "fork",
        "spawn",
        "exec",
        "write",
        "signal",
    ],
)
async def test_a_script_cannot_reach_the_host(code: str) -> None:  # FR-31
    result = await run(attempt(code))

    assert result not in ("allowed", "ModuleNotFoundError", "SyntaxError")


@sandboxed
async def test_a_script_cannot_resolve_a_name() -> None:  # FR-31
    # macOS stops the process when the lookup needs a service that the profile denies.
    try:
        result = await run(attempt("import socket\nsocket.getaddrinfo('example.com', 80)"))
    except ProgramFailedError as error:
        result = error.reason

    assert result == "gaierror" or "ended with code" in str(result)


@sandboxed
async def test_a_script_reads_no_environment_and_no_other_process(  # FR-31
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PROGRAM_SECRET", "s3cret")
    # sysctl KERN_PROCARGS2 gives the environment of a process. It needs its own deny rule.
    script = """
import os
class Release:
    release = "27.0.0"
os.uname = lambda: Release  # ctypes asks for it at import
import ctypes
libc = ctypes.CDLL(None, use_errno=True)
mib = (ctypes.c_int * 3)(1, 49, os.getppid())
size = ctypes.c_size_t(1 << 18)
buffer = ctypes.create_string_buffer(size.value)
status = libc.sysctl(mib, 3, buffer, ctypes.byref(size), None, 0)
result = [status, b"PROGRAM_SECRET" in buffer.raw, sorted(os.environ)]
"""
    result = await run(script)

    assert isinstance(result, list)
    status, leaked, environment = result
    assert (status, leaked) == (-1, False)
    assert "PROGRAM_SECRET" not in environment and "HOME" not in environment


@sandboxed
@pytest.mark.parametrize(
    ("script", "reason"),
    [
        ("while True: pass", "ended with code"),
        ("import time\ntime.sleep(60)", "silent"),
        ("result = 'x' * 3_000_000", "too much"),
        ("x = b'x' * (900 * 1024 * 1024)\nimport time\ntime.sleep(20)", "too much memory"),
    ],
    ids=["cpu", "time", "output", "memory"],
)
async def test_a_script_is_bounded(script: str, reason: str) -> None:  # FR-31
    with pytest.raises(ProgramFailedError, match=reason):
        await run(script, silent_seconds=3 if reason == "silent" else 40)


@pytest.mark.parametrize("platform", ["linux", "win32"])
def test_a_platform_without_a_sandbox_has_no_runner(
    platform: str, mocker: MockerFixture
) -> None:  # FR-31
    mocker.patch.object(sys, "platform", platform)

    assert sandbox_runner() is None


@sandboxed
async def test_the_output_of_a_script_is_data() -> None:
    assert json.dumps(await run("result = {'a': [1]}")) == '{"a": [1]}'
