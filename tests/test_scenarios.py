#!/usr/bin/env python3
"""Deterministic scenario tests: rigged shoes for BJ, insurance, split, double."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ["DATA_DIR"] = tempfile.mkdtemp()
os.environ["LNBITS_MOCK"] = "1"
os.environ["BLOCK_TIP_HEIGHT"] = "980429"
os.environ["BLOCK_TIP_HASH"] = "00000000000000000002aabbccddeeff00112233445566778899aabbccddeeff"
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
    # rigged shoe = already-finalized shoe (entropy window closed)
    server.SHOE.finalized = True
    server.SHOE.full_deck = list(server.SHOE.cards)
    server.SHOE.deck_commitment = server.deck_commitment_for(
        server.SHOE.full_deck, server.SHOE.server_seed)
    server.GAME["pending_round"] = None
    server.GAME.update(phase="betting", dealer=[], seats=[], active_seat=0,
                       message="")
    server.GAME["stats"] = {"hands": 0, "wins": 0, "losses": 0, "pushes": 0, "blackjacks": 0}
    with server.db() as c:
        c.execute("DELETE FROM rail_bets")
        c.commit()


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
        self.assertEqual(pp([card("8"), card("8", "\u2665", True)]), ("mixed pair", (6, 1)))
        self.assertEqual(pp([card("8", "\u2665", True), card("8", "\u2666", True)]),
                         ("coloured pair", (12, 1)))
        self.assertEqual(pp([card("8"), card("9")]), (None, 0))
        t = server.twentyone_plus_three
        self.assertEqual(t([card("5"), card("6"), card("7")]), ("straight flush", (40, 1)))
        self.assertEqual(t([card("Q"), card("K", "\u2665", True), card("A")]), ("straight", (10, 1)))
        self.assertEqual(t([card("2"), card("5"), card("9")]), ("flush", (5, 1)))
        self.assertEqual(t([card("8"), card("8"), card("8")]), ("suited trips", (100, 1)))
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


class V5RailScenarios(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Isolate from other suites that restore server.DATA_DIR to a
        # shared/real directory: rail bettors must start at the fresh
        # 21,000 play-sats balance or escrow can fail spuriously.
        server.DATA_DIR = Path(tempfile.mkdtemp())
        server.init_db()

    def balance(self, player):
        with server.db() as c:
            return server.balances(c, player)["play"]

    def test_rail_win_payout_1_9x_and_lose_pick_loses(self):
        seat_p, rail_win, rail_lose = "a1" * 32, "b1" * 32, "c1" * 32
        rig(["10", "8", "9", "7"])  # seat 19, dealer 15 -> draws 2 -> 17
        bw, bl = self.balance(rail_win), self.balance(rail_lose)
        with server.db() as c:
            server.take_seat(c, 100, "play", seat_p)
            server.place_rail_bet(c, 0, "win", 1000, "play", rail_win)
            server.place_rail_bet(c, 0, "lose", 1000, "play", rail_lose)
            row = c.execute("SELECT play_balance FROM players WHERE pubkey=?", (rail_win,)).fetchone()
            self.assertEqual(row[0], bw - 1000)  # escrowed
            server.deal(c, player=seat_p)
            server.action(c, "stand", seat_p)
            c.commit()
            rows = {r["bettor"]: dict(r) for r in
                    c.execute("SELECT * FROM rail_bets")}
        self.assertEqual(server.GAME["phase"], "done")
        self.assertEqual(rows[rail_win]["status"], "won")
        self.assertEqual(rows[rail_win]["payout"], 1900)
        self.assertEqual(rows[rail_lose]["status"], "lost")
        self.assertEqual(self.balance(rail_win), bw + 900)
        self.assertEqual(self.balance(rail_lose), bl - 1000)
        with server.db() as c:
            reasons = [r[0] for r in c.execute(
                "SELECT reason FROM ledger WHERE player=? ORDER BY id DESC LIMIT 2",
                (rail_win,))]
        self.assertEqual(reasons, ["rail bet payout", "rail bet escrow"])

    def test_rail_lose_pick_pays_and_push_refunds(self):
        seat_p, rail = "a2" * 32, "b2" * 32
        rig(["10", "10", "8", "9"])  # seat 18, dealer 19: seat loses
        before = self.balance(rail)
        with server.db() as c:
            server.take_seat(c, 100, "play", seat_p)
            server.place_rail_bet(c, 0, "lose", 101, "play", rail)
            server.deal(c, player=seat_p)
            server.action(c, "stand", seat_p)
            c.commit()
        self.assertEqual(self.balance(rail), before - 101 + 191)  # floor(101*1.9)
        # push: seat 18 vs dealer 18 refunds win and lose picks
        rail2, rail3 = "c2" * 32, "d2" * 32
        rig(["10", "10", "8", "8"])
        b2, b3 = self.balance(rail2), self.balance(rail3)
        with server.db() as c:
            server.take_seat(c, 100, "play", seat_p)
            server.place_rail_bet(c, 0, "win", 500, "play", rail2)
            server.place_rail_bet(c, 0, "lose", 500, "play", rail3)
            server.deal(c, player=seat_p)
            server.action(c, "stand", seat_p)
            c.commit()
            statuses = [r[0] for r in c.execute(
                "SELECT status FROM rail_bets ORDER BY id")]
        self.assertEqual(statuses, ["refunded", "refunded"])
        self.assertEqual(self.balance(rail2), b2)
        self.assertEqual(self.balance(rail3), b3)

    def test_rail_blackjack_9x(self):
        seat_p, rail, rail_win = "a3" * 32, "b3" * 32, "c3" * 32
        rig(["A", "9", "K", "7"])  # seat blackjack
        before, bw = self.balance(rail), self.balance(rail_win)
        with server.db() as c:
            server.take_seat(c, 100, "play", seat_p)
            server.place_rail_bet(c, 0, "blackjack", 100, "play", rail)
            server.place_rail_bet(c, 0, "win", 100, "play", rail_win)
            server.deal(c, player=seat_p)
            c.commit()
        self.assertEqual(server.GAME["phase"], "done")
        self.assertEqual(self.balance(rail), before - 100 + 900)
        self.assertEqual(self.balance(rail_win), bw - 100 + 190)

    def test_rail_bust_3_5x_and_surrender_is_not_bust(self):
        seat_p, rail = "a4" * 32, "b4" * 32
        rig(["10", "9", "6", "7", "K"])  # seat 16 hits K and busts
        before = self.balance(rail)
        with server.db() as c:
            server.take_seat(c, 100, "play", seat_p)
            server.place_rail_bet(c, 0, "bust", 101, "play", rail)
            server.deal(c, player=seat_p)
            server.action(c, "hit", seat_p)
            c.commit()
        self.assertEqual(self.balance(rail), before - 101 + 353)  # floor(101*3.5)
        # surrender: main net negative (lose pick wins), but not a bust
        rail_bust, rail_lose = "c4" * 32, "d4" * 32
        rig(["10", "9", "6", "7"])
        bb, bl = self.balance(rail_bust), self.balance(rail_lose)
        with server.db() as c:
            server.take_seat(c, 100, "play", seat_p)
            server.place_rail_bet(c, 0, "bust", 100, "play", rail_bust)
            server.place_rail_bet(c, 0, "lose", 100, "play", rail_lose)
            server.deal(c, player=seat_p)
            server.action(c, "surrender", seat_p)
            c.commit()
        self.assertEqual(self.balance(rail_bust), bb - 100)
        self.assertEqual(self.balance(rail_lose), bl - 100 + 190)

    def test_rail_side_bets_excluded_from_outcome(self):
        # Seat loses main game but perfect pair pays: seat net positive,
        # main_net negative, so win pick loses and lose pick wins.
        seat_p, rail_win, rail_lose = "a5" * 32, "b5" * 32, "c5" * 32
        rig([card("8"), card("8", "\u2665", True), card("8"),
             card("10", "\u2663")])
        bw, bl = self.balance(rail_win), self.balance(rail_lose)
        with server.db() as c:
            server.take_seat(c, 100, "play", seat_p, side_pairs=100)
            server.place_rail_bet(c, 0, "win", 100, "play", rail_win)
            server.place_rail_bet(c, 0, "lose", 100, "play", rail_lose)
            server.deal(c, player=seat_p)
            server.action(c, "stand", seat_p)
            c.commit()
        self.assertGreater(server.GAME["seats"][0]["net"], 0)
        self.assertLess(server.GAME["seats"][0]["main_net"], 0)
        self.assertEqual(self.balance(rail_win), bw - 100)
        self.assertEqual(self.balance(rail_lose), bl - 100 + 190)

    def test_rail_rejections_and_exposure_cap(self):
        seat_p, other = "a6" * 32, "b6" * 32
        rig(["10", "8", "9", "7"])
        with server.db() as c:
            with self.assertRaises(ValueError):  # no seats reserved yet
                server.place_rail_bet(c, 0, "win", 100, "play", other)
            server.take_seat(c, 100, "play", seat_p)
            with self.assertRaises(ValueError):  # own seat
                server.place_rail_bet(c, 0, "win", 100, "play", seat_p)
            with self.assertRaises(ValueError):  # bad pick
                server.place_rail_bet(c, 0, "push", 100, "play", other)
            with self.assertRaises(ValueError):  # amount too small / too big
                server.place_rail_bet(c, 0, "win", 20, "play", other)
            with self.assertRaises(ValueError):
                server.place_rail_bet(c, 0, "win", 2101, "play", other)
            with self.assertRaises(ValueError):  # no such seat
                server.place_rail_bet(c, 3, "win", 100, "play", other)
            server.place_rail_bet(c, 0, "win", 100, "play", other)
            with self.assertRaises(ValueError):  # duplicate per seat
                server.place_rail_bet(c, 0, "lose", 100, "play", other)
            # exposure cap: 100 already on, add 10 x 2100 would exceed 21000
            for i in range(9):
                server.place_rail_bet(c, 0, "win", 2100, "play",
                                      f"{0xe0 + i:02x}" * 32)
            with self.assertRaises(ValueError):  # 100 + 9*2100 + 2100 > cap
                server.place_rail_bet(c, 0, "win", 2100, "play", "f6" * 32)
            server.deal(c, player=seat_p)
            with self.assertRaises(ValueError):  # after the deal
                server.place_rail_bet(c, 0, "win", 100, "play", "f7" * 32)
            server.action(c, "stand", seat_p)
            c.commit()

    def test_rail_refunded_on_load_if_round_never_deals(self):
        seat_p, rail = "a7" * 32, "b7" * 32
        rig(["10", "8", "9", "7"])
        before = self.balance(rail)
        with server.db() as c:
            server.take_seat(c, 100, "play", seat_p)
            server.place_rail_bet(c, 0, "win", 500, "play", rail)
            # simulate seats reset / restart with no seats to deal
            server.GAME.update(phase="betting", seats=[], dealer=[])
            server.save_game(c)
            c.commit()
        self.assertEqual(self.balance(rail), before - 500)
        server.load_game()
        self.assertEqual(self.balance(rail), before)
        with server.db() as c:
            row = c.execute("SELECT status, payout FROM rail_bets").fetchone()
        self.assertEqual((row["status"], row["payout"]), ("refunded", 500))

    def test_rail_standings_fields(self):
        seat_p, rail = "a8" * 32, "b8" * 32
        rig(["A", "9", "K", "7"])
        with server.db() as c:
            server.take_seat(c, 100, "play", seat_p)
            server.place_rail_bet(c, 0, "blackjack", 100, "play", rail)
            server.deal(c, player=seat_p)
            st = server.standings(c, "all", "play", rail)
            c.commit()
        mine = [r for r in st["standings"] if r["you"]]
        self.assertEqual(len(mine), 1)
        self.assertEqual(mine[0]["rail_net"], 800)
        self.assertEqual(mine[0]["rail_wins"], 1)
        self.assertEqual(mine[0]["rail_bets"], 1)
        self.assertEqual(mine[0]["hands"], 0)  # rail-only player still ranked


if __name__ == "__main__":
    unittest.main(verbosity=2)
