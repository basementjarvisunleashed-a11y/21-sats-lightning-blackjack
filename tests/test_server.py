#!/usr/bin/env python3
"""Integration tests for 21 Sats Blackjack v11 (mock LNbits)."""
import json
import os
import random
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path

os.environ.setdefault("BLOCK_TIP_HEIGHT", "980429")
os.environ.setdefault(
    "BLOCK_TIP_HASH",
    "00000000000000000002aabbccddeeff00112233445566778899aabbccddeeff")

HERE = Path(__file__).parent
ROOT = HERE if (HERE / "server.py").exists() else HERE.parent
SERVER_PY = ROOT / "server.py" if (ROOT / "server.py").exists() else HERE / "server.py"
INDEX_HTML = ROOT / "index.html" if (ROOT / "index.html").exists() else HERE.parent / "index.html"
PORT = 22121
BASE = f"http://127.0.0.1:{PORT}"


def api(path, body=None, token=None, guest_token=None, method=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["X-Session-Token"] = token
    if guest_token:
        headers["X-Guest-Token"] = guest_token
    req = urllib.request.Request(
        BASE + path,
        method=method or ("POST" if body is not None else "GET"),
        data=json.dumps(body).encode() if body is not None else None,
        headers=headers,
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


class BlackjackV2Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        env = {
            **os.environ,
            "PORT": str(PORT),
            "DATA_DIR": cls.tmp.name,
            "LNBITS_MOCK": "1", "ALLOW_REAL_SATS": "1",
            "CASHU_MOCK": "1",
            "FEDIMINT_MOCK": "1",
            "FEDIMINT_FEDERATION_ID": "fed1mocktest",
            "STATIC_INDEX": str(INDEX_HTML),
            "BLOCK_TIP_HEIGHT": "980429",
            "BLOCK_TIP_HASH": "00000000000000000002aabbccddeeff00112233445566778899aabbccddeeff",
            "CASHIER_CONFIG": str(Path(cls.tmp.name) / "nope.json"),
        }
        cls.proc = subprocess.Popen(
            [sys.executable, str(SERVER_PY)],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        )
        for _ in range(50):
            if cls.proc.poll() is not None:
                raise RuntimeError(
                    "test server exited early (port %d already in use by "
                    "a stale server?)" % PORT)
            try:
                status, health = api("/api/health")
                if status == 200 and health["ok"]:
                    break
            except Exception:
                pass
            time.sleep(0.2)
        else:
            raise RuntimeError("server did not start")

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        cls.proc.wait(timeout=10)
        cls.tmp.cleanup()

    def play_hand(self, bet=100, currency="play"):
        status, s = api("/api/deal", {"bet": bet, "currency": currency})
        self.assertEqual(status, 200, s)
        guard = 0
        while s["phase"] in ("insurance", "player"):
            guard += 1
            self.assertLess(guard, 60, "hand stuck")
            if s["phase"] == "insurance":
                status, s = api("/api/action", {"action": "no_insurance"})
            else:
                # basic strategy-lite: hit below 17, stand otherwise
                hand = s["hands"][s["active"]]
                act = "hit" if hand["total"] < 17 else "stand"
                status, s = api("/api/action", {"action": act})
            self.assertEqual(status, 200, s)
        self.assertEqual(s["phase"], "done")
        return s

    def test_health_and_state(self):
        status, h = api("/api/health")
        self.assertEqual(status, 200)
        self.assertTrue(h["private_table"])
        self.assertTrue(h["mock_lnbits"])
        status, s = api("/api/state")
        self.assertEqual(s["balances"]["play"], 21000)
        self.assertEqual(len(s["shoe"]["commitment"]), 64)

    def test_invalid_bets_rejected(self):
        for bet in (0, 20, 21001, -100, "lots"):
            status, _ = api("/api/deal", {"bet": bet, "currency": "play"})
            self.assertEqual(status, 400, bet)

    def test_many_hands_accounting(self):
        _, before = api("/api/state")
        start = before["balances"]["play"]
        rng = random.Random(21)
        for _ in range(300):
            _, s = api("/api/state")
            if s["balances"]["play"] < 500:
                api("/api/faucet", {})
                _, s = api("/api/state")
                start = s["balances"]["play"] - 0  # faucet resets baseline tracking below
            self.play_hand(bet=100)
        _, after = api("/api/state")
        self.assertGreaterEqual(after["balances"]["play"], 0)
        _, hist = api("/api/history")
        self.assertTrue(hist["ledger"])
        self.assertTrue(hist["hands"])
        # ledger is newest-first and balance_after chain is consistent at head
        self.assertEqual(hist["ledger"][0]["balance_after"],
                         after["balances"][hist["ledger"][0]["currency"]])

    def test_deposit_credit_idempotent_and_withdraw(self):
        status, dep = api("/api/deposit", {"amount": 5000})
        self.assertEqual(status, 200, dep)
        self.assertTrue(dep["bolt11"].startswith("lnbc"))
        status, chk = api(f"/api/deposit/{dep['payment_hash']}")
        self.assertEqual(chk["status"], "paid")
        self.assertEqual(chk["balances"]["real"], 5000)
        # second check must not double-credit
        status, chk2 = api(f"/api/deposit/{dep['payment_hash']}")
        self.assertEqual(chk2["balances"]["real"], 5000)
        # real-sats hand
        s = self.play_hand(bet=100, currency="real")
        self.assertIn(s["balances"]["real"], range(4800, 5300))
        # withdraw requires confirm
        status, _ = api("/api/withdraw", {"bolt11": "lnbc100n1mockabc"})
        self.assertEqual(status, 400)
        bal = s["balances"]["real"]
        status, wd = api("/api/withdraw", {"bolt11": "lnbc100n1mockabc", "confirm": True})
        self.assertEqual(status, 200, wd)
        self.assertEqual(wd["balances"]["real"], bal - 100)
        # overdraw rejected
        status, _ = api("/api/withdraw", {"bolt11": "lnbc999999n1mockabc", "confirm": True})
        self.assertEqual(status, 400)

    def test_frontend_served(self):
        # v10 lobby-first: root is games lobby, table at /blackjack
        with urllib.request.urlopen(BASE + "/", timeout=10) as r:
            lobby = r.read().decode()
        self.assertIn("HGX Arcade", lobby)
        self.assertIn("Log in with Nostr (NIP-07)", lobby)
        with urllib.request.urlopen(BASE + "/blackjack", timeout=10) as r:
            html = r.read().decode()
        self.assertIn("Lightning Blackjack", html)
        self.assertIn("HGX Arcade", html)
        self.assertIn("Private table", html)
        self.assertIn("basementjarvisu", html)


    # ---- v3 -------------------------------------------------------------
    def login_player(self, secret):
        sys.path.insert(0, str(SERVER_PY.parent))
        import nostr as nostr_lib
        _, ch = api("/api/nostr/challenge")
        event = nostr_lib.sign_event(secret, 22242, ch["challenge"])
        status, login = api("/api/nostr/login", {"event": event})
        self.assertEqual(status, 200, login)
        return login["session_token"]

    def finish_round(self, tokens):
        """tokens: {label: token-or-None}. Everyone declines insurance and
        stands; returns final state."""
        _, s = api("/api/state")
        guard = 0
        while s["phase"] in ("insurance", "player"):
            guard += 1
            self.assertLess(guard, 80, "round stuck")
            if s["phase"] == "insurance":
                acted = False
                for label, tok in tokens.items():
                    _, st = api("/api/state", token=tok)
                    mine = [x for x in st["seats"] if x["you"]]
                    if mine and not mine[0]["insurance_decided"]:
                        status, s = api("/api/action",
                                        {"action": "no_insurance"}, token=tok)
                        self.assertEqual(status, 200, s)
                        acted = True
                        break
                self.assertTrue(acted, "nobody could decide insurance")
            else:
                active = s["seats"][s["active_seat"]]
                tok = None
                for label, t in tokens.items():
                    _, st = api("/api/state", token=t)
                    if st["player"]["is_turn_player"]:
                        tok = t
                        break
                else:
                    self.fail(f"active seat {active['player']} has no driver")
                status, s = api("/api/action", {"action": "stand"}, token=tok)
                self.assertEqual(status, 200, s)
        self.assertEqual(s["phase"], "done")
        return s

    def test_v3_two_player_round_with_side_bets(self):
        api("/api/faucet", {})
        p2 = self.login_player("22" * 32)
        spectator = self.login_player("33" * 32)
        _, g0 = api("/api/state")
        _, p0 = api("/api/state", token=p2)
        status, s = api("/api/seat", {"bet": 100, "currency": "play",
                                      "side_pairs": 21, "side_21_3": 21})
        self.assertEqual(status, 200, s)
        self.assertEqual(len(s["seats"]), 1)
        self.assertTrue(s["seats"][0]["you"])
        # one seat per player
        status, _ = api("/api/seat", {"bet": 100, "currency": "play"})
        self.assertEqual(status, 400)
        # side bet validation
        status, _ = api("/api/seat", {"bet": 100, "currency": "play",
                                      "side_pairs": 20}, token=p2)
        self.assertEqual(status, 400)
        status, s = api("/api/seat", {"bet": 200, "currency": "play"}, token=p2)
        self.assertEqual(status, 200, s)
        self.assertEqual(len(s["seats"]), 2)
        # spectator cannot deal a seated round
        status, _ = api("/api/deal", {"bet": 100, "currency": "play"},
                        token=spectator)
        self.assertEqual(status, 400)
        # any seated player deals
        status, s = api("/api/deal", {}, token=p2)
        self.assertEqual(status, 200, s)
        self.assertIn(s["phase"], ("insurance", "player", "done"))
        if s["phase"] in ("insurance", "player"):
            # spectator cannot act
            act = "no_insurance" if s["phase"] == "insurance" else "hit"
            status, _ = api("/api/action", {"action": act}, token=spectator)
            self.assertEqual(status, 400)
        s = self.finish_round({"guest": None, "p2": p2})
        self.assertEqual(len(s["seats"]), 2)
        _, g1 = api("/api/state")
        _, p1 = api("/api/state", token=p2)
        guest_seat = [x for x in s["seats"] if x["player"] == "guest"][0]
        p2_seat = [x for x in s["seats"] if x["player"] != "guest"][0]
        self.assertEqual(g1["balances"]["play"] - g0["balances"]["play"],
                         guest_seat["net"])
        self.assertEqual(p1["balances"]["play"] - p0["balances"]["play"],
                         p2_seat["net"])
        self.assertIn("pairs", guest_seat["side_results"])
        self.assertIn("twentyone3", guest_seat["side_results"])
        # one hands row per seat, newest first for each player
        _, gh = api("/api/history")
        _, ph = api("/api/history", token=p2)
        self.assertEqual(gh["hands"][0]["net"], guest_seat["net"])
        self.assertEqual(ph["hands"][0]["net"], p2_seat["net"])
        self.assertEqual(s["version"], 19)

    def test_v3_seat_limit(self):
        api("/api/faucet", {})
        tokens = [None] + [self.login_player(f"{i:02x}" * 32) for i in (0x44, 0x55, 0x66, 0x77)]
        for tok in tokens:
            status, s = api("/api/seat", {"bet": 21, "currency": "play"}, token=tok)
            self.assertEqual(status, 200, s)
        self.assertEqual(len(s["seats"]), 5)
        sixth = self.login_player("88" * 32)
        status, _ = api("/api/seat", {"bet": 21, "currency": "play"}, token=sixth)
        self.assertEqual(status, 400)
        status, s = api("/api/deal", {})
        self.assertEqual(status, 200, s)
        self.finish_round({str(i): t for i, t in enumerate(tokens)})

    def test_v3_surrender_via_http(self):
        api("/api/faucet", {})
        for _ in range(30):
            _, before = api("/api/state")
            status, s = api("/api/deal", {"bet": 100, "currency": "play"})
            self.assertEqual(status, 200, s)
            if s["phase"] == "insurance":
                status, s = api("/api/action", {"action": "no_insurance"})
            if s["phase"] != "player":
                continue  # blackjack settled it; try again
            status, s = api("/api/action", {"action": "surrender"})
            self.assertEqual(status, 200, s)
            self.assertEqual(s["phase"], "done")
            self.assertEqual(s["seats"][0]["hands"][0]["result"], "surrender")
            self.assertEqual(s["balances"]["play"],
                             before["balances"]["play"] - 50)
            return
        self.fail("never reached a surrenderable hand")

    def test_v3_chat_and_leaderboard(self):
        status, r = api("/api/chat", {"text": "  good luck all  "})
        self.assertEqual(status, 200, r)
        self.assertEqual(r["chat"][-1]["text"], "good luck all")
        self.assertEqual(r["chat"][-1]["name"], "guest")
        for bad in ("", "   ", "x" * 281):
            status, _ = api("/api/chat", {"text": bad})
            self.assertEqual(status, 400)
        status, r = api("/api/chat")
        self.assertEqual(status, 200)
        self.assertLessEqual(len(r["chat"]), 50)
        status, lb = api("/api/leaderboard")
        self.assertEqual(status, 200, lb)
        self.assertTrue(lb["leaderboard"])
        row = lb["leaderboard"][0]
        for key in ("player", "hands", "net_play", "net_real", "wins",
                    "biggest_win"):
            self.assertIn(key, row)
        self.assertLessEqual(len(lb["leaderboard"]), 20)


    def test_v4_flex_comments_likes_standings(self):
        # health/state version + social config
        _, h = api("/api/health")
        self.assertEqual(h["version"], 19)
        _, st = api("/api/state")
        self.assertEqual(st["version"], 19)
        self.assertIn("table_name", st["social"])
        self.assertTrue(st["social"]["x_handle"].startswith("@"))
        # settle a hand, flex it
        s = self.play_hand(bet=100)
        hand_id = s["seats"][0]["hand_id"]
        self.assertTrue(hand_id)
        status, r = api("/api/flex", {"hand_id": hand_id})
        self.assertEqual(status, 200, r)
        self.assertTrue(r["created"])
        post = r["post"]
        self.assertIn("#21sats", post["text"])
        self.assertIn("play sats", post["text"])  # honest currency label
        _u = __import__("urllib.parse", fromlist=["urlparse"]).urlparse(post["x_share_url"])
        self.assertEqual((_u.scheme, _u.hostname, _u.path),
                         ("https", "twitter.com", "/intent/tweet"))
        self.assertNotIn(" ", post["x_share_url"])  # url-encoded
        self.assertIn("%23", post["x_share_url"])  # encoded hashtag
        # idempotent
        status, r2 = api("/api/flex", {"hand_id": hand_id})
        self.assertEqual(status, 200)
        self.assertFalse(r2["created"])
        self.assertEqual(r2["post"]["id"], post["id"])
        # ownership: bogus hand + other player's hand rejected
        status, _ = api("/api/flex", {"hand_id": 99999999})
        self.assertEqual(status, 400)
        # feed
        status, feed = api("/api/posts?limit=10")
        self.assertEqual(status, 200)
        self.assertTrue(any(p["id"] == post["id"] for p in feed["posts"]))
        # card.svg
        req = urllib.request.Request(BASE + post["card_url"])
        with urllib.request.urlopen(req, timeout=10) as resp:
            self.assertIn("image/svg+xml", resp.headers["Content-Type"])
            svg = resp.read().decode()
        self.assertIn('width="1200"', svg)
        self.assertIn("@basementjarvisu", svg)
        # like toggle
        status, like = api(f"/api/posts/{post['id']}/like", {})
        self.assertEqual(status, 200, like)
        self.assertTrue(like["liked"])
        self.assertGreaterEqual(like["likes"], 1)
        status, like = api(f"/api/posts/{post['id']}/like", {})
        self.assertFalse(like["liked"])
        # comments CRUD + validation
        for bad in ("", "   ", "x" * 281):
            status, _ = api(f"/api/posts/{post['id']}/comments", {"text": bad})
            self.assertEqual(status, 400)
        status, cm = api(f"/api/posts/{post['id']}/comments",
                         {"text": "nice flex <script>alert(1)</script>"})
        self.assertEqual(status, 200, cm)
        cid = cm["comment"]["id"]
        status, lst = api(f"/api/posts/{post['id']}/comments")
        self.assertTrue(any(c["id"] == cid for c in lst["comments"]))
        req = urllib.request.Request(BASE + f"/api/comments/{cid}", method="DELETE")
        with urllib.request.urlopen(req, timeout=10) as resp:
            self.assertEqual(resp.status, 200)
        status, lst = api(f"/api/posts/{post['id']}/comments")
        self.assertFalse(any(c["id"] == cid for c in lst["comments"]))
        status, _ = api("/api/posts/99999999/comments", {"text": "hi"})
        self.assertEqual(status, 400)
        # standings + leaderboard alias
        for window in ("all", "week", "day"):
            status, r = api(f"/api/standings?window={window}&currency=play")
            self.assertEqual(status, 200, r)
            self.assertEqual(r["points_formula"], "points = net + wins*21")
            for row in r["standings"]:
                self.assertEqual(row["points"], row["net"] + row["wins"] * 21)
                self.assertIn("current_streak", row)
                self.assertIn("win_rate", row)
            ranks = [row["rank"] for row in r["standings"]]
            self.assertEqual(ranks, sorted(ranks))
        status, _ = api("/api/standings?window=month")
        self.assertEqual(status, 400)
        status, lb = api("/api/leaderboard")
        self.assertEqual(status, 200)
        self.assertIn("leaderboard", lb)


    def test_v5_rail_betting_guest_on_seated_player(self):
        seated = self.login_player("5a" * 32)
        # finish any prior round, then reserve a seat for the nostr player
        _, s = api("/api/state")
        if s["phase"] in ("insurance", "player"):
            self.play_hand()
        status, s = api("/api/seat", {"bet": 100, "currency": "play"}, seated)
        self.assertEqual(status, 200, s)
        self.assertEqual(s["version"], 19)
        self.assertTrue(s["rail"]["open"])
        self.assertEqual(s["rail"]["odds"]["blackjack"], 9.0)
        _, guest_before = api("/api/state")
        guest_start = guest_before["balances"]["play"]
        # guest (no seat) rail-bets the seated player
        status, s = api("/api/rail", {"seat": 0, "pick": "win",
                                      "amount": 100, "currency": "play"})
        self.assertEqual(status, 200, s)
        self.assertEqual(s["rail_bet"]["status"], "pending")
        self.assertEqual(s["balances"]["play"], guest_start - 100)
        self.assertEqual(len(s["rail_bets"]), 1)
        self.assertTrue(s["rail_bets"][0]["you"])
        # duplicate and own-seat rejected
        status, _ = api("/api/rail", {"seat": 0, "pick": "lose",
                                      "amount": 100, "currency": "play"})
        self.assertEqual(status, 400)
        status, _ = api("/api/rail", {"seat": 0, "pick": "win",
                                      "amount": 100, "currency": "play"}, seated)
        self.assertEqual(status, 400)
        # deal and finish the hand as the seated player
        status, s = api("/api/deal", {}, seated)
        self.assertEqual(status, 200, s)
        status, _ = api("/api/rail", {"seat": 0, "pick": "win",
                                      "amount": 100, "currency": "play"},
                        self.login_player("5b" * 32))
        self.assertEqual(status, 400)  # rail closed after the deal
        guard = 0
        while s["phase"] in ("insurance", "player"):
            guard += 1
            self.assertLess(guard, 60)
            if s["phase"] == "insurance":
                status, s = api("/api/action", {"action": "no_insurance"}, seated)
            else:
                status, s = api("/api/action", {"action": "stand"}, seated)
            self.assertEqual(status, 200, s)
        self.assertEqual(s["phase"], "done")
        _, s = api("/api/state")  # guest view: rail bet flagged as yours
        settled = [r for r in s["rail_bets"] if r["you"]]
        self.assertEqual(len(settled), 1)
        self.assertIn(settled[0]["status"], ("won", "lost", "refunded"))
        # accounting: guest balance = start - stake + payout
        _, guest_after = api("/api/state")
        self.assertEqual(guest_after["balances"]["play"],
                         guest_start - 100 + settled[0]["payout"])
        # history + standings rail fields
        status, hist = api("/api/rail/history")
        self.assertEqual(status, 200)
        self.assertGreaterEqual(len(hist["rail_bets"]), 1)
        status, st = api("/api/standings?window=all&currency=play")
        self.assertEqual(status, 200)
        guest_rows = [r for r in st["standings"] if r["you"]]
        self.assertTrue(guest_rows)
        self.assertIn("rail_net", guest_rows[0])
        self.assertIn("rail_wins", guest_rows[0])
        self.assertGreaterEqual(guest_rows[0]["rail_bets"], 1)


    def test_v6_tips_wall_guest_token_migration_waitlist(self):
        # per-browser guest identity with its own balance
        status, g = api("/api/guest", {})
        self.assertEqual(status, 200, g)
        gt = g["guest_token"]
        self.assertEqual(g["balances"]["play"], 21000)
        status, st = api("/api/state", guest_token=gt)
        self.assertTrue(st["player"]["guest_token_identity"])
        self.assertEqual(st["version"], 19)
        # seat the shared guest, tip them from the token guest
        status, s = api("/api/seat", {"bet": 100, "currency": "play"})
        if status != 200:  # table busy from earlier test: settle/clear first
            self.play_hand()
            status, s = api("/api/seat", {"bet": 100, "currency": "play"})
        self.assertEqual(status, 200, s)
        seat_idx = len(s["seats"]) - 1
        before = api("/api/state")[1]["balances"]["play"]
        status, t = api("/api/tip", {"seat": seat_idx, "amount": 210,
                                     "currency": "play", "message": "gg <b>"},
                        guest_token=gt)
        self.assertEqual(status, 200, t)
        self.assertEqual(t["balances"]["play"], 21000 - 210)
        after = api("/api/state")[1]["balances"]["play"]
        self.assertEqual(after, before + 210)
        self.assertNotIn("<", t["tip"]["message"])
        # self-tip + bad amount rejected
        status, e = api("/api/tip", {"seat": seat_idx, "amount": 10,
                                     "currency": "play"})
        self.assertEqual(status, 400)
        status, e = api("/api/tip", {"seat": seat_idx, "amount": 0,
                                     "currency": "play"}, guest_token=gt)
        self.assertEqual(status, 400)
        # wall of fame
        status, wall = api("/api/wall")
        self.assertEqual(status, 200)
        self.assertTrue(wall["top_tippers_all_time"]["play"])
        self.assertEqual(wall["biggest_tip"]["amount"], 210)
        self.assertTrue(wall["recent_tips"])
        # waitlist join/leave via HTTP
        status, w = api("/api/waitlist", {"bet": 100, "currency": "play"},
                        guest_token=gt)
        self.assertEqual(status, 200, w)
        self.assertGreaterEqual(w["position"], 1)
        status, w2 = api("/api/waitlist", guest_token=gt)
        self.assertEqual(w2["your_position"], w["position"])
        status, left = api("/api/waitlist", guest_token=gt, method="DELETE")
        self.assertTrue(left["removed"])
        # NIP-07 login migrates the guest balance once; token then dead
        sys.path.insert(0, str(SERVER_PY.parent))
        import nostr as nostr_lib
        secret = os.urandom(32).hex()  # fresh identity each run
        status, ch = api("/api/nostr/challenge")
        event = nostr_lib.sign_event(secret, 22242, ch["challenge"], [])
        status, login = api("/api/nostr/login",
                            {"event": event, "guest_token": gt})
        self.assertEqual(status, 200, login)
        self.assertEqual(login["migrated_guest"]["play"], 21000 - 210)
        self.assertEqual(login["balances"]["play"], 21000 + 21000 - 210)
        # replay: same dead token migrates nothing more
        status, ch = api("/api/nostr/challenge")
        event = nostr_lib.sign_event(secret, 22242, ch["challenge"], [])
        status, login2 = api("/api/nostr/login",
                             {"event": event, "guest_token": gt})
        self.assertIsNone(login2["migrated_guest"])
        self.assertEqual(login2["balances"]["play"], login["balances"]["play"])
        # dead guest token falls back to shared guest
        status, st = api("/api/state", guest_token=gt)
        self.assertFalse(st["player"]["guest_token_identity"])
        # display name for the wall
        status, prof = api("/api/profile", {"display_name": "Wall Star"},
                           token=login["session_token"])
        self.assertEqual(status, 200, prof)
        status, wall = api("/api/wall")
        names = [r["player"] for r in wall["top_tippers_all_time"]["play"]]
        self.assertIn("Wall Star", names)
        # settle the seated hand to leave table clean
        status, s = api("/api/deal", {})
        guard = 0
        while s["phase"] in ("insurance", "player") and guard < 60:
            guard += 1
            act = "no_insurance" if s["phase"] == "insurance" else "stand"
            status, s = api("/api/action", {"action": act})

    def test_v7_proof_public_endpoints(self):
        import hashlib as hl
        status, s = api("/api/state")
        self.assertEqual(s["version"], 19)
        self.assertTrue(s["game"]["name"].startswith("Block 980,429"), s["game"])
        self.assertEqual(len(s["shoe"]["commitment"]), 64)
        self.assertIn("entropy", s["shoe"])
        # entropy: accepted during betting on a fresh shoe, else honest 400
        status, r = api("/api/entropy", {"seed": "viewer-entropy"})
        self.assertIn(status, (200, 400), r)
        # proof endpoints need no login/code
        status, proof = api("/api/proof")
        self.assertEqual(status, 200)
        self.assertEqual(proof["version"], 19)
        self.assertIn("chains", proof)
        status, v = api("/api/proof/verify-chain")
        self.assertTrue(v["ok"], v)
        status, hands = api("/api/proof/hands?limit=5")
        self.assertTrue(all(h["hand_hash"] for h in hands["hands"]))
        status, pays = api("/api/proof/payments?limit=5")
        self.assertTrue(all(p["entry_hash"] for p in pays["payments"]))
        # deck verify recomputes from revealed material
        body = {"server_seed": "ab" * 32, "client_seeds": ["mine"],
                "block": "00" * 32, "shoe_id": "testshoe"}
        status, out = api("/api/proof/verify", body)
        self.assertEqual(status, 200, out)
        self.assertEqual(out["commitment"],
                         hl.sha256(("ab" * 32).encode()).hexdigest())
        self.assertEqual(len(out["deck"]), 312)
        body["expected_deck_commitment"] = out["deck_commitment"]
        status, out2 = api("/api/proof/verify", body)
        self.assertTrue(out2["matches"])

    def test_v3_ecash_cashu_and_fedimint_http(self):
        # fresh player so real balance starts at 0 regardless of test order
        session = self.login_player("99" * 32)
        status, h = api("/api/health")
        self.assertTrue(h["cashu"]["enabled"] and h["cashu"]["mock"])
        self.assertTrue(h["fedimint"]["enabled"] and h["fedimint"]["mock"])
        _, s = api("/api/state", **{"token": session})
        self.assertEqual(s["balances"]["real"], 0)
        self.assertTrue(s["cashu"]["enabled"])
        self.assertEqual(s["fedimint"]["federation_id"], "fed1mocktest")
        # fund via Lightning mock deposit
        _, dep = api("/api/deposit", {"amount": 5000}, **{"token": session})
        _, chk = api(f"/api/deposit/{dep['payment_hash']}", **{"token": session})
        self.assertEqual(chk["balances"]["real"], 5000)
        # Cashu withdraw: bearer token out, balance deducted
        status, _ = api("/api/cashu/withdraw", {"amount": 2100}, **{"token": session})
        self.assertEqual(status, 400)  # confirm required
        status, w = api("/api/cashu/withdraw",
                        {"amount": 2100, "confirm": True}, **{"token": session})
        self.assertEqual(status, 200, w)
        self.assertTrue(w["token"].startswith("cashuA"))
        self.assertEqual(w["balances"]["real"], 2900)
        # token retrievable by same player, not by guest
        status, got = api(f"/api/cashu/withdraw/{w['withdrawal_id']}", **{"token": session})
        self.assertEqual(got["token"], w["token"])
        status, _ = api(f"/api/cashu/withdraw/{w['withdrawal_id']}")
        self.assertEqual(status, 400)
        # deposit the bearer token back: melt credits minus mint/LN fees
        status, d = api("/api/cashu/deposit", {"token": w["token"]}, **{"token": session})
        self.assertEqual(status, 200, d)
        self.assertEqual(d["token_total"], 2100)
        self.assertEqual(d["credited"], 2100 - d["input_fee"] - 1)
        self.assertEqual(d["balances"]["real"], 2900 + d["credited"])
        # replay rejected
        status, err = api("/api/cashu/deposit", {"token": w["token"]}, **{"token": session})
        self.assertEqual(status, 400)
        self.assertIn("replay", err["error"])
        # garbage / wrong-mint tokens rejected
        status, _ = api("/api/cashu/deposit", {"token": "cashuAnope"}, **{"token": session})
        self.assertEqual(status, 400)
        # overdraw cashu withdraw rejected, balance untouched
        bal = d["balances"]["real"]
        status, _ = api("/api/cashu/withdraw",
                        {"amount": bal + 1000, "confirm": True}, **{"token": session})
        self.assertEqual(status, 400)
        # Fedimint deposit: gateway invoice, credit once, idempotent
        status, fd = api("/api/fedimint/deposit", {"amount": 1000}, **{"token": session})
        self.assertEqual(status, 200, fd)
        self.assertTrue(fd["bolt11"].startswith("lnbc"))
        status, fc = api(f"/api/fedimint/deposit/{fd['deposit_id']}", **{"token": session})
        self.assertEqual(fc["status"], "paid")
        self.assertEqual(fc["balances"]["real"], bal + 1000)
        status, fc2 = api(f"/api/fedimint/deposit/{fd['deposit_id']}", **{"token": session})
        self.assertEqual(fc2["balances"]["real"], bal + 1000)
        # Fedimint withdraw via gateway + failure refund
        status, fw = api("/api/fedimint/withdraw",
                         {"bolt11": "lnbc400n1mockfedwallet", "confirm": True},
                         **{"token": session})
        self.assertEqual(status, 200, fw)
        self.assertEqual(fw["balances"]["real"], bal + 600)
        status, err = api("/api/fedimint/withdraw",
                          {"bolt11": "lnbc400n1mockfail", "confirm": True},
                          **{"token": session})
        self.assertEqual(status, 400)
        _, s = api("/api/state", **{"token": session})
        self.assertEqual(s["balances"]["real"], bal + 600)


    # ---- v11 Tier-1 HTTP surface ----
    def _guest(self):
        status, g = api("/api/guest", {})
        self.assertEqual(status, 200, g)
        return {"guest_token": g["guest_token"]}

    def _finish_solo_http(self, auth):
        for _ in range(60):
            _, s = api("/api/state", **auth)
            solo = s["solo"]
            if solo["phase"] not in ("insurance", "player"):
                return s
            if solo["phase"] == "insurance":
                api("/api/solo/action", {"action": "no_insurance"},
                    **auth)
            else:
                seat = solo["seats"][0]
                hand = seat["hands"][seat["active_hand"]]
                api("/api/solo/action",
                    {"action": "hit" if hand["total"] < 17 else "stand"},
                    **auth)
        self.fail("solo hand stuck")

    def test_v11_health_odds_config(self):
        status, h = api("/api/health")
        self.assertEqual(h["version"], 19)
        self.assertGreaterEqual(h["feature_registry_count"], 100)
        self.assertIn(h["table_config"]["variant"],
                      ("classic", "speed", "infinite", "salon"))
        status, odds = api("/api/odds")
        self.assertEqual(status, 200)
        self.assertEqual(len(odds["side_bets"]), 6)
        for entry in odds["side_bets"]:
            self.assertGreater(entry["rtp"], 0.8)
            self.assertLess(entry["rtp"], 1.0)

    def test_v11_multi_hand_solo_http(self):
        auth = self._guest()
        status, s = api("/api/solo/deal",
                        {"hands": [21, 42], "currency": "play",
                         "side_bets": {"hot_3": 21}}, **auth)
        self.assertEqual(status, 200, s)
        self.assertEqual(len(s["solo"]["seats"][0]["hands"]), 2)
        s = self._finish_solo_http(auth)
        self.assertEqual(s["solo"]["phase"], "done")
        # 2x REBET
        status, s = api("/api/solo/deal", {"rebet_multiplier": 2},
                        **auth)
        self.assertEqual(status, 200, s)
        self.assertEqual(s["solo"]["seats"][0]["initial_bets"], [42, 84])
        self._finish_solo_http(auth)

    def test_v11_infinite_http(self):
        auth = self._guest()
        status, r = api("/api/infinite/bet",
                        {"bet": 21, "currency": "play"}, **auth)
        self.assertEqual(status, 200, r)
        status, r = api("/api/infinite/deal", {}, **auth)
        self.assertEqual(status, 200, r)
        for _ in range(40):
            _, r = api("/api/infinite", **auth)
            inf = r["infinite"]
            if inf["phase"] == "done":
                break
            if inf["phase"] == "insurance":
                api("/api/infinite/decide",
                    {"action": "no_insurance"}, **auth)
            else:
                api("/api/infinite/decide", {"action": "stand"}, **auth)
        self.assertEqual(inf["phase"], "done")

    def test_v11_responsible_vip_seed_stats_http(self):
        auth = self._guest()
        status, r = api("/api/client-seed", {"seed": "http seed"}, **auth)
        self.assertEqual(status, 200, r)
        status, drawer = api("/api/proof/drawer", **auth)
        self.assertEqual(drawer["your_client_seed"], "http seed")
        status, r = api("/api/responsible/limits",
                        {"limits": {"loss_day": 1000}}, **auth)
        self.assertEqual(r["applied_now"]["loss_day"], 1000)
        status, r = api("/api/responsible/limits",
                        {"limits": {"loss_day": 2000}}, **auth)
        self.assertIn("loss_day", r["pending_24h"])
        status, dash = api("/api/responsible", **auth)
        self.assertIn("reality_check", dash)
        status, vip = api("/api/vip", **auth)
        self.assertIn("rakeback_rate", vip)
        self.assertIn("promo_pool", vip)
        status, hist = api("/api/stats/history?limit=200", **auth)
        self.assertIn("hud", hist)
        self.assertLessEqual(hist["round_count"], 200)
        if hist["rounds"] and hist["rounds"][0]["hands"]:
            hand_id = hist["rounds"][0]["hands"][0]["hand_id"]
            status, replay = api(
                f"/api/stats/replay?hand_id={hand_id}", **auth)
            self.assertTrue(replay["proof"]["hash_matches"])

    def test_v11_autoplay_http(self):
        auth = self._guest()
        status, r = api("/api/solo/autoplay/start",
                        {"hands": 3, "base_bet": 21, "currency": "play",
                         "stop_loss": 100000, "max_bet": 100,
                         "speed_ms": 0}, **auth)
        self.assertEqual(status, 200, r)
        for _ in range(100):
            _, r = api("/api/solo/autoplay/status", **auth)
            if not r["autoplay"]["running"]:
                break
            time.sleep(0.05)
        self.assertEqual(r["autoplay"]["hands_played"], 3)
        # caps mandatory over HTTP too
        status, r = api("/api/solo/autoplay/start",
                        {"hands": 3, "base_bet": 21}, **auth)
        self.assertEqual(status, 400)

    def test_v11_dealer_table_config_http(self):
        try:
            status, r = api("/api/dealer/table-config",
                            {"tier": 210, "variant": "salon"})
            self.assertEqual(status, 200, r)
            self.assertEqual(r["table_config"]["min_bet"], 210)
            status, cat = api("/api/games")
            bj = [g for g in cat["games"]
                  if g["id"] == "blackjack"][0]
            self.assertIn("salon", bj["variants"])
        finally:
            api("/api/dealer/table-config",
                {"tier": 21, "variant": "classic"})

    def test_v11_speed_endpoints_http(self):
        auth = self._guest()
        status, r = api("/api/pre-decision", {"action": "stand"}, **auth)
        self.assertEqual(r["pre_decisions"], ["stand"])
        status, r = api("/api/pre-decision", {"clear": True}, **auth)
        self.assertEqual(r["pre_decisions"], [])
        status, r = api("/api/auto-settings",
                        {"autopilot": False, "auto_stand_at": 17},
                        **auth)
        self.assertEqual(status, 200, r)
        self.assertEqual(r["auto"]["auto_stand_at"], 17)


class AccessCodeTest(unittest.TestCase):
    def test_private_table_gate(self):
        import tempfile as tf
        tmp = tf.TemporaryDirectory(ignore_cleanup_errors=True)
        env = {**os.environ, "PORT": "22122", "DATA_DIR": tmp.name,
               "LNBITS_MOCK": "1", "ALLOW_REAL_SATS": "1", "TABLE_ACCESS_CODE": "blueberry21",
               "BLOCK_TIP_HEIGHT": "980429",
               "STATIC_INDEX": str(INDEX_HTML)}
        proc = subprocess.Popen([sys.executable, str(SERVER_PY)],
                                env=env, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True)
        try:
            base = "http://127.0.0.1:22122"
            for _ in range(50):
                try:
                    with urllib.request.urlopen(base + "/api/health", timeout=5) as r:
                        health = json.loads(r.read())
                    break
                except Exception:
                    time.sleep(0.2)
            self.assertTrue(health["access_code_required"])
            # no code -> 401
            try:
                urllib.request.urlopen(base + "/api/state", timeout=5)
                self.fail("state without code should be rejected")
            except urllib.error.HTTPError as e:
                self.assertEqual(e.code, 401)
            # proof is public to viewers: no code needed
            with urllib.request.urlopen(base + "/api/proof", timeout=5) as r:
                self.assertEqual(json.loads(r.read())["version"], 19)
            with urllib.request.urlopen(base + "/api/proof/verify-chain", timeout=5) as r:
                self.assertTrue(json.loads(r.read())["ok"])
            # wrong code -> 401, right code -> 200
            for code, want in (("wrong", 401), ("blueberry21", 200)):
                req = urllib.request.Request(base + "/api/state",
                                             headers={"X-Table-Code": code})
                try:
                    with urllib.request.urlopen(req, timeout=5) as r:
                        self.assertEqual(r.status, want)
                except urllib.error.HTTPError as e:
                    self.assertEqual(e.code, want)
        finally:
            proc.terminate(); proc.wait(timeout=10); tmp.cleanup()


class BlackjackV2NostrTest(BlackjackV2Test):
    # inherits the running mock server fixture; inherited tests re-run
    # against the same server, which is harmless and fast.
    def test_login_and_balance_isolation(self):
        sys.path.insert(0, str(SERVER_PY.parent))
        import nostr as nostr_lib
        secret = "11" * 32
        pubkey = nostr_lib.pubkey_from_secret(secret)
        status, ch = api("/api/nostr/challenge")
        self.assertEqual(status, 200, ch)
        event = nostr_lib.sign_event(secret, 22242, ch["challenge"])
        status, login = api("/api/nostr/login", {"event": event})
        self.assertEqual(status, 200, login)
        self.assertEqual(login["pubkey"], pubkey)
        self.assertTrue(login["npub"].startswith("npub1"))
        self.assertEqual(login["balances"]["play"], 21000)
        # challenge replay rejected
        status, _ = api("/api/nostr/login", {"event": event})
        self.assertEqual(status, 400)
        # tampered event rejected
        _, ch2 = api("/api/nostr/challenge")
        bad = nostr_lib.sign_event(secret, 22242, ch2["challenge"])
        bad["content"] = "forged"
        status, _ = api("/api/nostr/login", {"event": bad})
        self.assertEqual(status, 400)
        # session state shows identity; guest state does not
        req = urllib.request.Request(BASE + "/api/state",
                                     headers={"X-Session-Token": login["session_token"]})
        with urllib.request.urlopen(req, timeout=10) as r:
            state = json.loads(r.read())
        self.assertEqual(state["player"]["pubkey"], pubkey)
        self.assertFalse(state["player"]["guest"])
        _, guest_state = api("/api/state")
        self.assertTrue(guest_state["player"]["guest"])



def _cbor_encode(obj):
    if isinstance(obj, int):
        if obj >= 0:
            return _cbor_head(0, obj)
        return _cbor_head(1, -1 - obj)
    if isinstance(obj, bytes):
        return _cbor_head(2, len(obj)) + obj
    if isinstance(obj, str):
        raw = obj.encode()
        return _cbor_head(3, len(raw)) + raw
    if isinstance(obj, list):
        return _cbor_head(4, len(obj)) + b"".join(_cbor_encode(x) for x in obj)
    if isinstance(obj, dict):
        return _cbor_head(5, len(obj)) + b"".join(
            _cbor_encode(k) + _cbor_encode(v) for k, v in obj.items())
    raise TypeError(obj)


def _cbor_head(major, value):
    if value < 24:
        return bytes([(major << 5) | value])
    if value < 256:
        return bytes([(major << 5) | 24, value])
    if value < 65536:
        return bytes([(major << 5) | 25]) + value.to_bytes(2, "big")
    return bytes([(major << 5) | 26]) + value.to_bytes(4, "big")


class EcashUnitTest(unittest.TestCase):
    """Pure-function + mock-mint tests, importing server.py directly."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(SERVER_PY.parent))
        import server as sv
        cls.sv = sv
        cls.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.saved = {k: getattr(sv, k) for k in
                     ("DATA_DIR", "MOCK_LNBITS", "MOCK", "CASHU_MOCK",
                      "CASHU_MOCK_MINT", "CASHU_MINT_URL", "FEDIMINT_MOCK",
                      "FEDIMINT_MOCK_GATEWAY", "FEDIMINT_GATEWAY_URL")}
        sv.DATA_DIR = Path(cls.tmp.name)
        sv.MOCK_LNBITS = True
        sv.MOCK = sv.MockLnbits()
        sv.CASHU_MOCK = True
        sv.CASHU_MOCK_MINT = sv.MockCashuMint()
        sv.CASHU_MINT_URL = ""
        sv.FEDIMINT_MOCK = True
        sv.FEDIMINT_MOCK_GATEWAY = sv.MockFedimintGateway()
        sv.FEDIMINT_GATEWAY_URL = ""
        sv.init_db()

    @classmethod
    def tearDownClass(cls):
        for k, v in cls.saved.items():
            setattr(cls.sv, k, v)
        cls.tmp.cleanup()

    def test_token_roundtrip_and_bdhke(self):
        sv = self.sv
        mint = sv.CASHU_MOCK_MINT
        token = mint.issue_token(1337)
        parsed = sv.cashu_parse_token(token)
        self.assertEqual(sum(p["amount"] for p in parsed["proofs"]), 1337)
        self.assertEqual([p["amount"] for p in parsed["proofs"]],
                         sv.cashu_split_amount(1337))
        # re-encode round-trips
        again = sv.cashu_parse_token(
            sv.cashu_encode_token(parsed["mint"], parsed["proofs"]))
        self.assertEqual(again["proofs"], parsed["proofs"])
        # blind -> mint signs -> unblind == direct proof signature
        secret = "ab" * 32
        b_hex, r = sv.cashu_blind(secret, blinding_factor=424242)
        denom = 64
        c_blinded = sv._point_hex(sv.nostr_lib._mul(
            sv._point_from_hex(b_hex), mint.secret_keys[denom]))
        c = sv.cashu_unblind(c_blinded, r, mint.pubkeys[denom])
        y = sv.cashu_hash_to_curve(secret.encode())
        self.assertEqual(c, sv._point_hex(
            sv.nostr_lib._mul(y, mint.secret_keys[denom])))
        # hash_to_curve is deterministic and even-y
        self.assertEqual(y, sv.cashu_hash_to_curve(secret.encode()))
        self.assertEqual(y[1] % 2, 0)

    def test_cashu_v4_token_decode(self):
        import base64 as b64
        sv = self.sv
        mint = sv.CASHU_MOCK_MINT
        parsed = sv.cashu_parse_token(mint.issue_token(100))
        payload = {"m": "mock://cashu", "u": "sat", "d": "test",
                   "t": [{"i": bytes.fromhex(mint.keyset_id),
                          "p": [{"a": p["amount"], "s": p["secret"],
                                 "c": bytes.fromhex(p["C"])}
                                for p in parsed["proofs"]]}]}
        token = "cashuB" + b64.urlsafe_b64encode(
            _cbor_encode(payload)).decode().rstrip("=")
        decoded = sv.cashu_parse_token(token)
        self.assertEqual(decoded["mint"], "mock://cashu")
        self.assertEqual(decoded["proofs"], parsed["proofs"])
        with self.assertRaises(ValueError):
            sv.cashu_parse_token("cashuCgarbage")

    def test_cashu_withdraw_failure_refunds(self):
        sv = self.sv
        with sv.db() as c:
            sv.adjust(c, "real", 5000, "test fund", player="ecash-unit")
            c.commit()
            original = sv.CashuMint.mint
            sv.CashuMint.mint = lambda self, q, o: (_ for _ in ()).throw(
                ValueError("mint exploded"))
            try:
                with self.assertRaises(ValueError):
                    sv.cashu_withdraw(c, 1000, player="ecash-unit")
            finally:
                sv.CashuMint.mint = original
            self.assertEqual(sv.balances(c, "ecash-unit")["real"], 5000)

    def test_disabled_rails_clean_errors(self):
        sv = self.sv
        saved = (sv.CASHU_MOCK, sv.CASHU_MINT_URL,
                 sv.FEDIMINT_MOCK, sv.FEDIMINT_GATEWAY_URL)
        sv.CASHU_MOCK = False
        sv.CASHU_MINT_URL = ""
        sv.FEDIMINT_MOCK = False
        sv.FEDIMINT_GATEWAY_URL = ""
        try:
            self.assertFalse(sv.cashu_status()["enabled"])
            self.assertFalse(sv.fedimint_status()["enabled"])
            with sv.db() as c:
                with self.assertRaisesRegex(ValueError, "Cashu rail is disabled"):
                    sv.cashu_deposit(c, "cashuAwhatever")
                with self.assertRaisesRegex(ValueError, "Cashu rail is disabled"):
                    sv.cashu_withdraw(c, 100)
                with self.assertRaisesRegex(ValueError, "Fedimint rail is disabled"):
                    sv.fedimint_deposit_create(c, 100)
                with self.assertRaisesRegex(ValueError, "Fedimint rail is disabled"):
                    sv.fedimint_withdraw(c, "lnbc100n1mockx")
        finally:
            (sv.CASHU_MOCK, sv.CASHU_MINT_URL,
             sv.FEDIMINT_MOCK, sv.FEDIMINT_GATEWAY_URL) = saved


class SocialUnitTest(unittest.TestCase):
    """Flex/standings unit tests against a temp DB (imported server)."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(SERVER_PY.parent))
        import server as sv
        cls.sv = sv
        cls.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.saved_dir = sv.DATA_DIR
        sv.DATA_DIR = Path(cls.tmp.name)
        sv.init_db()
        now = int(time.time())
        with sv.db() as c:
            # alice: W W L (streak -1) play; bob: one real win long ago
            rows = [
                ("alice", now, "play", 100, 150, "BLACKJACK"),
                ("alice", now, "play", 100, 100, "win"),
                ("alice", now, "play", 100, -100, "lose"),
                ("bob", now - 40 * 86400, "real", 100, 500, "win"),
            ]
            cls.hand_ids = {}
            for player, ts, cur, bet, net, result in rows:
                detail = json.dumps({"dealer": [], "hands": [
                    {"cards": [], "bet": bet, "result": result}],
                    "side_results": {"pairs": {"stake": 21, "result": "perfect pair",
                                               "odds": 25, "payout": 546}}})
                cur2 = c.execute(
                    "INSERT INTO hands (ts,currency,bet,net,detail,player) VALUES (?,?,?,?,?,?)",
                    (ts, cur, bet, net, detail, player))
                cls.hand_ids.setdefault(player, []).append(cur2.lastrowid)
            c.commit()

    @classmethod
    def tearDownClass(cls):
        cls.sv.DATA_DIR = cls.saved_dir
        cls.tmp.cleanup()

    def test_flex_ownership_and_text(self):
        sv = self.sv
        with sv.db() as c:
            with self.assertRaisesRegex(ValueError, "only flex your own"):
                sv.create_flex(c, "bob", self.hand_ids["alice"][0])
            with self.assertRaisesRegex(ValueError, "no settled hand"):
                sv.create_flex(c, "nobody")
            r = sv.create_flex(c, "alice", self.hand_ids["alice"][0],
                               text="<b>gg</b>")
            c.commit()
            self.assertIn("perfect pair +546", r["post"]["text"])
            self.assertIn("BLACKJACK", r["post"]["text"])
            # card escapes user text / table name safely
            svg = sv.flex_card_svg(c, r["post"]["id"])
            self.assertIn("+150", svg)
            self.assertNotIn("<b>gg</b>", svg)

    def test_comment_rate_limit(self):
        sv = self.sv
        with sv.db() as c:
            post_id = sv.create_flex(c, "alice", self.hand_ids["alice"][1])["post"]["id"]
            sv._COMMENT_TIMES.pop("spammer", None)
            for i in range(10):
                sv.add_comment(c, post_id, f"c{i}", player="spammer")
            with self.assertRaisesRegex(ValueError, "rate limit"):
                sv.add_comment(c, post_id, "one too many", player="spammer")
            c.commit()

    def test_standings_windows_currency_streak(self):
        sv = self.sv
        with sv.db() as c:
            r = sv.standings(c, "all", "play", player="alice")
            top = r["standings"][0]
            self.assertEqual(top["rank"], 1)
            self.assertTrue(top["you"])
            self.assertEqual(top["hands"], 3)
            self.assertEqual(top["wins"], 2)
            self.assertEqual(top["net"], 150)
            self.assertEqual(top["points"], 150 + 42)
            self.assertEqual(top["current_streak"], -1)
            self.assertEqual(top["blackjacks"], 1)
            self.assertEqual(top["biggest_win"], 150)
            # bob's real win is 40 days old: all shows it, week hides it
            self.assertEqual(len(sv.standings(c, "all", "real")["standings"]), 1)
            self.assertEqual(len(sv.standings(c, "week", "real")["standings"]), 0)
            self.assertEqual(len(sv.standings(c, "day", "play")["standings"]), 1)
            with self.assertRaises(ValueError):
                sv.standings(c, "year", "play")


class V6UnitTest(unittest.TestCase):
    """Tips/wall/guest/waitlist unit tests against a temp DB."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(SERVER_PY.parent))
        import server as sv
        cls.sv = sv
        cls.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.saved_dir = sv.DATA_DIR
        sv.DATA_DIR = Path(cls.tmp.name)
        sv.init_db()

    @classmethod
    def tearDownClass(cls):
        cls.sv.DATA_DIR = cls.saved_dir
        cls.tmp.cleanup()

    def setUp(self):
        self.sv._fresh_game()
        self.sv._TIP_TIMES.clear()

    def test_tip_accounting_wall_and_gates(self):
        sv = self.sv
        with sv.db() as c:
            sv.take_seat(c, 100, "play", player="seated1")
            r = sv.send_tip(c, seat=0, amount=500, currency="play",
                            message="nice", player="tipper1")
            self.assertEqual(sv.balances(c, "tipper1")["play"], 20500)
            self.assertEqual(sv.balances(c, "seated1")["play"], 21000 - 100 + 500)
            reasons = [x[0] for x in c.execute(
                "SELECT reason FROM ledger WHERE reason LIKE 'tip %'")]
            self.assertIn("tip sent", reasons)
            self.assertIn("tip received", reasons)
            with self.assertRaisesRegex(ValueError, "tip yourself"):
                sv.send_tip(c, seat=0, amount=10, player="seated1")
            with self.assertRaises(ValueError):
                sv.send_tip(c, seat=0, amount=21001, player="tipper1")
            with self.assertRaisesRegex(ValueError, "insufficient"):
                sv.send_tip(c, seat=0, amount=21000, player="tipper1")
            # old tip counts all-time but not this week
            c.execute("INSERT INTO tips (ts,from_player,to_player,amount,"
                      "currency,message) VALUES (?,?,?,?,?,?)",
                      (int(time.time()) - 30 * 86400, "oldtimer", "seated1",
                       999, "play", ""))
            wall = sv.wall_of_fame(c, "tipper1")
            all_names = [x["player"] for x in wall["top_tippers_all_time"]["play"]]
            week_names = [x["player"] for x in wall["top_tippers_week"]["play"]]
            self.assertIn("oldtimer", all_names)
            self.assertNotIn("oldtimer", week_names)
            self.assertEqual(wall["biggest_tip"]["amount"], 999)
            self.assertEqual(wall["most_tipped"]["total"], 1499)
            c.commit()

    def test_display_name(self):
        sv = self.sv
        pub = "ab" * 32
        with sv.db() as c:
            with self.assertRaisesRegex(ValueError, "NIP-07"):
                sv.set_display_name(c, "Nope", player="guest")
            sv.set_display_name(c, "  Satoshi   Fan ", player=pub)
            self.assertEqual(sv._short_label(pub, c), "Satoshi Fan")
            with self.assertRaises(ValueError):
                sv.set_display_name(c, "x" * 25, player=pub)
            c.commit()

    def test_guest_token_and_migration_once(self):
        sv = self.sv
        pub = "cd" * 32
        with sv.db() as c:
            g = sv.create_guest_token(c)
            guest_player = sv._guest_player_for_token(c, g["guest_token"])
            self.assertTrue(guest_player.startswith("guest:"))
            sv.adjust(c, "play", -1000, "bet escrow", player=guest_player)
            c.execute("INSERT INTO hands (ts,currency,bet,net,detail,player) "
                      "VALUES (?,?,?,?,?,?)",
                      (int(time.time()), "play", 100, 100, "{}", guest_player))
            moved = sv.migrate_guest_to_nostr(c, g["guest_token"], pub)
            self.assertEqual(moved["play"], 20000)
            self.assertEqual(sv.balances(c, pub)["play"], 41000)
            self.assertEqual(sv.balances(c, guest_player)["play"], 0)
            self.assertEqual(c.execute(
                "SELECT COUNT(*) FROM hands WHERE player=?", (pub,)).fetchone()[0], 1)
            self.assertIsNone(sv._guest_player_for_token(c, g["guest_token"]))
            self.assertIsNone(sv.migrate_guest_to_nostr(c, g["guest_token"], pub))
            self.assertEqual(sv.balances(c, pub)["play"], 41000)
            c.commit()

    def test_waitlist_history_priority_and_auto_seat(self):
        sv = self.sv
        with sv.db() as c:
            now = int(time.time())
            # newcomer joins FIRST, veteran (50 hands) joins second
            sv.ensure_player(c, "newcomer")
            sv.ensure_player(c, "veteran")
            c.execute("UPDATE players SET created=? WHERE pubkey='newcomer'", (now,))
            c.execute("UPDATE players SET created=? WHERE pubkey='veteran'",
                      (now - 86400,))
            for _ in range(50):
                c.execute("INSERT INTO hands (ts,currency,bet,net,detail,player) "
                          "VALUES (?,?,?,?,?,?)", (now, "play", 100, 0, "{}", "veteran"))
            # fill table with 5 seats, round betting
            for i in range(5):
                sv.take_seat(c, 100, "play", player=f"filler{i}")
            w1 = sv.join_waitlist(c, 100, "play", player="newcomer")
            w2 = sv.join_waitlist(c, 100, "play", player="veteran")
            self.assertEqual(w2["position"], 1)   # history beats arrival
            # newcomer joined first but now queues behind the veteran
            self.assertEqual(sv.waitlist_view(c, "newcomer")["your_position"], 2)
            view = sv.waitlist_view(c, "newcomer")
            self.assertEqual(view["queue"][0]["priority"]["hands_played"], 50)
            # settle round: deal + stand everyone -> auto-seat by priority
            sv.deal(c, player="filler0")
            guard = 0
            while sv.GAME["phase"] in ("insurance", "player") and guard < 80:
                guard += 1
                seat = sv.GAME["seats"][sv.GAME["active_seat"]]
                if sv.GAME["phase"] == "insurance":
                    for s2 in list(sv.GAME["seats"]):
                        if not s2["insurance_decided"]:
                            sv.action(c, "no_insurance", player=s2["player"])
                else:
                    sv.action(c, "stand", player=seat["player"])
            # next round opened with waitlist seated, veteran first
            self.assertEqual(sv.GAME["phase"], "betting")
            seated = [s2["player"] for s2 in sv.GAME["seats"]]
            self.assertEqual(seated[:2], ["veteran", "newcomer"])
            self.assertEqual(sv.waitlist_view(c)["queue"], [])
            # leave waitlist
            sv.join_waitlist(c, 100, "play", player="leaver")
            self.assertTrue(sv.leave_waitlist(c, "leaver")["removed"])
            c.commit()

    def test_waitlist_insufficient_balance_skipped(self):
        sv = self.sv
        with sv.db() as c:
            sv.ensure_player(c, "broke-vet")
            sv.adjust(c, "play", -20950, "bet escrow", player="broke-vet")
            for _ in range(10):
                c.execute("INSERT INTO hands (ts,currency,bet,net,detail,player) "
                          "VALUES (?,?,?,?,?,?)",
                          (int(time.time()), "play", 100, 0, "{}", "broke-vet"))
            sv.join_waitlist(c, 100, "play", player="broke-vet")
            sv.join_waitlist(c, 100, "play", player="rich-new")
            sv._promote_waitlist(c)
            seated = [s2["player"] for s2 in sv.GAME["seats"]]
            self.assertEqual(seated, ["rich-new"])
            self.assertEqual(sv.waitlist_view(c)["queue"], [])
            self.assertIn("insufficient", sv.GAME["message"])
            c.commit()


class V7ProofUnitTest(unittest.TestCase):
    """v7 PROOF: decks, entropy, chains, block-height naming."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(SERVER_PY.parent))
        import server as sv
        cls.sv = sv
        cls.saved_dir = sv.DATA_DIR
        cls.saved_shoe = sv.SHOE

    @classmethod
    def tearDownClass(cls):
        cls.sv.DATA_DIR = cls.saved_dir
        cls.sv.SHOE = cls.saved_shoe
        cls.sv._fresh_game()

    def setUp(self):
        sv = self.sv
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        sv.DATA_DIR = Path(self.tmp.name)
        sv.SHOE = sv.Shoe()
        sv._fresh_game()
        sv.init_db()

    def tearDown(self):
        self.tmp.cleanup()

    def finish(self, c, player="guest"):
        sv = self.sv
        guard = 0
        while sv.GAME["phase"] in ("insurance", "player") and guard < 40:
            guard += 1
            sv.action(c, "no_insurance" if sv.GAME["phase"] == "insurance"
                      else "stand", player=player)

    def test_deck_commitment_pre_deal_entropy_and_reveal(self):
        sv = self.sv
        with sv.db() as c:
            commitment = sv.SHOE.commit
            self.assertEqual(len(commitment), 64)
            self.assertIsNone(sv.SHOE.deck_commitment)  # not finalized yet
            r = sv.contribute_entropy(c, "blueberries-on-ice", player="guest")
            self.assertEqual(r["entropy"]["client_seed_count"], 1)
            sv.take_seat(c, 100, "play")
            sv.deal(c)
            # deck fixed before first card; first cards are deck tail
            self.assertEqual(len(sv.SHOE.deck_commitment), 64)
            self.assertEqual(sv.GAME["seats"][0]["hands"][0]["cards"][0],
                             sv.SHOE.full_deck[-1])
            self.assertEqual(sv.GAME["dealer"][0], sv.SHOE.full_deck[-2])
            with self.assertRaisesRegex(ValueError, "betting|finalized"):
                sv.contribute_entropy(c, "too late", player="guest")
            self.finish(c)
            # reveal at reshuffle recomputes exactly
            rev = sv.SHOE.reveal()
            v = sv.verify_deck_proof(
                rev["server_seed"],
                [e["seed"] for e in rev["client_seeds"]],
                rev["block_entropy"], rev["shoe_id"])
            self.assertEqual(v["commitment"], commitment)
            self.assertEqual(v["deck_commitment"], rev["deck_commitment"])
            self.assertEqual(v["deck"], rev["deck"])
            self.assertEqual(len(v["deck"]), 312)
            c.commit()

    def test_entropy_mixing_changes_seed(self):
        sv = self.sv
        base = sv.derive_final_seed("aa" * 32, [], "blockhash", "shoe1")
        with_client = sv.derive_final_seed(
            "aa" * 32, [sv.sha256_hex("mine")], "blockhash", "shoe1")
        other_block = sv.derive_final_seed("aa" * 32, [], "other", "shoe1")
        self.assertNotEqual(base, with_client)
        self.assertNotEqual(base, other_block)
        # arrival order cannot matter: hashes are sorted
        h = [sv.sha256_hex("a"), sv.sha256_hex("b")]
        self.assertEqual(
            sv.derive_final_seed("aa" * 32, h, "blk", "s"),
            sv.derive_final_seed("aa" * 32, list(reversed(h)), "blk", "s"))

    def test_hand_and_payment_chains_and_tamper(self):
        sv = self.sv
        with sv.db() as c:
            sv.contribute_entropy(c, "chain-seed")
            sv.take_seat(c, 100, "play")
            sv.deal(c)
            self.finish(c)
            sv.send_tip(c, player_ref="guest", amount=21, player="tipper")
            v = sv.verify_chains(c)
            self.assertTrue(v["ok"], v)
            self.assertGreaterEqual(v["hands"]["count"], 1)
            self.assertGreaterEqual(v["payments"]["count"], 3)
            hands = sv.proof_hands(c)["hands"]
            self.assertTrue(hands[0]["round_name"].startswith("Block 980,429"))
            self.assertEqual(hands[0]["block_height"], 980429)
            pays = sv.proof_payments(c)["payments"]
            self.assertTrue(all(p["entry_hash"] and p["prev_hash"]
                                for p in pays))
            self.assertNotIn("ref", pays[0])  # no invoices/secrets public
            # tamper a payment -> chain breaks at that row
            victim = pays[-1]["id"]
            c.execute("UPDATE ledger SET delta=delta+100000 WHERE id=?",
                      (victim,))
            v2 = sv.verify_chains(c)
            self.assertFalse(v2["ok"])
            self.assertEqual(v2["payments"]["broken_at"], victim)
            c.rollback()

    def test_backfill_chains_old_rows(self):
        sv = self.sv
        with sv.db() as c:
            now = int(time.time())
            c.execute("INSERT INTO ledger (ts,currency,delta,balance_after,"
                      "reason,ref,player) VALUES (?,?,?,?,?,?,?)",
                      (now, "play", -100, 20900, "bet escrow", "", "guest"))
            c.execute("INSERT INTO hands (ts,currency,bet,net,detail,player)"
                      " VALUES (?,?,?,?,?,?)",
                      (now, "play", 100, -100, "{}", "guest"))
            sv._backfill_chains(c)
            v = sv.verify_chains(c)
            self.assertTrue(v["ok"], v)
            row = c.execute("SELECT backfilled, entry_hash FROM ledger"
                            ).fetchone()
            self.assertEqual(row["backfilled"], 1)
            self.assertEqual(len(row["entry_hash"]), 64)
            c.commit()

    def test_block_naming_and_honest_failure(self):
        sv = self.sv
        name, slug = sv.round_name_for(980429, 12)
        self.assertEqual(name, "Block 980,429 \u00b7 Round 12")
        self.assertEqual(slug, "block-980429-round-12")
        saved_url = sv.BLOCK_TIP_URL
        saved_h = os.environ.pop("BLOCK_TIP_HEIGHT", None)
        saved_hash = os.environ.pop("BLOCK_TIP_HASH", None)
        try:
            sv.BLOCK_TIP_URL = ""
            tip = sv.fetch_block_tip()
            self.assertIsNone(tip["height"])  # never fabricated
            name, slug = sv.round_name_for(tip["height"], 3)
            self.assertIn("unavailable", name)
        finally:
            sv.BLOCK_TIP_URL = saved_url
            if saved_h:
                os.environ["BLOCK_TIP_HEIGHT"] = saved_h
            if saved_hash:
                os.environ["BLOCK_TIP_HASH"] = saved_hash
        # env override = test hook
        self.assertEqual(sv.fetch_block_tip()["height"], 980429)


class V8UnitTest(unittest.TestCase):
    """v8: access modes, dealer node gate, fedi founding (module level)."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(SERVER_PY.parent))
        import server as sv
        import nostr as nostr_lib
        cls.sv = sv
        cls.nostr = nostr_lib
        cls.saved_dir = sv.DATA_DIR
        cls.saved_shoe = sv.SHOE

    @classmethod
    def tearDownClass(cls):
        cls.sv.DATA_DIR = cls.saved_dir
        cls.sv.SHOE = cls.saved_shoe
        cls.sv._fresh_game()

    def setUp(self):
        sv = self.sv
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        sv.DATA_DIR = Path(self.tmp.name)
        sv.SHOE = sv.Shoe()
        sv._fresh_game()
        sv.init_db()

    def tearDown(self):
        self.tmp.cleanup()

    def pubkey(self, secret):
        return self.nostr.pubkey_from_secret(secret)

    def test_invite_mode_blocks_and_redeem_grants(self):
        sv = self.sv
        alice = self.pubkey("aa" * 32)
        bob = self.pubkey("bb" * 32)
        with sv.db() as c:
            # anyone mode: open
            self.assertEqual(sv.access_view(c, bob)["mode"], "anyone")
            sv.take_seat(c, 100, "play", player=alice)
            sv.GAME.update(phase="done", seats=[])
            # switch to invite-only for the next game
            r = sv.set_access_mode(c, "invite")
            self.assertEqual(r["mode"], "invite")
            self.assertFalse(sv.has_invite_rights(c, bob))
            # view/proof still public
            self.assertEqual(sv.public_state(c, bob)["access"]["mode"],
                             "invite")
            self.assertEqual(sv.proof_summary(c, recent=0)["access"]["mode"],
                             "invite")
            # seat / waitlist / chat blocked
            with self.assertRaises(ValueError):
                sv.take_seat(c, 100, "play", player=bob)
            with self.assertRaises(ValueError):
                sv.join_waitlist(c, 100, "play", player=bob)
            with self.assertRaises(ValueError):
                sv.post_chat(c, "hello", player=bob)
            # invited alice seats; bob still cannot rail or tip
            inv = sv.create_invite(c, "alice", max_uses=1, expires_hours=24)
            self.assertIn("code", inv)
            sv.redeem_invite(c, inv["code"], player=alice)
            sv.take_seat(c, 100, "play", player=alice)
            with self.assertRaises(ValueError):
                sv.place_rail_bet(c, 0, "win", 100, "play", player=bob)
            with self.assertRaises(ValueError):
                sv.send_tip(c, seat=0, amount=21, player=bob)
            # bob redeems his own invite -> rights granted
            inv2 = sv.create_invite(c, "bob", max_uses=1, expires_hours=24)
            sv.redeem_invite(c, inv2["code"], player=bob)
            self.assertTrue(sv.has_invite_rights(c, bob))
            sv.place_rail_bet(c, 0, "win", 100, "play", player=bob)
            sv.send_tip(c, seat=0, amount=21, player=bob)
            sv.post_chat(c, "invited now", player=bob)
            c.commit()

    def test_invite_expiry_max_uses_revoke(self):
        sv = self.sv
        p1, p2, p3 = (self.pubkey(x * 32) for x in ("11", "22", "33"))
        with sv.db() as c:
            sv.set_access_mode(c, "invite")
            one = sv.create_invite(c, "one-use", max_uses=1,
                                   expires_hours=24)
            sv.redeem_invite(c, one["code"], player=p1)
            # idempotent re-redeem by same player, no extra use
            again = sv.redeem_invite(c, one["code"], player=p1)
            self.assertTrue(again["already_redeemed"])
            with self.assertRaises(ValueError):  # max uses exhausted
                sv.redeem_invite(c, one["code"], player=p2)
            # expiry
            old = sv.create_invite(c, "old", max_uses=5, expires_hours=1)
            c.execute("UPDATE invites SET expires_ts=? WHERE id=?",
                      (int(time.time()) - 10, old["invite"]["id"]))
            with self.assertRaises(ValueError):
                sv.redeem_invite(c, old["code"], player=p2)
            # revoke removes granted rights and blocks redemption
            inv = sv.create_invite(c, "revoke-me", max_uses=5,
                                   expires_hours=24)
            sv.redeem_invite(c, inv["code"], player=p3)
            self.assertTrue(sv.has_invite_rights(c, p3))
            sv.revoke_invite(c, inv["invite"]["id"])
            self.assertFalse(sv.has_invite_rights(c, p3))
            with self.assertRaises(ValueError):
                sv.redeem_invite(c, inv["code"], player=p2)
            # codes are hashed at rest, never stored in plaintext
            hashes = [r[0] for r in c.execute(
                "SELECT code_hash FROM invites")]
            self.assertTrue(all(len(h) == 64 for h in hashes))
            self.assertNotIn(one["code"], hashes)
            # back to anyone: open again
            sv.GAME.update(phase="done", seats=[])
            sv.set_access_mode(c, "anyone")
            self.assertTrue(sv.has_invite_rights(c, p2))
            c.commit()

    def test_mode_switch_waits_for_next_round(self):
        sv = self.sv
        alice = self.pubkey("aa" * 32)
        with sv.db() as c:
            sv.take_seat(c, 100, "play", player=alice)
            r = sv.set_access_mode(c, "invite")
            self.assertEqual(r["pending_mode"], "invite")
            self.assertEqual(sv.access_mode(c), "anyone")  # not yet
            sv.GAME.update(phase="done", seats=[])
            sv.apply_pending_access(c)
            self.assertEqual(sv.access_mode(c), "invite")
            c.commit()

    def test_dealer_node_check_local_vs_public_and_gate(self):
        sv = self.sv
        self.assertTrue(sv._is_local_url("http://localhost/api"))
        self.assertTrue(sv._is_local_url("http://host.docker.internal/api"))
        self.assertTrue(sv._is_local_url("http://192.168.1.50:8080/api"))
        self.assertFalse(sv._is_local_url("https://mempool.space/api"))
        saved = (sv.BLOCK_TIP_URL, sv.MOCK_LNBITS, sv.REQUIRE_DEALER_NODE, sv.ALLOW_REAL_SATS)
        sv.ALLOW_REAL_SATS = True
        try:
            # mock passes the real-sats gate regardless
            sv.MOCK_LNBITS = True
            sv.BLOCK_TIP_URL = "https://mempool.space/api"
            sv._NODE_CACHE.update(at=0, key=None, value=None)
            sv.require_real_sats()
            # non-mock + public tip source -> locked
            sv.MOCK_LNBITS = False
            sv.REQUIRE_DEALER_NODE = True
            sv._NODE_CACHE.update(at=0, key=None, value=None)
            check = sv.dealer_node_check()
            self.assertFalse(check["core"]["pass"])
            self.assertFalse(check["real_sats_allowed"])
            with self.assertRaises(ValueError):
                sv.require_real_sats()
            # local tip URL + env-override height is a test pin, not
            # live Core evidence -> core leg honestly does not pass
            sv.BLOCK_TIP_URL = "http://localhost/api"
            sv._NODE_CACHE.update(at=0, key=None, value=None)
            check = sv.dealer_node_check()
            self.assertFalse(check["core"]["pass"])
            self.assertFalse(check["core"]["rpc_verified"])
            self.assertFalse(check["lnd"]["pass"])
            with self.assertRaises(ValueError):
                sv.require_real_sats()
            # no escape hatch: REQUIRE_DEALER_NODE cannot bypass
            sv.REQUIRE_DEALER_NODE = False
            sv._NODE_CACHE.update(at=0, key=None, value=None)
            with self.assertRaises(ValueError):
                sv.require_real_sats()
        finally:
            (sv.BLOCK_TIP_URL, sv.MOCK_LNBITS,
             sv.REQUIRE_DEALER_NODE, sv.ALLOW_REAL_SATS) = saved
            sv._NODE_CACHE.update(at=0, key=None, value=None)

    def test_npub_decode_roundtrip(self):
        sv = self.sv
        pk = self.pubkey("cc" * 32)
        npub = self.nostr.npub_encode(pk)
        self.assertEqual(sv.npub_decode(npub), pk)
        self.assertEqual(sv.parse_pubkey_ref(npub), pk)
        self.assertEqual(sv.parse_pubkey_ref(pk), pk)
        self.assertIsNone(sv.npub_decode(npub[:-2] + "qq"))

    def test_fedi_founding_four_guardians(self):
        sv = self.sv
        secrets = ["a1" * 32, "b2" * 32, "c3" * 32, "d4" * 32]
        pubs = [self.pubkey(s) for s in secrets]
        stranger = self.pubkey("e5" * 32)
        with sv.db() as c:
            # guest cannot found; creator is guardian 0
            with self.assertRaises(ValueError):
                sv.fedi_start(c, "Nope", player="guest")
            r = sv.fedi_start(c, "21 Sats Federation", player=pubs[0],
                              guardian_name="guardian-0",
                              endpoint="g0.example.com:8173",
                              runs_core_lnd=True)
            self.assertEqual(r["fedi"]["guardians_ready"], 1)
            self.assertEqual(r["fedi"]["threshold"], "3-of-4")
            # invite 3 trusted by npub
            for pk in pubs[1:]:
                sv.fedi_invite(c, self.nostr.npub_encode(pk),
                               player=pubs[0])
            # a 5th guardian is rejected
            with self.assertRaises(ValueError):
                sv.fedi_invite(c, self.nostr.npub_encode(stranger),
                               player=pubs[0])
            # wrong npub cannot accept someone else's slot
            with self.assertRaises(ValueError):
                sv.fedi_accept(c, player=stranger, name="stranger",
                               endpoint="evil.example.com:8173",
                               runs_core_lnd=True)
            # complete too early is rejected
            with self.assertRaises(ValueError):
                sv.fedi_complete(c, "fedid123456789",
                                 "fed1" + "q" * 40, player=pubs[0])
            # guardians accept + ready
            for i, pk in enumerate(pubs[1:], 1):
                r = sv.fedi_accept(c, player=pk, name=f"guardian-{i}",
                                   endpoint=f"g{i}.example.com:8173",
                                   runs_core_lnd=True)
                self.assertTrue(r["ready"])
            view = sv.fedi_view(c, pubs[0])
            self.assertEqual(view["guardians_ready"], 4)
            self.assertEqual(view["status"], "ready")
            self.assertIn("fedimintd", view["guardians"][1]
                          ["compose_snippet"])
            self.assertIn("8173", view["guardians"][1]["compose_snippet"])
            # transcript is hash-chained
            events = list(reversed(view["transcript"]))
            self.assertGreaterEqual(len(events), 6)
            prev = sv.GENESIS_HASH
            for e in events:
                self.assertEqual(e["prev_hash"], prev)
                body = {"session_id": view["session"]["id"],
                        "ts": e["ts"], "actor": e["actor"],
                        "type": e["type"], "detail": e["detail"],
                        "prev_hash": e["prev_hash"]}
                self.assertEqual(sv.canonical_hash(body), e["event_hash"])
                prev = e["event_hash"]
            self.assertEqual(view["session"]["transcript_head"], prev)
            # non-creator cannot complete; creator can
            with self.assertRaises(PermissionError):
                sv.fedi_complete(c, "fedid123456789", "fed1" + "q" * 40,
                                 player=pubs[1])
            r = sv.fedi_complete(c, "fedid123456789", "fed1" + "q" * 40,
                                 player=pubs[0])
            self.assertEqual(r["fedi"]["status"], "complete")
            self.assertEqual(r["fedi"]["session"]["federation_id"],
                             "fedid123456789")
            self.assertTrue(r["fedi"]["gateway_next_steps"])
            # proof carries fedi + access
            proof = sv.proof_summary(c, recent=0)
            self.assertEqual(proof["fedi"]["status"], "complete")
            self.assertEqual(proof["fedi"]["guardians_ready"], 4)
            self.assertIn("access", proof)
            c.commit()


class V8HttpTest(unittest.TestCase):
    """v8 over HTTP: dealer token auth, invite flow, fedi, node-check."""

    def test_v8_http_flow(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        env = {**os.environ, "PORT": "22123", "DATA_DIR": tmp.name,
               "LNBITS_MOCK": "1", "ALLOW_REAL_SATS": "1", "CASHU_MOCK": "1", "FEDIMINT_MOCK": "1",
               "DEALER_TOKEN": "test-dealer-token",
               "BLOCK_TIP_URL": "http://localhost/api",
               "BLOCK_TIP_HEIGHT": "980429",
               "BLOCK_TIP_HASH": "00000000000000000002aabbccddeeff00112233445566778899aabbccddeeff",
               "STATIC_INDEX": str(INDEX_HTML),
               "CASHIER_CONFIG": str(Path(tmp.name) / "nope.json")}
        proc = subprocess.Popen([sys.executable, str(SERVER_PY)],
                                env=env, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True)
        base = "http://127.0.0.1:22123"

        def call(path, body=None, token=None, guest=None, dealer=None):
            headers = {"Content-Type": "application/json"}
            if token:
                headers["X-Session-Token"] = token
            if guest:
                headers["X-Guest-Token"] = guest
            if dealer:
                headers["X-Dealer-Token"] = dealer
            req = urllib.request.Request(
                base + path,
                method="POST" if body is not None else "GET",
                data=json.dumps(body).encode() if body is not None else None,
                headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=10) as r:
                    return r.status, json.loads(r.read())
            except urllib.error.HTTPError as e:
                return e.code, json.loads(e.read())

        try:
            for _ in range(50):
                try:
                    status, health = call("/api/health")
                    if status == 200:
                        break
                except Exception:
                    pass
                time.sleep(0.2)
            self.assertEqual(health["version"], 19)
            self.assertEqual(health["access"]["mode"], "anyone")
            # node-check honesty: mock + env tip never passes real sats
            status, check = call("/api/dealer/node-check")
            self.assertEqual(status, 200)
            self.assertFalse(check["dealer_runs_core_and_lnd_locally"])
            self.assertFalse(check["real_sats_allowed"])
            self.assertTrue(check["mock_simulated_sats"])
            # dealer auth: no token and wrong token are 403
            status, _ = call("/api/dealer/access", {"mode": "invite"})
            self.assertEqual(status, 403)
            status, _ = call("/api/dealer/access", {"mode": "invite"},
                             dealer="wrong")
            self.assertEqual(status, 403)
            status, r = call("/api/dealer/access", {"mode": "invite"},
                             dealer="test-dealer-token")
            self.assertEqual(status, 200, r)
            self.assertEqual(r["mode"], "invite")
            # guest identity: view ok, seat blocked
            _, g = call("/api/guest", {})
            gt = g["guest_token"]
            status, state = call("/api/state", guest=gt)
            self.assertEqual(state["access"]["mode"], "invite")
            self.assertFalse(state["access"]["invited"])
            status, _ = call("/api/seat", {"bet": 100, "currency": "play"},
                             guest=gt)
            self.assertEqual(status, 400)
            status, proof = call("/api/proof")  # proof stays public
            self.assertEqual(status, 200)
            self.assertEqual(proof["access"]["mode"], "invite")
            # dealer creates invite, guest redeems, seat works
            status, inv = call("/api/dealer/invites",
                               {"label": "guest", "max_uses": 1},
                               dealer="test-dealer-token")
            self.assertEqual(status, 200, inv)
            status, r = call("/api/invite/redeem", {"code": inv["code"]},
                             guest=gt)
            self.assertEqual(status, 200, r)
            self.assertTrue(r["invited"])
            status, state = call("/api/seat",
                                 {"bet": 100, "currency": "play"}, guest=gt)
            self.assertEqual(status, 200, state)
            # list + revoke
            status, lst = call("/api/dealer/invites",
                               dealer="test-dealer-token")
            self.assertEqual(len(lst["invites"]), 1)
            status, _ = call("/api/dealer/invites/revoke",
                             {"id": lst["invites"][0]["id"]},
                             dealer="test-dealer-token")
            self.assertEqual(status, 200)
            # restore anyone mode for cleanliness
            call("/api/dealer/access", {"mode": "anyone"},
                 dealer="test-dealer-token")

            # fedi founding over HTTP with 4 NIP-07 guardians
            sys.path.insert(0, str(SERVER_PY.parent))
            import nostr as nostr_lib
            tokens, pubs = [], []
            for secret in ("a1" * 32, "b2" * 32, "c3" * 32, "d4" * 32):
                _, ch = call("/api/nostr/challenge")
                event = nostr_lib.sign_event(secret, 22242, ch["challenge"])
                status, login = call("/api/nostr/login", {"event": event})
                self.assertEqual(status, 200, login)
                tokens.append(login["session_token"])
                pubs.append(login["pubkey"])
            status, r = call("/api/fedi/start",
                             {"name": "HTTP Federation",
                              "guardian_name": "guardian-0",
                              "endpoint": "g0.example.com:8173",
                              "runs_core_lnd": True}, token=tokens[0])
            self.assertEqual(status, 200, r)
            for pk in pubs[1:]:
                status, r = call(
                    "/api/fedi/invite",
                    {"npub": nostr_lib.npub_encode(pk)}, token=tokens[0])
                self.assertEqual(status, 200, r)
            for i in (1, 2, 3):
                status, r = call(
                    "/api/fedi/accept",
                    {"name": f"guardian-{i}",
                     "endpoint": f"g{i}.example.com:8173",
                     "runs_core_lnd": True}, token=tokens[i])
                self.assertEqual(status, 200, r)
                self.assertTrue(r["ready"])
            status, fedi = call("/api/fedi")
            self.assertEqual(fedi["guardians_ready"], 4)
            status, r = call("/api/fedi/complete",
                             {"federation_id": "fedidhttp12345",
                              "invite_code": "fed1" + "q" * 40},
                             token=tokens[0])
            self.assertEqual(status, 200, r)
            self.assertEqual(r["fedi"]["status"], "complete")
            # frontend carries v8 panels (table at /blackjack in v10)
            with urllib.request.urlopen(base + "/blackjack", timeout=10) as resp:
                html = resp.read().decode()
            self.assertIn("invite-only", html)
            self.assertIn("Start a fedi", html)
            self.assertIn("Core + LND locally", html)
        finally:
            proc.terminate(); proc.wait(timeout=10); tmp.cleanup()



class V9RegistryUnitTest(unittest.TestCase):
    """v9 lobby registry + Genesis Table (module level)."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(SERVER_PY.parent))
        import server as sv
        import nostr as nostr_lib
        cls.sv = sv
        cls.nostr = nostr_lib
        cls.saved_dir = sv.DATA_DIR
        cls.saved_shoe = sv.SHOE

    @classmethod
    def tearDownClass(cls):
        cls.sv.DATA_DIR = cls.saved_dir
        cls.sv.SHOE = cls.saved_shoe
        cls.sv._fresh_game()

    def setUp(self):
        sv = self.sv
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        sv.DATA_DIR = Path(self.tmp.name)
        sv.SHOE = sv.Shoe()
        sv._fresh_game()
        sv.init_db()
        sv._REGISTRY_HITS.clear()
        self.saved = (sv.GENESIS_TABLE, sv.TABLE_NAME,
                      sv.REGISTRY_RATE_LIMIT, sv.REGISTRY_SEED_GENESIS)
        sv.GENESIS_TABLE = False
        sv.TABLE_NAME = "21 Sats"
        sv.REGISTRY_SEED_GENESIS = True

    def tearDown(self):
        sv = self.sv
        (sv.GENESIS_TABLE, sv.TABLE_NAME, sv.REGISTRY_RATE_LIMIT,
         sv.REGISTRY_SEED_GENESIS) = self.saved
        self.tmp.cleanup()

    def announce(self, c, table_id, access="anyone", taken=0, **kw):
        body = {"table_id": table_id, "name": kw.pop("name", table_id),
                "url": kw.pop("url", f"https://{table_id}.example"),
                "access": access, "game_name": "Block 980,429 · Round 1",
                "block_height": 980429, "seats_taken": taken,
                "seats_total": 5, "phase": "betting", "version": 9,
                "dealer_node_pass": True, "real_sats": True,
                "ts": int(time.time())}
        body.update(kw)
        return self.sv.registry_announce(c, body, ip="203.0.113.9")

    def test_genesis_seed_pinned_first_and_self_listed(self):
        sv = self.sv
        with sv.db() as c:
            out = sv.registry_games(c)
            games = out["games"]
            self.assertEqual(games[0]["name"], "Genesis Table")
            self.assertTrue(games[0]["genesis"])
            self.assertTrue(games[0]["pinned"])
            self.assertEqual(games[0]["badge"], "Genesis Table")
            self.assertTrue(games[0]["seeded"])
            self.assertEqual(
                games[0]["url"],
                "http://2fjt3w2qmdkerrmssfd6sicix3gnnaq4vhz7du7sry4j3wz2bj4yitid.onion")
            self.assertTrue(games[1]["is_self"])
            self.assertEqual(games[1]["join_url"], "/blackjack")
            self.assertEqual(games[0]["join_url"],
                             "http://2fjt3w2qmdkerrmssfd6sicix3gnnaq4vhz7du7sry4j3wz2bj4yitid.onion/blackjack")
            self.assertEqual(games[0]["game_id"], "blackjack")
            self.assertEqual(out["stats"]["games_live"], 2)
            self.assertTrue(out["stats"]["genesis_seeded"])
            c.commit()

    def test_announce_sort_and_private_redaction(self):
        sv = self.sv
        with sv.db() as c:
            self.announce(c, "private-open", access="invite", taken=1,
                          name="Secret Table")
            self.announce(c, "public-full", taken=5)
            self.announce(c, "public-open", taken=2)
            games = sv.registry_games(c)["games"]
            ids = [g["table_id"] for g in games]
            self.assertEqual(ids[0], "genesis-table")
            self.assertTrue(games[1]["is_self"])
            self.assertEqual(ids[2:], ["public-open", "public-full",
                                       "private-open"])
            private = games[-1]
            self.assertTrue(private["locked"])
            self.assertTrue(private["join_requires_invite"])
            self.assertEqual(private["seats_taken"], 1)
            self.assertIn("join_url", private)
            for leaked in ("game_name", "phase", "version", "table_npub",
                           "dealer_node_pass", "real_sats", "players",
                           "balances"):
                self.assertNotIn(leaked, private)
            public = games[2]
            self.assertEqual(public["game_name"],
                             "Block 980,429 · Round 1")
            self.assertTrue(public["dealer_node_pass"])
            c.commit()

    def test_expiry_url_validation_and_rate_limit(self):
        sv = self.sv
        with sv.db() as c:
            self.announce(c, "short-lived")
            c.execute("UPDATE registry_games SET expires_ts=? "
                      "WHERE table_id='short-lived'",
                      (int(time.time()) - 1,))
            ids = [g["table_id"] for g in sv.registry_games(c)["games"]]
            self.assertNotIn("short-lived", ids)
            for bad in ("javascript:alert(1)", "ftp://x.example",
                        "https://user:pass@x.example",
                        "http://not-an-onion.onion", "https://"):
                with self.assertRaises(ValueError, msg=bad):
                    self.announce(c, "bad-url", url=bad)
            # valid onion accepted
            self.announce(
                c, "onion-table",
                url="http://2fjt3w2qmdkerrmssfd6sicix3gnnaq4vhz7du7sry4j3wz2bj4yitid.onion")
            sv.REGISTRY_RATE_LIMIT = 3
            sv._REGISTRY_HITS.clear()
            for i in range(3):
                self.announce(c, f"rl-{i}")
            with self.assertRaises(sv.RegistryRateLimited):
                self.announce(c, "rl-3")
            c.commit()

    def test_signed_announce_and_genesis_claim_rules(self):
        sv = self.sv
        secret = "cd" * 32
        npub = self.nostr.npub_encode(
            self.nostr.pubkey_from_secret(secret))
        with sv.db() as c:
            # unsigned genesis claim from a stranger is stripped
            r = self.announce(c, "fake-genesis", genesis=True,
                              name="Genesis Table")
            self.assertFalse(r["genesis"])
            # signed announce verifies; tampering rejects
            payload = sv.normalize_announce({
                "table_id": "signed-table", "name": "Signed",
                "url": "https://signed.example", "access": "anyone",
                "game_name": "Block 1 · Round 1", "block_height": 1,
                "seats_taken": 0, "seats_total": 5, "phase": "betting",
                "version": 9, "dealer_node_pass": True,
                "real_sats": False, "table_npub": npub,
                "genesis": False, "ts": int(time.time())})
            event = self.nostr.sign_event(
                secret, 30078, sv.canonical_json(payload),
                [["t", "21sats"], ["t", "registry"]])
            r = sv.registry_announce(
                c, dict(payload, signature=event), ip="203.0.113.10")
            self.assertTrue(r["signature_verified"])
            with self.assertRaises(ValueError):
                sv.registry_announce(
                    c, dict(payload, name="Tampered", signature=event),
                    ip="203.0.113.11")
            # signed canonical genesis announce replaces the seed
            payload.update(
                table_id="genesis-table", name="Genesis Table",
                url=sv.GENESIS_TABLE_URL, genesis=True,
                ts=int(time.time()))
            event = self.nostr.sign_event(
                secret, 30078, sv.canonical_json(payload),
                [["t", "21sats"], ["t", "registry"]])
            r = sv.registry_announce(
                c, dict(payload, signature=event), ip="203.0.113.12")
            self.assertTrue(r["genesis"])
            games = sv.registry_games(c)["games"]
            self.assertTrue(games[0]["genesis"])
            self.assertFalse(games[0]["seeded"])
            self.assertEqual(games[0]["seats_taken"], 0)
            c.commit()

    def test_genesis_self_and_dealer_listing_toggle(self):
        sv = self.sv
        sv.GENESIS_TABLE = True
        with sv.db() as c:
            c.execute("DELETE FROM kv WHERE key='table_id'")
            games = sv.registry_games(c)["games"]
            self.assertTrue(games[0]["genesis"])
            self.assertTrue(games[0]["is_self"])
            self.assertEqual(games[0]["badge"], "Genesis Table")
            self.assertEqual(sv.registry_view(c)["table_id"],
                             "genesis-table")
            # dealer can unlist; set a public onion URL
            r = sv.set_registry_settings(
                c, listed=False,
                public_url="http://2fjt3w2qmdkerrmssfd6sicix3gnnaq4vhz7du7sry4j3wz2bj4yitid.onion")
            self.assertFalse(r["registry"]["listed"])
            self.assertEqual(
                __import__("urllib.parse", fromlist=["urlparse"]).urlparse(
                    r["registry"]["public_table_url"]).hostname,
                "2fjt3w2qmdkerrmssfd6sicix3gnnaq4vhz7du7sry4j3wz2bj4yitid.onion")
            games = sv.registry_games(c)["games"]
            self.assertFalse(any(g["is_self"] for g in games))
            with self.assertRaises(ValueError):
                sv.set_registry_settings(c, public_url="javascript:x")
            c.commit()


class V9HttpTest(unittest.TestCase):
    """v9 over HTTP: lobby page, registry, genesis self-announce."""

    def test_v9_http_flow(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        env = {**os.environ, "PORT": "22124", "DATA_DIR": tmp.name,
               "LNBITS_MOCK": "1", "ALLOW_REAL_SATS": "1", "CASHU_MOCK": "1", "FEDIMINT_MOCK": "1",
               "DEALER_TOKEN": "test-dealer-token",
               "GENESIS_TABLE": "1", "TABLE_NAME": "Genesis Table",
               "PUBLIC_TABLE_URL":
                   "http://2fjt3w2qmdkerrmssfd6sicix3gnnaq4vhz7du7sry4j3wz2bj4yitid.onion",
               "ANNOUNCE_TO_REGISTRY": "1",
               "REGISTRY_URLS": "http://127.0.0.1:22124",
               "BLOCK_TIP_HEIGHT": "980451",
               "BLOCK_TIP_HASH": "00000000000000000002aabbccddeeff00112233445566778899aabbccddeeff",
               "STATIC_INDEX": str(INDEX_HTML),
               "CASHIER_CONFIG": str(Path(tmp.name) / "nope.json")}
        proc = subprocess.Popen([sys.executable, str(SERVER_PY)],
                                env=env, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True)
        base = "http://127.0.0.1:22124"

        def call(path, body=None, dealer=None):
            headers = {"Content-Type": "application/json"}
            if dealer:
                headers["X-Dealer-Token"] = dealer
            req = urllib.request.Request(
                base + path,
                method="POST" if body is not None else "GET",
                data=json.dumps(body).encode() if body is not None else None,
                headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=10) as r:
                    return r.status, json.loads(r.read())
            except urllib.error.HTTPError as e:
                return e.code, json.loads(e.read())

        try:
            health = None
            for _ in range(50):
                try:
                    status, health = call("/api/health")
                    if status == 200:
                        break
                except Exception:
                    pass
                time.sleep(0.2)
            self.assertEqual(health["version"], 19)
            self.assertTrue(health["registry"]["genesis"])
            self.assertEqual(health["lobby_url"], "/")
            self.assertEqual(health["table_url"], "/blackjack")
            self.assertEqual(health["games_url"], "/api/games")
            # lobby page served with genesis + filters + host section
            with urllib.request.urlopen(base + "/lobby", timeout=10) as resp:
                lobby = resp.read().decode()
            for needle in ("Hosted tables", "Host your own game",
                           "Step 1", "PLAY SOLO", "v19.0",
                           "Log in with Nostr (NIP-07)", "CLASSIC",
                           "SIT-N-GO", "/api/games", "hgx_guest_token"):
                self.assertIn(needle, lobby)
            # genesis self-announce heartbeat lands in own registry
            games = []
            for _ in range(50):
                status, out = call("/api/registry/games")
                self.assertEqual(status, 200)
                games = out["games"]
                if games and games[0]["genesis"] and \
                        not games[0]["seeded"]:
                    break
                time.sleep(0.2)
            self.assertTrue(games[0]["genesis"])
            self.assertTrue(games[0]["is_self"])
            self.assertEqual(games[0]["badge"], "Genesis Table")
            self.assertEqual(games[0]["block_height"], 980451)
            # another hosted private game announces; redacted in lobby
            status, r = call("/api/registry/announce", {
                "table_id": "friend-table", "name": "Friend Table",
                "url": "https://friend.example", "access": "invite",
                "game_name": "secret round", "block_height": 980451,
                "seats_taken": 2, "seats_total": 5, "phase": "player",
                "version": 9, "dealer_node_pass": True,
                "real_sats": True, "ts": int(time.time())})
            self.assertEqual(status, 200, r)
            _, out = call("/api/registry/games")
            friend = [g for g in out["games"]
                      if g["table_id"] == "friend-table"][0]
            self.assertTrue(friend["locked"])
            self.assertNotIn("game_name", friend)
            self.assertEqual(out["stats"]["private"], 1)
            # bad URL rejected; dealer registry settings need token
            status, _ = call("/api/registry/announce", {
                "table_id": "bad", "name": "Bad", "url": "javascript:x",
                "access": "anyone"})
            self.assertEqual(status, 400)
            status, _ = call("/api/dealer/registry", {"listed": False})
            self.assertEqual(status, 403)
            status, r = call("/api/dealer/registry", {"listed": True},
                             dealer="test-dealer-token")
            self.assertEqual(status, 200, r)
            # root is the lobby-first games home
            with urllib.request.urlopen(base + "/", timeout=10) as resp:
                root = resp.read().decode()
            self.assertIn("Step 1", root)  # rebuild lobby next-step
            self.assertIn("Log in with Nostr (NIP-07)", root)
            self.assertIn("/api/games", root)
            # table GUI at /blackjack links back to the games lobby
            with urllib.request.urlopen(base + "/blackjack", timeout=10) as resp:
                html = resp.read().decode()
            self.assertIn('href="/"', html)
            self.assertIn("Games lobby", html)
            self.assertIn("List this game in the lobby", html)
            self.assertIn("Genesis Table", html)
        finally:
            proc.terminate(); proc.wait(timeout=10); tmp.cleanup()



class V10LobbyFirstParityTest(unittest.TestCase):
    """v10 lobby-first + feature parity in ALL settings (module)."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(SERVER_PY.parent))
        import server as sv
        import nostr as nostr_lib
        cls.sv, cls.nostr = sv, nostr_lib
        cls.saved_dir, cls.saved_shoe = sv.DATA_DIR, sv.SHOE

    @classmethod
    def tearDownClass(cls):
        cls.sv.DATA_DIR, cls.sv.SHOE = cls.saved_dir, cls.saved_shoe
        cls.sv._fresh_game()

    def setUp(self):
        sv = self.sv
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        sv.DATA_DIR = Path(self.tmp.name)
        sv.SHOE = sv.Shoe(); sv._fresh_game(); sv.init_db()
        sv._REGISTRY_HITS.clear()
        self.saved = (sv.GENESIS_TABLE, sv.TABLE_NAME)
        sv.GENESIS_TABLE = False; sv.TABLE_NAME = "21 Sats"

    def tearDown(self):
        self.sv.GENESIS_TABLE, self.sv.TABLE_NAME = self.saved
        self.tmp.cleanup()

    def test_catalog_and_features_matrix(self):
        sv = self.sv
        with sv.db() as c:
            cat = sv.games_catalog(c)
            self.assertEqual(cat["version"], 19)
            ids = [g["id"] for g in cat["games"]]
            self.assertEqual(ids, ["blackjack", "poker", "roulette",
                                   "dice"])
            bj = cat["games"][0]
            self.assertEqual(bj["status"], "live")
            self.assertTrue(bj["playable"])
            self.assertEqual(bj["path"], "/blackjack")
            self.assertEqual(bj["identity"], "NIP-07")
            self.assertEqual(bj["proof"], "SHA-256")
            self.assertIn("Lightning", bj["rails"])
            self.assertGreaterEqual(bj["hosted_tables"], 2)  # genesis+self
            for soon in cat["games"][1:]:
                self.assertEqual(soon["status"], "coming_soon")
                self.assertFalse(soon["playable"])
            matrix = sv.features_matrix(c)
            feats = {f["id"]: f for f in matrix["features"]}
            for fid in ("multiplayer", "side_bets", "surrender", "rail",
                        "tips_wall", "waitlist", "cashier_lightning",
                        "cashu", "fedimint", "flex_x_nostr",
                        "comments_standings", "proof", "anyone_invite",
                        "dealer_node_gate", "fedi_founding",
                        "lobby_registry", "genesis", "identity"):
                self.assertIn(fid, feats)
                st = feats[fid]["settings"]
                # every feature: anyone+invite, play+real, local+world
                self.assertTrue(st["anyone"] and st["invite_invited"]
                                and st["play_sats"] and st["real_sats"]
                                and st["local"]
                                and st["world_funnel_onion"], fid)
                self.assertTrue(feats[fid]["honest_gate"])
            # only honest identity gate: fedi guardians are NIP-07
            self.assertFalse(feats["fedi_founding"]["settings"]["guest"])
            self.assertTrue(feats["fedi_founding"]["settings"]["nip07"])
            c.commit()

    def test_announce_game_id_and_join_paths(self):
        sv = self.sv
        with sv.db() as c:
            base = {"name": "Future", "access": "anyone",
                    "game_name": "Block 1", "block_height": 1,
                    "seats_taken": 0, "seats_total": 5,
                    "phase": "betting", "dealer_node_pass": True,
                    "real_sats": True, "ts": int(time.time())}
            r = sv.registry_announce(c, dict(
                base, table_id="poker-table", game_id="poker",
                url="https://poker.example", version=10),
                ip="203.0.113.20")
            self.assertEqual(r["game_id"], "poker")
            # pre-v10 announce without game_id defaults to blackjack,
            # join stays at its root (old table lives there)
            sv.registry_announce(c, dict(
                base, table_id="old-table",
                url="https://old.example", version=9),
                ip="203.0.113.21")
            with self.assertRaises(ValueError):
                sv.registry_announce(c, dict(
                    base, table_id="bad-game", game_id="Bad Game!",
                    url="https://bad.example", version=10),
                    ip="203.0.113.22")
            games = {g["table_id"]: g
                     for g in sv.registry_games(c)["games"]}
            self.assertEqual(games["poker-table"]["game_id"], "poker")
            self.assertEqual(games["poker-table"]["join_url"],
                             "https://poker.example/blackjack")
            self.assertEqual(games["old-table"]["game_id"], "blackjack")
            self.assertEqual(games["old-table"]["join_url"],
                             "https://old.example")
            cat = sv.games_catalog(c)["games"]
            poker = [g for g in cat if g["id"] == "poker"][0]
            self.assertEqual(poker["hosted_tables"], 1)
            c.commit()

    def test_parity_invited_guest_and_nip_all_features(self):
        """Invite mode: invited guest AND invited NIP player can seat,
        rail, tip, chat, waitlist, entropy, flex-path endpoints;
        proof/state public to the uninvited viewer throughout."""
        sv = self.sv
        nip = self.nostr.pubkey_from_secret("dd" * 32)
        with sv.db() as c:
            guest = sv.create_guest_token(c)["player"]
            sv.set_access_mode(c, "invite")
            viewer = self.nostr.pubkey_from_secret("ee" * 32)
            # proof + state public even uninvited/private
            self.assertEqual(
                sv.proof_summary(c, recent=0)["access"]["mode"], "invite")
            self.assertEqual(sv.public_state(c, viewer)["access"]["mode"],
                             "invite")
            for player in (guest, nip):
                inv = sv.create_invite(c, "parity", max_uses=1,
                                       expires_hours=24)
                sv.redeem_invite(c, inv["code"], player=player)
                self.assertTrue(sv.has_invite_rights(c, player))
            # guest seats with side bets; nip rails + tips + chats
            sv.take_seat(c, 100, "play", player=guest,
                         side_pairs=21, side_21_3=21)
            sv.place_rail_bet(c, 0, "win", 100, "play", player=nip)
            sv.send_tip(c, seat=0, amount=21, player=nip)
            sv.post_chat(c, "parity from nip", player=nip)
            sv.contribute_entropy(c, "parity-seed", player=viewer)
            # nip seats too (multiplayer), guest rails back
            sv.take_seat(c, 100, "play", player=nip)
            sv.place_rail_bet(c, 1, "win", 100, "play", player=guest)
            sv.send_tip(c, seat=1, amount=21, player=guest)
            sv.post_chat(c, "parity from guest", player=guest)
            # waitlist in invite mode for invited identities
            sv.GAME.update(phase="done", seats=[])
            sv.join_waitlist(c, 100, "play", player=guest)
            sv.join_waitlist(c, 100, "play", player=nip)
            # anyone mode: same actions open to a fresh guest identity
            sv.set_access_mode(c, "anyone")
            fresh = "guest:fresh-parity"
            sv.ensure_player(c, fresh)
            self.assertTrue(sv.has_invite_rights(c, fresh))
            c.commit()


class V10HundredFeaturesTest(unittest.TestCase):
    """100-feature registry + arcade tools (strategy/achievements/ELO/
    export/QR/headers), all live."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(SERVER_PY.parent))
        import server as sv
        cls.sv = sv
        cls.saved_dir = sv.DATA_DIR

    @classmethod
    def tearDownClass(cls):
        cls.sv.DATA_DIR = cls.saved_dir

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.sv.DATA_DIR = Path(self.tmp.name)
        self.sv.init_db()

    def tearDown(self):
        self.tmp.cleanup()

    def test_registry_exactly_100_live(self):
        sv = self.sv
        self.assertGreaterEqual(len(sv.FEATURE_REGISTRY), 100)
        self.assertEqual(len({f[0] for f in sv.FEATURE_REGISTRY}),
                         len(sv.FEATURE_REGISTRY))
        with sv.db() as c:
            matrix = sv.features_matrix(c)
        self.assertGreaterEqual(matrix["registry_count"], 100)
        self.assertTrue(all(r["status"] == "live"
                            for r in matrix["registry"]))

    def test_strategy_hint(self):
        sv = self.sv
        self.assertEqual(sv.strategy_hint(["A", "7"], "9")["action"], "hit")
        self.assertEqual(sv.strategy_hint(["8", "8"], "10")["action"],
                         "split")
        self.assertEqual(sv.strategy_hint(["10", "6"], "10")["action"],
                         "surrender")
        self.assertEqual(sv.strategy_hint(["5", "6"], "A")["action"], "hit")
        hint = sv.strategy_hint(["10", "10"], "6")
        self.assertEqual(hint["action"], "stand")
        self.assertAlmostEqual(hint["dealer_bust_probability"], 0.423)
        self.assertLess(hint["insurance_ev_per_sat"], 0)

    def test_qr_encoder(self):
        import qr
        version, modules = qr.encode(
            "http://2fjt3w2qmdkerrmssfd6sicix3gnnaq4vhz7du7sry4j3wz2bj4y"
            "itid.onion/blackjack")
        self.assertEqual(len(modules), version * 4 + 17)
        # finder pattern corners
        self.assertTrue(modules[0][0] and modules[0][6]
                        and modules[6][0])
        self.assertIn("<svg", qr.qr_svg("lightning:lnbc210n1test"))

    def test_achievements_elo_challenge_export(self):
        sv = self.sv
        with sv.db() as c:
            ach = sv.achievements(c)
            self.assertEqual(ach["total"], 12)
            elo = sv.elo_ratings(c)
            self.assertEqual(elo["baseline"], 1500)
            ch = sv.daily_challenge(c)
            self.assertIn("label", ch)
            self.assertIn("complete", ch)
            fees = sv.fee_estimate()
            self.assertIn("available", fees)
            m = sv.metrics(c)
            self.assertEqual(m["version"], 19)
            c.commit()

    def test_maintenance_and_announce(self):
        sv = self.sv
        with sv.db() as c:
            sv.kv_set(c, "maintenance", "1")
            sv.kv_set(c, "motd", "test motd")
            state = sv.public_state(c)
            self.assertTrue(state["announcement"]["maintenance"])
            self.assertEqual(state["announcement"]["motd"], "test motd")
            with self.assertRaises(ValueError):
                sv.take_seat(c, 100, "play")
            sv.kv_set(c, "maintenance", "0")
            sv.kv_set(c, "motd", "")
            c.commit()



class SoloVsDealerTest(unittest.TestCase):
    """v10 patch: solo play - one player vs dealer, instant deal +
    rebet, separate session that never disturbs multiplayer."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(SERVER_PY.parent))
        import server as sv
        import nostr as nostr_lib
        cls.sv, cls.nostr = sv, nostr_lib
        cls.saved_dir, cls.saved_shoe = sv.DATA_DIR, sv.SHOE

    @classmethod
    def tearDownClass(cls):
        cls.sv.DATA_DIR, cls.sv.SHOE = cls.saved_dir, cls.saved_shoe
        cls.sv._fresh_game()

    def setUp(self):
        sv = self.sv
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        sv.DATA_DIR = Path(self.tmp.name)
        sv.SHOE = sv.Shoe(); sv._fresh_game(); sv.init_db()

    def tearDown(self):
        self.tmp.cleanup()

    def _finish_solo(self, c, player):
        guard = 0
        while True:
            solo = self.sv._solo_public(c, player)
            if solo["phase"] not in ("insurance", "player"):
                return solo
            guard += 1
            self.assertLess(guard, 60, "solo hand stuck")
            if solo["phase"] == "insurance":
                self.sv.solo_action(c, "no_insurance", player=player)
            else:
                hand = solo["seats"][0]["hands"][
                    solo["seats"][0]["active_hand"]]
                self.sv.solo_action(
                    c, "hit" if hand["total"] < 17 else "stand",
                    player=player)

    def test_guest_solo_hand_and_instant_rebet(self):
        sv = self.sv
        with sv.db() as c:
            guest = sv.create_guest_token(c)["player"]
            sv.solo_deal(c, 100, "play", player=guest,
                         side_pairs=21, side_21_3=21)
            solo = sv._solo_public(c, guest)
            self.assertEqual(len(solo["seats"]), 1)
            self.assertEqual(len(solo["dealer"]), 2)
            self.assertIn("Solo vs Dealer", solo["round_name"])
            if solo["phase"] in ("player", "insurance"):
                # hole card hidden mid-hand
                self.assertTrue(solo["dealer"][1].get("face_down"))
            solo = self._finish_solo(c, guest)
            self.assertEqual(solo["phase"], "done")
            self.assertIsNotNone(solo["seats"][0]["net"])
            self.assertEqual(solo["last_bet"]["bet"], 100)
            # instant rebet: no bet argument repeats last solo bet
            sv.solo_deal(c, None, player=guest)
            solo = self._finish_solo(c, guest)
            self.assertEqual(solo["phase"], "done")
            self.assertEqual(solo["seats"][0]["bet"], 100)
            # multiplayer table untouched throughout
            self.assertEqual(sv.GAME["phase"], "betting")
            self.assertEqual(sv.GAME["seats"], [])
            c.commit()

    def test_solo_during_multiplayer_round(self):
        sv = self.sv
        with sv.db() as c:
            alice = sv.create_guest_token(c)["player"]
            bob = sv.create_guest_token(c)["player"]
            # multiplayer: alice seats, rail bet pending, round deals
            sv.take_seat(c, 100, "play", player=alice)
            sv.place_rail_bet(c, 0, "win", 100, "play", player=bob)
            sv.deal(c, player=alice)
            self.assertIn(sv.GAME["phase"], ("insurance", "player", "done"))
            main_phase, main_seats = sv.GAME["phase"], len(sv.GAME["seats"])
            # bob plays solo vs dealer at the same time
            sv.solo_deal(c, 100, "play", player=bob)
            solo = self._finish_solo(c, bob)
            self.assertEqual(solo["phase"], "done")
            # multiplayer round + pending rail bet undisturbed
            self.assertEqual(sv.GAME["phase"], main_phase)
            self.assertEqual(len(sv.GAME["seats"]), main_seats)
            pending = c.execute(
                "SELECT COUNT(*) FROM rail_bets WHERE status='pending'"
            ).fetchone()[0]
            self.assertEqual(pending,
                             1 if main_phase != "done" else pending)
            c.commit()

    def test_solo_invite_gate_and_nip(self):
        sv = self.sv
        nip = self.nostr.pubkey_from_secret("ab" * 32)
        with sv.db() as c:
            guest = sv.create_guest_token(c)["player"]
            sv.set_access_mode(c, "invite")
            with self.assertRaises(Exception):
                sv.solo_deal(c, 100, "play", player=guest)
            for player in (guest, nip):
                inv = sv.create_invite(c, "solo", max_uses=1,
                                       expires_hours=24)
                sv.redeem_invite(c, inv["code"], player=player)
                sv.solo_deal(c, 100, "play", player=player)
                solo = self._finish_solo(c, player)
                self.assertEqual(solo["phase"], "done")
            sv.set_access_mode(c, "anyone")
            c.commit()


class V11Tier1UnitTest(unittest.TestCase):
    """v11 Tier-1: deterministic rigged-shoe tests for every item."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(SERVER_PY.parent))
        import server as sv
        cls.sv = sv
        cls.saved_dir, cls.saved_shoe = sv.DATA_DIR, sv.SHOE

    @classmethod
    def tearDownClass(cls):
        cls.sv.DATA_DIR, cls.sv.SHOE = cls.saved_dir, cls.saved_shoe
        cls.sv._fresh_game()

    def setUp(self):
        sv = self.sv
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        sv.DATA_DIR = Path(self.tmp.name)
        sv.SHOE = sv.Shoe(); sv._fresh_game(); sv.init_db()
        sv._AUTOPLAY.clear()

    def tearDown(self):
        self.tmp.cleanup()

    def rig(self, draw_order):
        sv = self.sv
        def card(rank):
            return {"rank": rank, "suit": "\u2660", "red": False}
        sv.SHOE.cards = [card("2")] * 100 + [card(r) for r in
                                            reversed(draw_order)]
        sv.SHOE.finalized = True
        sv.SHOE.full_deck = list(sv.SHOE.cards)
        sv.SHOE.deck_commitment = sv.deck_commitment_for(
            sv.SHOE.full_deck, sv.SHOE.server_seed)
        sv.GAME.update(phase="betting", dealer=[], seats=[],
                       active_seat=0, message="", pending_round=None)

    def balance(self, c, player):
        return self.sv.balances(c, player)["play"]

    # 1. multi-hand solo + REBET / 2x REBET
    def test_multi_hand_solo_and_rebet(self):
        sv = self.sv
        # hands 18 + 16 vs dealer 16 -> hits K bust; both win
        self.rig(["10", "9", "6", "8", "7", "10", "K"])
        with sv.db() as c:
            before = self.balance(c, "mh1")
            sv.solo_deal(c, currency="play", player="mh1",
                         hands=[100, 200])
            solo = sv._solo_public(c, "mh1")
            self.assertEqual(len(solo["seats"][0]["hands"]), 2)
            self.assertEqual(solo["seats"][0]["initial_bets"], [100, 200])
            sv.solo_action(c, "stand", player="mh1")
            sv.solo_action(c, "stand", player="mh1")
            solo = sv._solo_public(c, "mh1")
            self.assertEqual(solo["phase"], "done")
            self.assertEqual(solo["seats"][0]["net"], 300)
            self.assertEqual(self.balance(c, "mh1"), before + 300)
            # 2x REBET doubles every hand
            self.rig(["10", "9", "6", "8", "7", "10", "K"])
            sv.solo_deal(c, None, player="mh1", rebet_multiplier=2)
            solo = sv._solo_public(c, "mh1")
            self.assertEqual(solo["seats"][0]["initial_bets"], [200, 400])
            sv.solo_action(c, "stand", player="mh1")
            sv.solo_action(c, "stand", player="mh1")
            self.assertEqual(self.balance(c, "mh1"), before + 300 + 600)
            with self.assertRaises(ValueError):
                sv.solo_deal(c, currency="play", player="mh1",
                             hands=[21] * 6)
            c.commit()

    def test_multi_hand_blackjack_mixed(self):
        sv = self.sv
        # hand1 A,K blackjack; hand2 9,7=16 vs dealer 6,10 -> K bust
        self.rig(["A", "9", "6", "K", "7", "10", "K"])
        with sv.db() as c:
            before = self.balance(c, "mh2")
            sv.solo_deal(c, currency="play", player="mh2",
                         hands=[100, 100])
            solo = sv._solo_public(c, "mh2")
            self.assertEqual(solo["seats"][0]["hands"][0]["result"],
                             "BLACKJACK")
            sv.solo_action(c, "stand", player="mh2")
            solo = sv._solo_public(c, "mh2")
            self.assertEqual(solo["phase"], "done")
            self.assertEqual(solo["seats"][0]["net"], 150 + 100)
            self.assertEqual(self.balance(c, "mh2"), before + 250)
            c.commit()

    # 2. pre-decisions / autopilot / honest timeout / DEAL NOW
    def test_pre_decision_and_deal_now(self):
        sv = self.sv
        self.rig(["10", "9", "8", "7", "K"])  # 18 vs 16, dealer busts
        with sv.db() as c:
            sv.queue_pre_decision(c, "stand", player="pre1")
            sv.take_seat(c, 100, "play", player="pre1")
            result = sv.deal_now(c, player="pre1")
            self.assertTrue(result["ok"])
            # queued stand fired automatically, round settled
            self.assertEqual(sv.GAME["phase"], "done")
            self.assertEqual(sv.GAME["seats"][0]["net"], 100)
            c.commit()

    def test_autopilot_double_and_insurance_decline(self):
        sv = self.sv
        with sv.db() as c:
            sv.set_auto_settings(c, {"autopilot": True}, player="auto1")
            # 5,6=11 vs 6: chart doubles, draws 10 -> 21; dealer busts
            self.rig(["5", "6", "6", "10", "10", "K"])
            sv.deal(c, 100, "play", player="auto1")
            self.assertEqual(sv.GAME["phase"], "done")
            self.assertTrue(sv.GAME["seats"][0]["hands"][0]["doubled"])
            self.assertEqual(sv.GAME["seats"][0]["net"], 200)
            # dealer ace: autopilot declines insurance, stands on 18
            self.rig(["10", "A", "8", "6"])
            sv.deal(c, 100, "play", player="auto1")
            self.assertEqual(sv.GAME["phase"], "done")
            self.assertFalse(sv.GAME["seats"][0]["insurance_taken"])
            self.assertEqual(sv.GAME["seats"][0]["net"], 100)
            c.commit()

    def test_auto_hit_stand_settings(self):
        sv = self.sv
        with sv.db() as c:
            sv.set_auto_settings(
                c, {"auto_hit_below": 17, "auto_stand_at": 17,
                    "auto_insurance": "decline"}, player="auto2")
            self.rig(["10", "9", "6", "7", "5", "K"])
            # 16 -> auto hit 5 = 21; dealer 16 -> K bust
            sv.deal(c, 100, "play", player="auto2")
            self.assertEqual(sv.GAME["phase"], "done")
            self.assertEqual(sv.GAME["seats"][0]["net"], 100)
            c.commit()

    def test_honest_timeout_decision(self):
        sv = self.sv
        with sv.db() as c:
            self.rig(["10", "9", "6", "7", "K"])  # 16: stand, dealer bust
            sv.deal(c, 100, "play", player="hon1")
            out = sv.honest_decision(c, force=True)
            self.assertEqual(out["honest_decision"], "stand")
            self.assertEqual(sv.GAME["phase"], "done")
            self.rig(["5", "9", "6", "7", "10", "K"])  # 11: hit to 21
            sv.deal(c, 100, "play", player="hon1")
            out = sv.honest_decision(c, force=True)
            self.assertEqual(out["honest_decision"], "hit")
            self.assertEqual(sv.GAME["phase"], "done")
            # insurance: decline
            self.rig(["10", "A", "8", "6"])
            sv.deal(c, 100, "play", player="hon1")
            self.assertEqual(sv.GAME["phase"], "insurance")
            out = sv.honest_decision(c, force=True)
            self.assertEqual(out["honest_decision"], "decline insurance")
            c.commit()

    # 3. infinite shared hand
    def test_infinite_shared_hand_own_decisions(self):
        sv = self.sv
        # shared 10,6 vs dealer 10,8=18; A hits 5 -> 21 wins, B stands
        self.rig(["10", "10", "6", "8", "5"])
        with sv.db() as c:
            before_a = self.balance(c, "infA")
            before_b = self.balance(c, "infB")
            sv.infinite_bet(c, 100, "play", player="infA")
            sv.infinite_bet(c, 200, "play", player="infB")
            view = sv.infinite_deal(c, player="infA")
            self.assertEqual(view["players"], 2)
            self.assertEqual(len(view["shared_hand"]), 2)
            self.assertTrue(view["dealer"][1].get("face_down"))
            sv.infinite_decide(c, "hit", player="infA")
            view = sv.infinite_decide(c, "stand", player="infB")
            self.assertEqual(view["phase"], "done")
            nets = {e["player"]: e["net"] for e in view["entries"]}
            self.assertEqual(self.balance(c, "infA"), before_a + 100)
            self.assertEqual(self.balance(c, "infB"), before_b - 200)
            rows = c.execute(
                "SELECT detail FROM hands ORDER BY id DESC LIMIT 2"
            ).fetchall()
            self.assertTrue(all(json.loads(r["detail"])["mode"]
                                == "infinite" for r in rows))
            c.commit()

    def test_infinite_timeout_honest(self):
        sv = self.sv
        self.rig(["10", "9", "8", "7", "K"])  # shared 18, dealer busts
        with sv.db() as c:
            sv.infinite_bet(c, 100, "play", player="infT")
            sv.infinite_deal(c, player="infT")
            out = sv.infinite_timeout(c, force=True)
            self.assertEqual(out["infinite"]["phase"], "done")
            c.commit()

    # 4. tiers / variants
    def test_table_tiers_and_variants(self):
        sv = self.sv
        with sv.db() as c:
            cfg = sv.set_table_config(c, tier=210,
                                      variant="speed")["table_config"]
            self.assertEqual((cfg["min_bet"], cfg["max_bet"]),
                             (210, 210000))
            self.assertEqual(cfg["turn_seconds"], 15)
            with self.assertRaises(ValueError):
                sv._validate_bet(100, "play", c)
            sv._validate_bet(210, "play", c)
            with self.assertRaises(ValueError):
                sv.set_table_config(c, tier=999)
            with self.assertRaises(ValueError):
                sv.set_table_config(c, variant="turbo")
            sv.set_table_config(c, tier=21, variant="classic")
            # registry announce carries variant/tier; lobby card shows it
            sv.registry_announce(c, {
                "table_id": "v11-table", "name": "V11",
                "url": "https://v11.example", "access": "anyone",
                "variant": "infinite", "tier": 2100}, ip="test")
            cards = sv.registry_games(c)["games"]
            card = [g for g in cards
                    if g["table_id"] == "v11-table"][0]
            self.assertEqual(card["variant"], "infinite")
            self.assertEqual(card["tier"], 2100)
            self.assertEqual(card["min_bet"], 2100)
            cat = sv.games_catalog(c)
            bj = [g for g in cat["games"] if g["id"] == "blackjack"][0]
            self.assertIn("infinite", bj["variants"])
            self.assertEqual([t["tier"] for t in bj["tiers"]],
                             [21, 210, 2100, 21000])
            c.commit()

    # 5. extra side bets + RTP
    def test_new_side_bets_payouts(self):
        sv = self.sv
        # player 7,7 dealer 7,7: hot3 three 7s, any pair, dealer pair;
        # dealer 14 hits K busts with 3 cards (bust it 3:2)
        self.rig(["7", "7", "7", "7", "K"])
        with sv.db() as c:
            before = self.balance(c, "side1")
            sv.deal(c, 100, "play", player="side1", side_bets={
                "any_pair": 100, "hot_3": 100, "bust_it": 100,
                "dealer_pair": 100})
            self.assertEqual(sv.GAME["phase"], "player")
            # deferred bets not settled yet (hole card still hidden)
            results = sv.GAME["seats"][0]["side_results"]
            self.assertEqual(results["hot_3"]["payout"], 10100)
            self.assertNotIn("dealer_pair", results)
            sv.action(c, "stand", player="side1")
            self.assertEqual(sv.GAME["phase"], "done")
            results = sv.GAME["seats"][0]["side_results"]
            self.assertEqual(results["any_pair"]["payout"], 650)
            self.assertEqual(results["dealer_pair"]["payout"], 1250)
            self.assertEqual(results["bust_it"]["payout"], 250)
            self.assertEqual(self.balance(c, "side1"),
                             before - 500 + 10100 + 650 + 1250 + 250 + 200)
            c.commit()

    def test_side_bet_evaluators_and_odds(self):
        sv = self.sv
        def card(rank, suit="\u2660", red=False):
            return {"rank": rank, "suit": suit, "red": red}
        self.assertEqual(sv.any_pair([card("8"), card("9")],
                                     [card("K"), card("K")]),
                         ("any pair", (11, 2)))
        self.assertEqual(sv.dealer_pair([card("K"), card("Q")]),
                         (None, 0))
        self.assertEqual(sv.hot_three([card("10"), card("9"),
                                       card("2", "\u2665", True)])[0],
                         "21")
        self.assertEqual(sv.hot_three([card("A"), card("9"),
                                       card("9")])[0], "19")
        self.assertEqual(sv.bust_it([card("10"), card("6"),
                                     card("K")])[1], (3, 2))
        self.assertEqual(sv.bust_it([card("10"), card("6")])[0], "void")
        odds = sv.side_bet_odds()
        self.assertEqual(len(odds["side_bets"]), 6)
        for entry in odds["side_bets"]:
            self.assertGreater(entry["rtp"], 0.80, entry)
            self.assertLess(entry["rtp"], 0.99, entry)
            self.assertAlmostEqual(entry["house_edge"],
                                   1 - entry["rtp"], places=3)

    def test_bust_it_void_refund(self):
        sv = self.sv
        # player blackjack ends round; dealer never plays -> refund
        self.rig(["A", "9", "K", "7"])
        with sv.db() as c:
            before = self.balance(c, "side2")
            sv.deal(c, 100, "play", player="side2",
                    side_bets={"bust_it": 100})
            self.assertEqual(sv.GAME["phase"], "done")
            results = sv.GAME["seats"][0]["side_results"]
            self.assertEqual(results["bust_it"]["payout"], 100)
            self.assertEqual(self.balance(c, "side2"), before + 150)
            c.commit()

    # 6. stats HUD + history + replay
    def test_stats_history_and_replay(self):
        sv = self.sv
        with sv.db() as c:
            self.rig(["10", "9", "8", "7", "K"])
            sv.deal(c, 100, "play", player="stat1")
            sv.action(c, "stand", player="stat1")
            hist = sv.stats_history(c, "stat1", limit=200)
            self.assertGreaterEqual(hist["round_count"], 1)
            rnd = hist["rounds"][0]
            self.assertTrue(rnd["round_slug"])
            self.assertEqual(rnd["dealer_total"], 26)
            self.assertTrue(rnd["dealer_bust"])
            self.assertEqual(hist["hud"]["your_last_200"]["wins"], 1)
            self.assertEqual(hist["hud"]["your_last_200"]["win_streak"], 1)
            hand_id = rnd["hands"][0]["hand_id"]
            replay = sv.stats_replay(c, hand_id)
            self.assertTrue(replay["proof"]["hash_matches"])
            self.assertEqual(replay["replay"]["dealer"][-1]["rank"], "K")
            c.commit()

    # 7. client seed + proof drawer
    def test_client_seed_feeds_entropy_and_drawer(self):
        sv = self.sv
        with sv.db() as c:
            sv.SHOE.reshuffle(reveal=False)
            out = sv.set_client_seed(c, "my lucky seed", player="seed1")
            self.assertTrue(out["contributed_to_current_shoe"])
            transcript = sv.SHOE.entropy_transcript()
            self.assertEqual(transcript["client_seeds"][0]["seed"],
                             "my lucky seed")
            drawer = sv.proof_drawer(c, "seed1")
            self.assertEqual(drawer["your_client_seed"], "my lucky seed")
            self.assertEqual(len(drawer["your_client_seed_hash"]), 64)
            self.assertIn("algorithm", drawer["verify"])
            c.commit()

    # 8. autoplay caps + run
    def test_autoplay_caps_mandatory_and_run(self):
        sv = self.sv
        with sv.db() as c:
            with self.assertRaises(ValueError):
                sv.autoplay_start(c, {"hands": 5, "base_bet": 21,
                                      "max_bet": 100}, player="ap1")
            with self.assertRaises(ValueError):
                sv.autoplay_start(c, {"hands": 5, "base_bet": 21,
                                      "stop_loss": 1000}, player="ap1")
            with self.assertRaises(ValueError):
                sv.autoplay_start(c, {"hands": 5000, "base_bet": 21,
                                      "stop_loss": 1000,
                                      "max_bet": 100}, player="ap1")
            out = sv.autoplay_start(c, {
                "hands": 5, "base_bet": 21, "currency": "play",
                "stop_loss": 100000, "max_bet": 100, "speed_ms": 0,
                "on_win": {"action": "reset"},
                "on_loss": {"action": "increase", "pct": 100}},
                player="ap1")
            self.assertTrue(out["autoplay"]["running"])
            c.commit()
        for _ in range(100):
            status = sv._AUTOPLAY["ap1"]
            if not status["running"]:
                break
            time.sleep(0.05)
        self.assertFalse(status["running"])
        self.assertEqual(status["hands_played"], 5)
        self.assertEqual(status["stop_reason"], "hand count reached")

    # 9. responsible play
    def test_responsible_limits_timeout_dashboard(self):
        sv = self.sv
        with sv.db() as c:
            out = sv.set_responsible_limits(
                c, {"loss_day": 1000, "wager_day": 150}, player="resp1")
            self.assertEqual(out["applied_now"]["loss_day"], 1000)
            # increase waits 24h
            out = sv.set_responsible_limits(c, {"loss_day": 2000},
                                            player="resp1")
            self.assertIn("loss_day", out["pending_24h"])
            self.assertEqual(out["dashboard"]["limits"]["loss_day"], 1000)
            # decrease applies instantly and clears the pending increase
            out = sv.set_responsible_limits(c, {"loss_day": 500},
                                            player="resp1")
            self.assertEqual(out["dashboard"]["limits"]["loss_day"], 500)
            self.assertNotIn("loss_day",
                             out["dashboard"]["pending_limits"])
            # wager limit enforced in bet path
            with self.assertRaises(ValueError):
                sv.check_bet_allowed(c, "resp1", "play", 200)
            sv.check_bet_allowed(c, "resp1", "play", 100)
            # deposit limit enforced
            sv.set_responsible_limits(c, {"deposit_day": 100},
                                      player="resp1")
            with self.assertRaises(ValueError):
                sv.check_deposit_allowed(c, "resp1", 200)
            # time-out blocks betting + deposits, cannot shorten
            out = sv.set_timeout(c, hours=2, player="resp1")
            self.assertEqual(out["kind"], "time-out")
            with self.assertRaises(ValueError):
                sv.check_bet_allowed(c, "resp1", "play", 21)
            with self.assertRaises(ValueError):
                sv.check_deposit_allowed(c, "resp1", 21)
            with self.assertRaises(ValueError):
                sv.set_timeout(c, hours=1, player="resp1")
            dash = sv.responsible_dashboard(c, "resp1")
            self.assertTrue(dash["blocked"])
            self.assertIn("usage", dash)
            self.assertIn("reality_check", dash)
            self.assertGreaterEqual(dash["session"]["elapsed_s"], 0)
            # self-exclusion for another player
            out = sv.set_timeout(c, days=30, player="resp2")
            self.assertEqual(out["kind"], "self-exclusion")
            c.commit()

    # 10. VIP / rakeback / promo pool
    def test_vip_xp_rakeback_claim(self):
        sv = self.sv
        with sv.db() as c:
            sv.promo_fund(c, 10000, "play")
            sv.v11_accrue(c, "vip1", "play", 210000)
            view = sv.vip_view(c, "vip1")
            self.assertEqual(view["xp"], 1050)
            self.assertGreaterEqual(view["level"], 5)
            self.assertGreater(view["rakeback_claimable_sats"]["play"], 0)
            self.assertGreater(view["pending_level_bonus"]["play"], 0)
            before = self.balance(c, "vip1")
            claim = sv.vip_claim(c, "play", player="vip1")
            self.assertGreater(claim["claimed"], 0)
            self.assertEqual(self.balance(c, "vip1"),
                             before + claim["claimed"])
            pool = sv.vip_view(c, "vip1")["promo_pool"]
            self.assertEqual(pool["play"], 10000 - claim["claimed"])
            self.assertEqual(pool["ledger"][-1]["kind"],
                             "rakeback_claim")
            self.assertEqual(pool["ledger"][-1]["prev_hash"],
                             pool["ledger"][-2]["entry_hash"])
            # claim cooldown
            with self.assertRaises(ValueError):
                sv.vip_claim(c, "play", player="vip1")
            # pool-insufficient claim keeps accrual, honest error
            sv.v11_accrue(c, "vip2", "play", 21000000)
            with self.assertRaises(ValueError):
                sv.vip_claim(c, "play", player="vip2")
            c.commit()

    def test_registry_and_version(self):
        sv = self.sv
        self.assertEqual(sv.VERSION, 19)
        self.assertGreaterEqual(len(sv.FEATURE_REGISTRY), 100)
        ids = {f[0] for f in sv.FEATURE_REGISTRY}
        for fid in ("multi_hand_solo", "infinite_shared_hand",
                    "responsible_limits", "vip_xp_levels",
                    "solo_autoplay", "pf_drawer"):
            self.assertIn(fid, ids)


if __name__ == "__main__":
    unittest.main(verbosity=2)
