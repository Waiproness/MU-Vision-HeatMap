"""Debounce scores and delay transitions during the round-end countdown."""
import re
from enum import Enum, auto


class State(Enum):
    """Stages of scoreboard tracking."""

    SYNCING = auto()
    ACTIVE = auto()
    ROUND_END = auto()


def parse_timer(text: str) -> int | None:
    """Parse m:ss or seconds and ignore unreadable timers."""
    text = text.strip()
    if ":" in text and len(text) != 4:
        return None
    match = re.fullmatch(r"(?:(\d):)?([0-5]?\d)", text)
    if not match:
        return None
    seconds = int(match[1] or 0) * 60 + int(match[2])
    return seconds if seconds <= 120 else None


class RoundTracker:
    """Track one match using completed rounds and timer resets."""

    def __init__(self) -> None:
        """Default to round one until two readings agree."""
        self.state = State.SYNCING
        self.round_number = 1
        self.candidate: tuple[int, int] | None = None
        self.count = 0
        self.ready = 0

    def update(self, score: tuple[int, int] | None, timer: int | None) -> int:
        """Confirm stable scores, allowing a longer fallback without a timer."""
        if score is None or min(score) < 0 or max(score) > 99:
            self.count = self.ready = 0
            return self.round_number
        if score != self.candidate:
            self.candidate = score
            self.count = self.ready = 0
        self.count += 1
        self.ready = self.ready + 1 if timer is not None and timer > 7 else 0
        target = sum(score) + 1
        if self.count < 2:
            return self.round_number
        if self.state == State.SYNCING:
            self.round_number = target
            self.state = State.ACTIVE
        elif target == self.round_number:
            self.state = State.ACTIVE
        elif target == self.round_number + 1:
            self.state = State.ROUND_END
            if self.ready >= 2 or (timer is None and self.count >= 6):
                self.round_number = target
                self.state = State.ACTIVE
        return self.round_number
