import os
import sys
import unittest

# Runnable from anywhere: python3 tests/test_rail16.py,
# python3 -m unittest tests.test_rail16, or pytest tests/test_rail16.py
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import rail16


class Features(unittest.TestCase):
    def test_counts_honest_and_computed(self):
        d = rail16.features()
        self.assertEqual(d["total"], 100)
        self.assertEqual(d["live"] + d["roadmap"], 100)
        self.assertEqual(d["live"],
                         sum(1 for f in d["features"] if f["status"] == "live"))
        # Audited against server.py wiring 2026-12-17: 35 live, not 90.
        self.assertEqual((d["live"], d["roadmap"]), (35, 65))
        self.assertEqual(len({f["id"] for f in d["features"]}), 100)

    def test_no_push_pick_anywhere(self):
        self.assertNotIn("push", rail16.RAIL_PICKS)
        names = " ".join(f["name"].lower() for f in rail16.features()["features"])
        self.assertNotIn("push round", names)
        self.assertNotIn("dealer busts", names)  # bust = seat busts
        self.assertNotIn("dealer wins", names)   # lose = seat net < 0

    def test_notifications_roadmap_except_generic_push(self):
        rows = rail16.features(cat="notifications")["features"]
        live = [f["id"] for f in rows if f["status"] == "live"]
        self.assertEqual(live, ["rail16_069"])  # generic /api/push/subscribe
        self.assertFalse(rail16.notifications()["supported"])


class OddsMatchServer(unittest.TestCase):
    def test_rail_picks_match_server_rail_odds(self):
        self.assertEqual(rail16.RAIL_PICKS,
                         {"win": 1.9, "lose": 1.9,
                          "blackjack": 9.0, "bust": 3.5})
        o = rail16.odds(100)
        self.assertEqual(o["rail_picks"]["blackjack"]["payout"], 900)
        self.assertEqual(o["rail_picks"]["win"]["payout"], 190)
        self.assertEqual(o["rail_picks"]["bust"]["payout"], 350)
        # Floored total return, as server _settle_rail_bets.
        self.assertEqual(rail16.rail_payout("win", 21), 39)

    def test_side_bet_keys_and_rtp_match_server_side_bet_odds(self):
        self.assertEqual(list(rail16.SIDE_BETS),
                         ["pairs", "twentyone3", "any_pair",
                          "hot_3", "bust_it", "dealer_pair"])
        rtp = {k: v["rtp"] for k, v in rail16.SIDE_BETS.items()}
        self.assertEqual(rtp, {"pairs": 0.9389, "twentyone3": 0.9538,
                               "any_pair": 0.9259, "hot_3": 0.9323,
                               "bust_it": 0.9487, "dealer_pair": 0.9244})
        for v in rail16.SIDE_BETS.values():
            self.assertAlmostEqual(v["rtp"] + v["house_edge"], 1.0, places=4)

    def test_side_payouts_are_profit_odds_total_return(self):
        sb = rail16.odds(100)["side_bets"]
        self.assertEqual(sb["pairs"]["example_payouts"]["perfect"], 2600)
        self.assertEqual(sb["pairs"]["example_payouts"]["mixed"], 700)
        self.assertEqual(sb["twentyone3"]["example_payouts"]["flush"], 600)
        self.assertEqual(sb["any_pair"]["example_payouts"]["pair"], 650)   # 11:2
        self.assertEqual(sb["dealer_pair"]["example_payouts"]["pair"], 1250)  # 23:2
        self.assertEqual(sb["hot_3"]["example_payouts"]["three_7s"], 10100)
        self.assertEqual(sb["hot_3"]["example_payouts"]["19"], 200)
        self.assertEqual(sb["bust_it"]["example_payouts"]["bust_3"], 250)  # 3:2
        self.assertEqual(sb["bust_it"]["example_payouts"]["bust_8_plus"], 4100)
        self.assertEqual(sb["pairs"]["expected_return"], 93.9)


