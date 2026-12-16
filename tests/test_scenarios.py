#!/usr/bin/env python3
"""Deterministic scenario tests: rigged shoes for BJ, insurance, split, double."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ["DATA_DIR"] = tempfile.mkdtemp()
os.environ["LNBITS_MOCK"] = "1"
sys.path.insert(0, str(Path(__file__).parent.parent))
import server  # noqa: E402

SUIT = ("\u2660", False)


def card(rank):
    return {"rank": rank, "suit": SUIT[0], "red": False}


def rig(cards_in_draw_order):
    """Shoe pops from the end, so reverse the desired draw order."""
    server.SHOE.cards = [card("2")] * 100 + [card(r) for r in reversed(cards_in_draw_order)]
    server.GAME.update(phase="betting", dealer=[], hands=[], active=0,
                       insurance_taken=False, message="")
    server.GAME["stats"] = {"hands": 0, "wins": 0, "losses": 0, "pushes": 0, "blackjacks": 0}


class Scenarios(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        server.init_db()

    def balance(self):
        with server.db() as c:
            return server.balances(c)["play"]

    def test_player_blackjack_pays_3_to_2(self):
        rig(["A", "9", "K", "7"])  # player A,K ; dealer 9,7
        before = self.balance()
        with server.db() as c:
            server.deal(c, 1000, "play")
            c.commit()
        self.assertEqual(server.GAME["phase"], "done")
        self.assertEqual(self.balance(), before + 1500)

    def test_insurance_pays_when_dealer_has_blackjack(self):
        rig(["10", "A", "8", "K"])  # player 18 ; dealer A,K blackjack
        before = self.balance()
        with server.db() as c:
            server.deal(c, 1000, "play")
            self.assertEqual(server.GAME["phase"], "insurance")
            server.action(c, "insurance")  # 500 insurance, pays 2:1 = +1000 profit
            c.commit()
        # lose 1000 bet, insurance: -500 escrow +1500 back = net 0
        self.assertEqual(self.balance(), before)

    def test_split_eights_both_win(self):
        # player 8,8 ; dealer 6,10 ; split draws 3 and 10 -> 11 and 18;
        # double first hand draws 10 -> 21; stand second; dealer hits 16 -> K bust
        rig(["8", "6", "8", "10", "3", "10", "10", "K"])
        before = self.balance()
        with server.db() as c:
            server.deal(c, 1000, "play")
            server.action(c, "split")
            server.action(c, "double")   # hand 1: 11 -> 21, bet 2000
            server.action(c, "stand")    # hand 2: 18
            c.commit()
        self.assertEqual(server.GAME["phase"], "done")
        # escrowed 1000+1000 split+1000 double; payouts 4000 + 2000
        self.assertEqual(self.balance(), before + 3000)

    def test_dealer_stands_soft_17(self):
        rig(["10", "A", "9", "6", "5"])  # player 19; dealer A,6 = soft 17 stands
        before = self.balance()
        with server.db() as c:
            server.deal(c, 1000, "play")
            server.action(c, "no_insurance")
            server.action(c, "stand")
            c.commit()
        self.assertEqual(len(server.GAME["dealer"]), 2)
        self.assertEqual(self.balance(), before + 1000)

    def test_bust_loses_and_hole_hidden(self):
        rig(["10", "9", "6", "7", "K"])  # player 16 hits K bust
        before = self.balance()
        with server.db() as c:
            server.deal(c, 1000, "play")
            state = server.public_state(c)
            self.assertTrue(state["dealer"][1].get("face_down"))
            server.action(c, "hit")
            c.commit()
        self.assertEqual(self.balance(), before - 1000)


if __name__ == "__main__":
    unittest.main(verbosity=2)
