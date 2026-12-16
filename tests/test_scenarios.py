#!/usr/bin/env python3
"""Deterministic scenario tests: rigged shoes for BJ, insurance, split, double."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ["DATA_DIR"] = tempfile.mkdtemp()
os.environ["LNBITS_MOCK"] = "1"
_HERE = Path(__file__).parent
sys.path.insert(0, str(_HERE if (_HERE / "server.py").exists() else _HERE.parent))
import server  # noqa: E402

SUIT = ("\u2660", False)


def card(rank, suit="\u2660", red=False):
    return {"rank": rank, "suit": suit, "red": red}


def rig(cards_in_draw_order):
    """Shoe pops from the end, so reverse the desired draw order."""
    server.SHOE.cards = [card("2")] * 100 + [
        r if isinstance(r, dict) else card(r) for r in reversed(cards_in_draw_order)]
    server.GAME.update(phase="betting", dealer=[], seats=[], active_seat=0,
                       message="")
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




class V3Scenarios(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        server.init_db()

    def balance(self, player="guest"):
        with server.db() as c:
            return server.balances(c, player)["play"]

    def test_perfect_pairs_and_21plus3_payouts(self):
        # Seat: 8s,8s perfect pair (25:1); dealer up 8h -> 21+3 three of a
        # kind (30:1). Player 16 stands, dealer 8+10=18 wins main bet.
        rig([card("8"), card("8", "\u2665", True), card("8"),
             card("10", "\u2663")])
        before = self.balance()
        with server.db() as c:
            server.deal(c, 100, "play", side_pairs=100, side_21_3=100)
            seat = server.GAME["seats"][0]
            self.assertEqual(seat["side_results"]["pairs"]["result"], "perfect pair")
            self.assertEqual(seat["side_results"]["pairs"]["payout"], 2600)
            self.assertEqual(seat["side_results"]["twentyone3"]["result"],
                             "three of a kind")
            self.assertEqual(seat["side_results"]["twentyone3"]["payout"], 3100)
            server.action(c, "stand")
            c.commit()
        # -300 escrow +2600 +3100 side payouts, main bet lost
        self.assertEqual(self.balance(), before + 5400)
        self.assertEqual(server.GAME["seats"][0]["net"], 5400)

    def test_side_bet_evaluators(self):
        pp = server.perfect_pairs
        self.assertEqual(pp([card("8"), card("8", "\u2665", True)]), ("mixed pair", 6))
        self.assertEqual(pp([card("8", "\u2665", True), card("8", "\u2666", True)]),
                         ("coloured pair", 12))
        self.assertEqual(pp([card("8"), card("9")]), (None, 0))
        t = server.twentyone_plus_three
        self.assertEqual(t([card("5"), card("6"), card("7")]), ("straight flush", 40))
        self.assertEqual(t([card("Q"), card("K", "\u2665", True), card("A")]), ("straight", 10))
        self.assertEqual(t([card("2"), card("5"), card("9")]), ("flush", 5))
        self.assertEqual(t([card("8"), card("8"), card("8")]), ("suited trips", 100))
        self.assertEqual(t([card("2"), card("5", "\u2665", True), card("9")]), (None, 0))

    def test_surrender_refunds_half(self):
        rig(["10", "9", "6", "7"])  # player 16 vs dealer 9
        before = self.balance()
        with server.db() as c:
            server.deal(c, 101, "play")
            server.action(c, "surrender")
            c.commit()
        self.assertEqual(server.GAME["phase"], "done")
        self.assertEqual(server.GAME["seats"][0]["hands"][0]["result"], "surrender")
        self.assertEqual(self.balance(), before - 101 + 50)  # half rounded down
        self.assertEqual(len(server.GAME["dealer"]), 2)  # dealer does not draw

    def test_surrender_rejected_after_hit_and_split(self):
        rig(["8", "6", "8", "10", "3", "10", "2"])
        with server.db() as c:
            server.deal(c, 100, "play")
            server.action(c, "split")
            with self.assertRaises(ValueError):
                server.action(c, "surrender")
            server.action(c, "stand")
            server.action(c, "stand")
            c.commit()
        self.assertEqual(server.GAME["phase"], "done")

    def test_two_seats_one_dealer_hand(self):
        # guest 19, other player 18, dealer 17 stands: both win.
        # draw order: seat1, seat2, dealer up, seat1, seat2, dealer hole
        rig(["10", "10", "9", "9", "8", "8"])
        other = "ab" * 32
        g_before, o_before = self.balance(), self.balance(other)
        with server.db() as c:
            server.take_seat(c, 100, "play", "guest")
            server.take_seat(c, 200, "play", other)
            with self.assertRaises(ValueError):  # spectator cannot deal
                server.deal(c, 100, "play", "cd" * 32)
            server.deal(c, player=other)  # any seated player deals
            self.assertEqual(server.GAME["phase"], "player")
            with self.assertRaises(ValueError):  # not other's turn yet
                server.action(c, "stand", other)
            with self.assertRaises(ValueError):  # spectator cannot act
                server.action(c, "hit", "cd" * 32)
            server.action(c, "stand", "guest")
            server.action(c, "stand", other)
            c.commit()
        self.assertEqual(server.GAME["phase"], "done")
        self.assertEqual(self.balance(), g_before + 100)
        self.assertEqual(self.balance(other), o_before + 200)
        with server.db() as c:
            rows = c.execute("SELECT COUNT(*) FROM hands WHERE player IN ('guest', ?)",
                             (other,)).fetchone()[0]
        self.assertGreaterEqual(rows, 2)

    def test_v2_midhand_save_refunded_on_load(self):
        import json as _json
        player = "ef" * 32
        before = self.balance(player)
        v2_game = {
            "phase": "player", "currency": "play", "dealer": [card("9"), card("7")],
            "hands": [{"cards": [card("10"), card("6")], "bet": 500,
                       "done": False, "doubled": False, "split_aces": False,
                       "result": ""}],
            "active": 0, "insurance_bet": 250, "insurance_taken": True,
            "message": "", "player": player,
            "stats": {"hands": 1, "wins": 0, "losses": 0, "pushes": 0,
                      "blackjacks": 0},
        }
        with server.db() as c:
            server.kv_set(c, "game", _json.dumps(v2_game))
            c.commit()
        server.load_game()
        self.assertEqual(server.GAME["phase"], "betting")
        self.assertEqual(server.GAME["seats"], [])
        self.assertEqual(self.balance(player), before + 750)


if __name__ == "__main__":
    unittest.main(verbosity=2)
