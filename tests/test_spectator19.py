import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import spectator19 as sp


def state(phase="player"):
    return {
        "phase": phase, "round_id": 7, "active_seat": 0, "max_seats": 5,
        "spectators": 3,
        "game": {"name": "Block 1 Round 7", "slug": "block-1-round-7",
                 "block_height": 1},
        "dealer": [{"rank": "6", "suit": "♠", "red": False},
                   {"rank": "K", "suit": "♥", "red": True}],
        "seats": [{"player": "npub-short", "bet": 210, "currency": "play",
                   "net": -210, "done": False,
                   "hands": [{"cards": [{"rank": "10", "suit": "♣",
                                          "red": False},
                                         {"rank": "7", "suit": "♦",
                                          "red": True}],
                              "bet": 210, "total": 17, "result": "",
                              "done": False}]}],
        "rail_bets": [{"seat": 0, "pick": "win", "amount": 21,
                       "bettor": "secret-bettor"}],
        "shoe": {"seed": "never"}, "balances": {"play": 999},
        "player": {"pubkey": "abc"},
    }


class Spectator19Tests(unittest.TestCase):
    def test_hundred_honest_counts(self):
        d = sp.features()
        self.assertEqual(d["total"], 100)
        self.assertEqual(d["live"] + d["roadmap"], 100)
        self.assertEqual((d["live"], d["roadmap"]), (84, 16))
        self.assertEqual(len({f["id"] for f in d["features"]}), 100)

    def test_redaction_no_hole_or_secrets(self):
        snap = sp.redact_state(state(), captured_ts=100)
        blob = json.dumps(snap)
        self.assertTrue(snap["dealer"][1]["face_down"])
        self.assertNotIn("K", [c.get("rank") for c in snap["dealer"]])
        for bad in ("never", "secret-bettor", "balances", "pubkey", "shoe"):
            self.assertNotIn(bad, blob)
        self.assertIsNone(snap["seats"][0]["net_sats"])
        self.assertEqual(snap["rail_aggregate"][0]["amount_sats"], 21)
        self.assertTrue(sp.audit_snapshot(snap)["ok"])
        self.assertIn("Hole card hidden", snap["narration"])

    def test_delay_buffer(self):
        buf = sp.SnapshotBuffer(delay=30)
        buf.capture(state(), now=1000)
        self.assertFalse(buf.view(now=1029)["ready"])
        self.assertEqual(buf.view(now=1029)["seconds_remaining"], 1)
        out = buf.view(now=1030)
        self.assertTrue(out["ready"])
        self.assertEqual(out["snapshot_age_seconds"], 30)

    def test_delay_floor(self):
        self.assertEqual(sp.clamp_delay(1), 15)
        self.assertEqual(sp.clamp_delay(9999), 300)
        self.assertEqual(sp.clamp_delay("junk"), 30)

    def test_replay_timeline_and_share(self):
        hand = {"id": 9, "net": 210, "currency": "play",
                "block_height": 1}
        detail = {"dealer": state()["dealer"],
                  "hands": [{"cards": [{"rank": "A", "suit": "♠",
                                         "red": False},
                                        {"rank": "K", "suit": "♠",
                                         "red": False}],
                             "bet": 210, "result": "BLACKJACK"}]}
        proof = {"round_slug": "block-1-round-7", "hand_hash": "ab" * 32,
                 "hash_matches": True}
        out = sp.replay_timeline(hand, detail, proof, True)
        kinds = [s["kind"] for s in out["steps"]]
        self.assertEqual(kinds, ["dealer_upcard", "hole_hidden",
                                 "seat_hand", "dealer_reveal",
                                 "settlement"])
        self.assertTrue(out["owner"])
        self.assertIn("sats", out["share_card"]["text"])
        self.assertNotIn("$", out["share_card"]["text"])


if __name__ == "__main__":
    unittest.main()
