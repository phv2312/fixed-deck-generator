"""The process of a program script. It runs inside the sandbox: the server never imports it.

The server sends this source with ``python -c``, so it uses only the standard library. It reads
one JSON line with the script, then talks to the server with one JSON object per line.
"""

import json
import resource
import sys
import threading


class Nowhere:
    """What a script prints is dropped: standard output carries the protocol."""

    def write(self, text: str) -> int:
        return len(text)

    def flush(self) -> None:
        pass


class CallFailed(Exception):
    """A ``task`` or ``ask`` call that gave no answer."""


class Task:
    """A ``task`` call that was started. ``result`` waits for its answer."""

    def __init__(self, host: "Host", number: int) -> None:
        self.number = number
        self._host = host

    def result(self) -> object:
        return self._host.receive(self.number)


class Host:
    """The server, at the other end of standard input and output."""

    def __init__(self) -> None:
        self._input, self._output = sys.stdin, sys.stdout
        self._replies: dict[int, dict] = {}
        self._calls = 0
        self._reading, self._writing = threading.Lock(), threading.Lock()

    def read(self) -> dict:
        line = self._input.readline()
        if not line:
            raise SystemExit(1)  # the server is gone
        return json.loads(line)

    def send(self, message: dict) -> None:
        self._output.write(json.dumps(message) + "\n")
        self._output.flush()

    def call(self, op: str, prompt: str, schema: dict | None, after: list[int]) -> int:
        with self._writing:
            self._calls += 1
            message = {"op": op, "id": self._calls, "prompt": prompt, "schema": schema}
            self.send(message | {"after": after})
            return self._calls

    def receive(self, number: int) -> object:
        with self._reading:
            while number not in self._replies:
                reply = self.read()
                self._replies[reply["id"]] = reply
        reply = self._replies[number]
        if reply.get("error") is not None:
            raise CallFailed(reply["error"])
        return reply.get("value")

    def task(self, prompt: str, schema: dict | None = None, after: tuple = ()) -> Task:
        """Start an agent that can fetch pages. It also gets the results of ``after``."""
        return Task(self, self.call("task", prompt, schema, [t.number for t in after]))

    def ask(self, prompt: str, schema: dict | None = None) -> object:
        """One model call without tools. Return its answer."""
        return self.receive(self.call("ask", prompt, schema, []))


def main() -> None:
    host = Host()
    start = host.read()
    for limit, value in (
        (resource.RLIMIT_CPU, start["cpu_seconds"]),
        (resource.RLIMIT_FSIZE, 0),
        (resource.RLIMIT_NOFILE, start["open_files"]),
    ):
        resource.setrlimit(limit, (value, value))  # a lowered hard limit cannot be raised
    sys.stdin = None
    sys.stdout = sys.stderr = Nowhere()
    names = {"__name__": "program", "args": start["args"], "CallFailed": CallFailed}
    names |= {"task": host.task, "ask": host.ask}
    try:
        exec(compile(start["script"], "program", "exec"), names)
        json.dumps(names.get("result"))  # fail here when the result is not JSON
        host.send({"op": "done", "result": names.get("result")})
    except BaseException as error:
        host.send({"op": "error", "error": f"{type(error).__name__}: {error}"})


if __name__ == "__main__":
    main()
