"""A program: a script that an agent wrote, and what its calls answered."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from decks import limits

type ProgramStatus = Literal["writing", "running", "waiting", "done", "failed", "cancelled"]
type CallKind = Literal["task", "ask"]
type Schema = dict[str, JsonValue]


class CallResult(BaseModel):
    """What one call answered, kept so that a restart does not make the call again."""

    value: JsonValue = None
    error: str | None = None


class ChildMessage(BaseModel):
    """One line that the process of a script sends. It is not trusted."""

    model_config = ConfigDict(extra="forbid")

    op: str
    id: int = 0
    prompt: str = Field(default="", max_length=limits.PROGRAM_PROMPT_CHARS.value)
    reply_schema: Schema | None = Field(default=None, alias="schema")
    after: list[int] = Field(default_factory=list)
    result: JsonValue = None
    error: str = ""


class Program(BaseModel):
    """One program of a project, from the goal of the user to its result."""

    id: str
    project_id: str
    goal: str
    status: ProgramStatus = "writing"
    args: dict[str, JsonValue] = Field(default_factory=dict)  # what the script knows of the deck
    script: str = ""
    journal: dict[str, CallResult] = Field(default_factory=dict)  # by the hash of the call
    bound: int = limits.PROGRAM_CALLS.value  # calls before the user is asked
    token_bound: int  # tokens before the user is asked
    tokens: int = 0
    question_id: str | None = None  # the question that a waiting program asked
    result: JsonValue = None
    error: str = ""

    @property
    def active(self) -> bool:
        return self.status in ("writing", "running", "waiting")

    def go_on(self) -> None:
        """The user let a waiting program go on: give it the same calls and tokens again."""
        if len(self.journal) >= self.bound:
            self.bound += limits.PROGRAM_CALLS.value
        if self.tokens >= self.token_bound:
            self.token_bound += self.token_bound
        self.status = "running" if self.script else "writing"
        self.question_id = None
