"""Overnight audit B1 regression tests (branch overnight/backend-v1-20-2026-12-22).

Guards: cashu TOCTOU double-spend lock, unknown melt-quote clean error,
change-split/blank-output zip guard, and the exits-never-gated rule for
every withdraw path (withdraw, cashu_withdraw, fedimint_withdraw must
NEVER contain require_real_sats).
"""
import os, sys, threading, unittest, inspect, re

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server as sv


class CashuSpendLock(unittest.TestCase):
    def setUp(self):
        self.mint = sv.MockCashuMint()

    def _proofs(self, amount):
        return sv.cashu_parse_token(self.mint.issue_token(amount))["proofs"]

    def test_same_proof_concurrent_double_spend_rejected(self):
        # Two threads spend the SAME proofs simultaneously; exactly one
        # may win. Before the B1 fix both could pass the spent-check.
        proofs = self._proofs(1)  # single-denom so the race window is tight
        results = []

        def spend():
            try:
                self.mint._verify_and_spend([proofs[0]])
                results.append("ok")
            except ValueError:
                results.append("rejected")

        for _ in range(20):  # repeated trials; one winner expected overall
            self.mint.spent.clear()
            results = []
            t1 = threading.Thread(target=spend)
            t2 = threading.Thread(target=spend)
            t1.start(); t2.start(); t1.join(); t2.join()
            self.assertEqual(results.count("ok"), 1,
                             "TOCTOU: proof spent by both threads: %r" % results)

    def test_failed_verification_rolls_back_claim(self):
        # A rejected proof must not stay marked spent (no permanent lock).
        proofs = self._proofs(1)
        bad = dict(proofs[0]); bad["C"] = "02" + "00" * 31
        with self.assertRaises(ValueError):
            self.mint._verify_and_spend([proofs[0], bad])
        self.assertNotIn(proofs[0]["secret"], self.mint.spent)

    def test_unknown_melt_quote_clean_valueerror(self):
        with self.assertRaises(ValueError):
            self.mint.handle("POST", "/v1/melt/bolt11", {"quote": "nope", "inputs": []})

    def test_change_split_blank_mismatch_raises(self):
        # zip() used to truncate silently; must raise instead.
        amount = 100
        proofs = self._proofs(amount)
        quote = self.mint.handle("POST", "/v1/melt/quote/bolt11",
                                 {"request": "lnbc100n1mock"})["quote"]
        # supply ZERO blank outputs -> change denoms cannot be signed
        with self.assertRaises(ValueError):
            self.mint.handle("POST", "/v1/melt/bolt11",
                             {"quote": quote, "inputs": proofs, "outputs": []})


class ExitsNeverGated(unittest.TestCase):
    """LAW: exits are NEVER gated. withdraw/cashu_withdraw/fedimint_withdraw
    must not call require_real_sats. If this test fails, an exit gate was
    added - revert it, do not update the test."""
    def test_withdraw_paths_have_no_real_sats_gate(self):
        for name in ("withdraw", "cashu_withdraw", "fedimint_withdraw"):
            fn = getattr(sv, name)
            body = inspect.getsource(fn)
            # Strip comments/docstrings first: a comment MENTIONING
            # require_real_sats (e.g. "Exits are never gated (require_real_sats
            # docstring)") is not a gate - only an actual CALL is.
            code = re.sub(r"#[^\n]*", "", body)
            code = re.sub(r'""".*?"""', "", code, flags=re.S)
            code = re.sub(r"'''[^']*'''", "", code, flags=re.S)
            self.assertNotRegex(code, r"require_real_sats\s*\(",
                                "%s() must never be gated by a require_real_sats call" % name)


if __name__ == "__main__":
    unittest.main()
