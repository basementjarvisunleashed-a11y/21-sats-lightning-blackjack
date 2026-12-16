#!/usr/bin/env python3
"""Integration + scenario tests for 21 Sats Blackjack v2 (mock LNbits)."""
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

HERE = Path(__file__).parent
PORT = 22121
BASE = f"http://127.0.0.1:{PORT}"


def api(path, body=None):
    req = urllib.request.Request(
        BASE + path,
        method="POST" if body is not None else "GET",
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


class BlackjackV2Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        env = {
            **os.environ,
            "PORT": str(PORT),
            "DATA_DIR": cls.tmp.name,
            "LNBITS_MOCK": "1",
            "STATIC_INDEX": str(HERE.parent / "index.html"),
            "CASHIER_CONFIG": str(Path(cls.tmp.name) / "nope.json"),
        }
        cls.proc = subprocess.Popen(
            [sys.executable, str(HERE.parent / "server.py")],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        )
        for _ in range(50):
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
        with urllib.request.urlopen(BASE + "/", timeout=10) as r:
            html = r.read().decode()
        self.assertIn("Lightning Blackjack", html)
        self.assertIn("Private table", html)
        self.assertIn("basementjarvisu", html)


class AccessCodeTest(unittest.TestCase):
    def test_private_table_gate(self):
        import tempfile as tf
        tmp = tf.TemporaryDirectory()
        env = {**os.environ, "PORT": "22122", "DATA_DIR": tmp.name,
               "LNBITS_MOCK": "1", "TABLE_ACCESS_CODE": "blueberry21",
               "STATIC_INDEX": str(HERE.parent / "index.html")}
        proc = subprocess.Popen([sys.executable, str(HERE.parent / "server.py")],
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
        sys.path.insert(0, str(HERE.parent))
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
