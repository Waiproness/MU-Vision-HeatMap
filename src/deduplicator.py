"""Sliding last-seen window for killfeed rows."""
from difflib import SequenceMatcher


class Deduplicator:
    """Keep recent normalized names and weapon IDs."""

    def __init__(self, cooldown: float) -> None:
        """Set the expiry in video seconds."""
        self.cooldown = cooldown
        self.recent: dict[tuple[str, str, str | None], float] = {}

    def accept(self, now: float, killer: str, victim: str, weapon: str | None) -> bool:
        """Refresh a visible row even if one name flickers."""
        self.recent = {k: t for k, t in self.recent.items() if now - t < self.cooldown}
        key = (killer.casefold(), victim.casefold(), weapon)
        for old in self.recent:
            if old[2] and weapon and old[2] != weapon:
                continue
            if all(SequenceMatcher(None, a, b).ratio() >= 0.8
                   for a, b in zip(old[:2], key[:2])):
                self.recent[old] = now
                return False
        self.recent[key] = now
        return True
