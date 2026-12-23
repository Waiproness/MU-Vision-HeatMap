"""Offline checks for sampling-independent event logic."""
import unittest

from src.deduplicator import Deduplicator
from src.round_tracker import RoundTracker


class PhaseOneTests(unittest.TestCase):
    """Exercise flicker, round transitions and repeated rows."""

    def test_rounds(self) -> None:
        """Ignore isolated jumps and wait for a reset after a win."""
        tracker = RoundTracker()
        self.assertEqual(tracker.update((3, 2), 70), 1)
        self.assertEqual(tracker.update((3, 2), 69), 6)
        self.assertEqual(tracker.update((8, 2), 68), 6)
        self.assertEqual(tracker.update(None, None), 6)
        for seconds in (5, 4):
            self.assertEqual(tracker.update((4, 2), seconds), 6)
        tracker.update((4, 2), 30)
        self.assertEqual(tracker.update((4, 2), 29), 7)

    def test_duplicates(self) -> None:
        """Suppress spelling noise and keep distinct weapons."""
        seen = Deduplicator(6)
        self.assertTrue(seen.accept(0, "Alpha", "Bravo", "Vandal"))
        self.assertFalse(seen.accept(1, "Alph4", "BRAVO", "Vandal"))
        self.assertTrue(seen.accept(2, "Alpha", "Bravo", "Ghost"))
        self.assertTrue(seen.accept(8, "Alpha", "Bravo", "Vandal"))
