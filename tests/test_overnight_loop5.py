"""B10 loop5: faucet idempotency + /api/deal concurrency replay guards.

Money invariants proven at the HTTP layer under real thread contention:
- faucet top-up is idempotent: repeated/replayed calls never double-credit
- concurrent faucet storm leaves balance at exactly FAUCET (no race delta)
- concurrent /api/deal storm creates exactly ONE round: one 2xx, rest 4xx,
  balance debited exactly once (bet), hand live (player or insurance phase)
- sequential replay during a live hand is rejected ("already in play")

Play-sats only. ALLOW_REAL_SATS=0 throughout (LAW: real sats locked).
"""
import concurrent.futures
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

os.environ.setdefault("BLOCK_TIP_HEIGHT", "980429")
os.environ.setdefault(
    "BLOCK_TIP_HASH",
    "00000000000000000002aabbccddeeff00112233445566778899aabbccddeeff")

HERE = Path(__file__).parent
ROOT = HERE.parent
SERVER_PY = ROOT / "server.py"

try:
    import server as S
    FAUCET = int(S.FAUCET)
except Exception:
    S = None
    FAUCET = 21000

LIVE_PHASES = ("player", "insurance")


def api(base, path, body=None, guest_token=None, method=None):
    headers = {"Content-Type": "application/json"}
    if guest_token:
        headers["X-Guest-Token"] = guest_token
    req = urllib.request.Request(
        base + path,
        method=method or ("POST" if body is not None else "GET"),
        data=json.dumps(body).encode() if body is not None else None,
        headers=headers,
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read())
        except Exception:
            return e.code, {}


class ServerCase(unittest.TestCase):
    PORT = None  # set per subclass

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        env = {
            **os.environ,
            "PORT": str(cls.PORT),
            "DATA_DIR": cls.tmp.name,
            "LNBITS_MOCK": "1",
            "ALLOW_REAL_SATS": "0",
            "BLOCK_TIP_URL": "",
        }
        cls.base = f"http://127.0.0.1:{cls.PORT}"
        cls.proc = subprocess.Popen(
            [sys.executable, str(SERVER_PY)],
            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            cwd=str(ROOT),
        )
        deadline = time.time() + 20
        last = None
        while time.time() < deadline:
            try:
                st, _ = api(cls.base, "/api/state")
                if st == 200:
                    break
            except Exception as e:
                last = e
            time.sleep(0.2)
        else:
            cls.proc.terminate()
            raise RuntimeError(f"server never came up: {last}")

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        try:
            cls.proc.wait(timeout=5)
        except Exception:
            cls.proc.kill()
        cls.tmp.cleanup()

    def new_guest(self):
        st, g = api(self.base, "/api/guest", {})
        self.assertEqual(st, 200, g)
        tok = g.get("token") or g.get("guest_token")
        self.assertTrue(tok, g)
        return tok

    def play_bal(self, tok):
        st, s = api(self.base, "/api/state", guest_token=tok)
        self.assertEqual(st, 200)
        return s["balances"]["play"], s


class FaucetReplayTests(ServerCase):
    PORT = 22141

    def test_faucet_sequential_replay_is_idempotent(self):
        tok = self.new_guest()
        st1, _ = api(self.base, "/api/faucet", {}, guest_token=tok)
        self.assertEqual(st1, 200)
        bal1, _ = self.play_bal(tok)
        self.assertEqual(bal1, FAUCET, "first faucet must top up to FAUCET")
        st2, _ = api(self.base, "/api/faucet", {}, guest_token=tok)
        self.assertEqual(st2, 200)
        bal2, _ = self.play_bal(tok)
        self.assertEqual(bal2, FAUCET,
                         f"replayed faucet changed balance {bal1} -> {bal2}")
        api(self.base, "/api/faucet", {}, guest_token=tok)
        bal3, _ = self.play_bal(tok)
        self.assertEqual(bal3, FAUCET)

    def test_faucet_concurrent_storm_credits_exactly_once(self):
        tok = self.new_guest()
        barrier = threading.Barrier(8, timeout=10)

        def hammer(_):
            barrier.wait()
            return api(self.base, "/api/faucet", {}, guest_token=tok)

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
            results = list(ex.map(hammer, range(8)))
        codes = [c for c, _ in results]
        self.assertTrue(all(c == 200 for c in codes),
                        f"faucet storm produced non-200: {codes}")
        bal, _ = self.play_bal(tok)
        self.assertEqual(
            bal, FAUCET,
            f"concurrent faucet double-credited: {bal} != {FAUCET} "
            "(race: adjust(delta) computed from stale balance)")


class DealReplayTests(ServerCase):
    PORT = 22142

    def test_concurrent_deal_creates_exactly_one_round(self):
        tok = self.new_guest()
        st, _ = api(self.base, "/api/faucet", {}, guest_token=tok)
        self.assertEqual(st, 200)
        start_bal, _ = self.play_bal(tok)
        self.assertEqual(start_bal, FAUCET)
        barrier = threading.Barrier(6, timeout=10)

        def hammer(_):
            barrier.wait()
            return api(self.base, "/api/deal",
                       {"bet": 100, "currency": "play"}, guest_token=tok)

        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
            results = list(ex.map(hammer, range(6)))
        codes = sorted(c for c, _ in results)
        oks = [c for c in codes if 200 <= c < 300]
        self.assertEqual(len(oks), 1,
                         f"concurrent deal must create ONE round, got {codes}")
        bal, s = self.play_bal(tok)
        self.assertEqual(bal, FAUCET - 100,
                         f"bet debited {FAUCET - bal} times, expected exactly 1")
        # a live hand is phase player OR insurance (dealer upcard ace)
        self.assertIn(s["phase"], LIVE_PHASES,
                      f"round not live: phase={s['phase']}")


class SequentialDealTests(ServerCase):
    # own server: the storm class leaves a live hand on its server, which
    # would 400 this test's first deal.
    PORT = 22143

    def test_sequential_deal_replay_while_hand_live(self):
        tok = self.new_guest()
        api(self.base, "/api/faucet", {}, guest_token=tok)
        st, _ = api(self.base, "/api/deal", {"bet": 100, "currency": "play"},
                    guest_token=tok)
        self.assertEqual(st, 200)
        st2, body2 = api(self.base, "/api/deal",
                         {"bet": 100, "currency": "play"}, guest_token=tok)
        self.assertGreaterEqual(st2, 400,
                                f"replayed deal accepted while live: {body2}")
        bal, s = self.play_bal(tok)
        self.assertIn(s["phase"], LIVE_PHASES)
        self.assertEqual(bal, FAUCET - 100,
                         f"replayed deal debited twice: {bal}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
