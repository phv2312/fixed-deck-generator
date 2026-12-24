from dataclasses import dataclass


@dataclass(frozen=True)
class SlideProgress:
    slide_id: str
    html: str | None  # None: not written yet


@dataclass(frozen=True)
class RunSnapshot:
    running: int  # writers that run or wait for their turn
    slides: list[SlideProgress]
