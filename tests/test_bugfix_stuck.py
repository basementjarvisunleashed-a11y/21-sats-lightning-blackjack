#!/usr/bin/env python3
"""Regression: idle multiplayer seat must not freeze the round, and
state stats must be the caller's own record (solo + multiplayer)."""
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

os.environ.setdefault("BLOCK_TIP_HEIGHT", "980429")
os.environ.setdefault(
    "BLOCK_TIP_HASH",
    "00000000000000000002aabbccddeeff00112233445566778899aabbccddeeff")
sys.path.insert(0, str(Path(__file__).parent.parent))
import server as sv  # noqa: E402


class StuckRoundTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.saved = sv.DATA_DIR
        sv.DATA_DIR = Path(self.tmp.name)
        sv.init_db()
        sv._fresh_game("test")

    def tearDown(self):
        sv.DATA_DIR = self.saved
        self.tmp.cleanup()

    def rig(self, ranks):
        cards = [{"rank": r, "suit": "♠", "red": False} for r in ranks]
        cards += [{"rank": "2", "suit": "♣", "red": False}] * 200
        sv.SHOE.cards = list(reversed(cards))
        sv.SHOE.cut = 0
        sv.SHOE.finalized = True  # rigged shoe: deal() must not reshuffle it away (flaky insurance phase)

    def test_idle_seat_auto_advances_on_state_poll(self):
        with sv.db() as c:
            self.rig(["10", "9", "6", "7", "K"])  # 16 vs dealer 16
            sv.deal(c, 100, "play", player="idle1")
            self.assertEqual(sv.GAME["phase"], "player")
            sv.GAME["turn_deadline_ts"] = int(time.time()) - 1
            state = sv.public_state(c, "idle1")
            self.assertEqual(state["phase"], "done")
            c.commit()

    def test_stats_are_per_player_and_count_solo(self):
        with sv.db() as c:
            self.rig(["10", "9", "10", "7"])  # solo 20 vs 16... dealer draws
            sv.solo_deal(c, 100, "play", player="stat1")
            sv.solo_action(c, "stand", player="stat1")
            mine = sv.public_state(c, "stat1")["stats"]
            other = sv.public_state(c, "stat2")["stats"]
            self.assertEqual(mine["hands"], 1)
            self.assertEqual(mine["wins"] + mine["losses"] + mine["pushes"], 1)
            self.assertEqual(other["hands"], 0)
            c.commit()


if __name__ == "__main__":
    unittest.main()
