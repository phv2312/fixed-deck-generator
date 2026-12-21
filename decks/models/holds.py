"""Every reason that stops a slide or a publish, and what the user can do about it."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Literal


class HoldCode(StrEnum):
    # A task of a run is held. A retry of the run writes the held slides again.
    PROVIDER = "provider"
    BUDGET = "budget"
    CRASHED = "crashed"
    ERROR = "error"
    REPORT = "report"
    QUESTION = "question"
    STALLED = "stalled"
    # The deck cannot be published.
    PLACEHOLDER = "placeholder"
    LAYOUT = "layout"
    UNCHECKED = "unchecked"
    NO_VERDICT = "no_verdict"
    FINDINGS = "findings"
    WRITING = "writing"


@dataclass(frozen=True)
class HoldRule:
    kind: Literal["soft", "fixed"]  # the user can pass a soft hold, never a fixed one
    reason: str
    way_forward: str


HOLD_RULES: dict[HoldCode, HoldRule] = {
    HoldCode.PROVIDER: HoldRule("fixed", "the model service failed", "retry the run"),
    HoldCode.BUDGET: HoldRule("fixed", "the token budget is used up", "raise it, then retry"),
    HoldCode.CRASHED: HoldRule(
        "fixed", "the process stopped while it wrote the slide", "change the slide, then retry"
    ),
    HoldCode.ERROR: HoldRule("fixed", "writing the slide failed", "retry the run"),
    HoldCode.REPORT: HoldRule(
        "fixed", "the writer cannot write the slide", "change the plan, or close the task"
    ),
    HoldCode.QUESTION: HoldRule("fixed", "only the user can decide", "answer the question"),
    HoldCode.STALLED: HoldRule("fixed", "the writer went silent", "retry the run"),
    HoldCode.PLACEHOLDER: HoldRule(
        "soft", "the slide is a plain stand-in", "write it, edit it or override"
    ),
    HoldCode.LAYOUT: HoldRule("soft", "the slide has layout errors", "fix it or override"),
    HoldCode.UNCHECKED: HoldRule(
        "soft", "Chrome could not check the slide", "try again or override"
    ),
    HoldCode.NO_VERDICT: HoldRule(
        "soft", "the reviewer has no verdict for this version", "review it or override"
    ),
    HoldCode.FINDINGS: HoldRule(
        "soft", "the reviewer found blocking problems", "fix them or override"
    ),
    HoldCode.WRITING: HoldRule("fixed", "writers work on the deck", "wait for them, or cancel"),
}