class Leaderboard(unittest.TestCase):
    ROWS = [
        {"bettor": "a", "status": "won", "amount": 100, "payout": 190, "pick": "win"},
        {"bettor": "a", "status": "pending", "amount": 500, "payout": 0, "pick": "win"},
        {"bettor": "a", "status": "refunded", "amount": 100, "payout": 100, "pick": "lose"},
        {"bettor": "b", "status": "lost", "amount": 100, "payout": 999, "pick": "win"},
        {"bettor": "b", "status": "won", "amount": 100, "payout": 0, "pick": "blackjack"},
    ]

    def test_pending_and_refunded_excluded_from_net_and_win_rate(self):
        lb = {r["bettor"]: r for r in rail16.leaderboard(self.ROWS)["leaderboard"]}
        self.assertEqual(lb["a"]["net"], 90)          # pending 500 not a loss
        self.assertEqual(lb["a"]["bets"], 1)
        self.assertEqual(lb["a"]["win_rate"], 1.0)    # refund not in denominator
        self.assertEqual((lb["a"]["pending"], lb["a"]["refunded"]), (1, 1))
        self.assertEqual(lb["a"]["pending_staked"], 500)

    def test_payout_logic_lost_ignored_won_derived_from_pick(self):
        lb = {r["bettor"]: r for r in rail16.leaderboard(self.ROWS)["leaderboard"]}
        # b: lost returns 0 despite stray payout; won with no stored
        # payout derives 9.0x blackjack = 900. Net = 900 - 200.
        self.assertEqual(lb["b"]["returned"], 900)
        self.assertEqual(lb["b"]["net"], 700)
        self.assertEqual(lb["b"]["biggest_hit"], 800)

    def test_kinds(self):
        self.assertEqual(
            rail16.leaderboard(self.ROWS, "win_rate")["leaderboard"][0]["bettor"], "a")
        self.assertEqual(
            rail16.leaderboard(self.ROWS, "biggest_hit")["leaderboard"][0]["bettor"], "b")
        side = rail16.leaderboard(self.ROWS, "side")
        self.assertFalse(side["supported"])
        self.assertEqual(side["leaderboard"], [])  # never rail data relabelled
        self.assertFalse(rail16.leaderboard(self.ROWS, "weekly")["supported"])

    def test_own_rank_only_with_identity(self):
        d = rail16.leaderboard(self.ROWS, bettor="a")
        self.assertEqual(d["you"]["bettor"], "a")
        self.assertTrue(d["you"]["you"])
        self.assertIsNone(rail16.leaderboard(self.ROWS)["you"])


class WatcherIdentity(unittest.TestCase):
    ROWS = [
        {"bettor": "top", "status": "won", "amount": 100, "payout": 190, "pick": "win"},
        {"bettor": "top", "status": "won", "amount": 100, "payout": 190, "pick": "win"},
        {"bettor": "me", "status": "lost", "amount": 100, "payout": 0, "pick": "win"},
    ]

    def test_no_identity_attributes_nobodys_bets(self):
        w = rail16.watcher(self.ROWS, 10)
        self.assertFalse(w["identity_known"])
        self.assertEqual((w["bets"], w["wins"]), (0, 0))  # not top bettor's
        self.assertEqual(w["xp"], 50)  # rounds only

    def test_identity_filters_to_caller(self):
        w = rail16.watcher(self.ROWS, 10, bettor="me")
        self.assertTrue(w["identity_known"])
        self.assertEqual((w["bets"], w["wins"]), (1, 0))
        self.assertEqual(w["xp"], 50 + 10)
        w2 = rail16.watcher(self.ROWS, 0, player="top")
        self.assertEqual((w2["bets"], w2["wins"], w2["xp"]), (2, 2, 70))


class PartyAndSentiment(unittest.TestCase):
    def test_party_code_unpredictable_and_unpersisted(self):
        codes = {rail16.party("same-host")["code"] for _ in range(20)}
        self.assertEqual(len(codes), 20)  # not sha256(host+second)
        p = rail16.party("host")
        self.assertEqual(len(p["code"]), 10)
        self.assertTrue(set(p["code"]) <= set(rail16._PARTY_ALPHABET))
        self.assertFalse(p["persisted"])
        self.assertFalse(p["join_supported"])
        self.assertFalse(rail16.party_join(p["code"])["ok"])

    def test_sentiment_pending_only(self):
        rows = [
            {"status": "pending", "amount": 300, "pick": "win"},
            {"status": "pending", "amount": 100, "pick": "bust"},
            {"status": "won", "amount": 10000, "pick": "win"},
            {"status": "refunded", "amount": 10000, "pick": "lose"},
        ]
        s = rail16.sentiment(rows)
        self.assertEqual(s["total_staked"], 400)
        self.assertEqual(s["sentiment"], {"win": 0.75, "bust": 0.25})
        self.assertEqual(s["settled_rows_excluded"], 2)


if __name__ == "__main__":
    unittest.main()
