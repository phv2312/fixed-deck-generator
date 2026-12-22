"""List the caps and the holds.

uv run python -m decks.audit
"""

from decks import limits
from decks.jobs.models import HoldCode

HOLDS = {
    HoldCode.PROVIDER: "the model service failed; retry the run",
    HoldCode.BUDGET: "the token budget is used up; raise it, then retry",
    HoldCode.CRASHED: "the process stopped while it wrote the slide; change the slide, then retry",
    HoldCode.ERROR: "writing the slide failed; retry the run",
    HoldCode.REPORT: "the writer cannot write the slide; change the plan, or close the task",
    HoldCode.QUESTION: "only the user can decide; answer the question",
    HoldCode.STALLED: "the writer went silent; retry the run",
}


def report() -> str:
    caps = {n: v for n, v in vars(limits).items() if isinstance(v, limits.Cap)}
    return "\n".join(
        [
            "Caps (the defaults; some DECKS_* settings change them)",
            *[f"{name} = {cap.value}: {cap.reason}" for name, cap in caps.items()],
            "",
            "Holds",
            *[f"{code.value}: {text}" for code, text in HOLDS.items()],
        ]
    )


if __name__ == "__main__":
    print(report())
