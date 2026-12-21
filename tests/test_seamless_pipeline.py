"""Seamless pipeline tool: laptop->GitHub->website->Genesis one check."""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import seamless_pipeline as sp  # noqa: E402

REPO = os.path.join(os.path.dirname(__file__), "..")


def make_repo(root, section="seamless-pipeline", law=True):
    os.makedirs(os.path.join(root, "website"))
    html = (f'<section id="{section}">x</section>'
            + ("Only way real sats run: node + LND. " if law else "")
            + "@basementjarvisu")
    with open(os.path.join(root, "website", "index.html"), "w") as fh:
        fh.write(html)
    with open(os.path.join(root, "gui.html"), "wb") as fh:
        fh.write(b"<html>gui</html>\n")


def make_sandbox(root, state="ready_for_handover", gui=b"<html>new</html>\n"):
    sub = os.path.join(root, "21-sats-lightning-blackjack-main")
    os.makedirs(sub)
    with open(os.path.join(sub, "gui.html"), "wb") as fh:
        fh.write(gui)
    status = {"schema": "unsloth-status-file/1",
              "project": "21 Sats (frontend)",
              "model": "Qwen4-35B-A3B-GGUF", "state": state,
              "task": "pass", "summary": "did things", "next": "ship",
              "blocked_reason": "stuck" if state == "blocked" else "",
              "files": ["21-sats-lightning-blackjack-main/gui.html"],
              "updated_utc": "2999-01-01T00:00:00+00:00"}
    with open(os.path.join(root, "STATUS.json"), "w") as fh:
        json.dump(status, fh)


class SeamlessPipelineTests(unittest.TestCase):
    def test_website_anchor_law_footer(self):
        with tempfile.TemporaryDirectory() as d:
            make_repo(d)
            self.assertTrue(sp.check_website(d, "seamless-pipeline")["ok"])
            bad = sp.check_website(d, "nope")
            self.assertFalse(bad["ok"])
            self.assertIn("anchor", bad["problems"][0])

    def test_website_missing_law_fails(self):
        with tempfile.TemporaryDirectory() as d:
            make_repo(d, law=False)
            self.assertFalse(sp.check_website(d, "seamless-pipeline")["ok"])

    def test_sync_decision_and_actions(self):
        with tempfile.TemporaryDirectory() as repo, \
                tempfile.TemporaryDirectory() as box:
            make_repo(repo)
            make_sandbox(box)
            r = sp.build_report(repo, box, section="seamless-pipeline")
            self.assertEqual(r["decision"], "SYNC")
            joined = " ".join(r["next_actions"])
            self.assertIn("reconcile", joined)
            self.assertIn("Discussions", joined)
            self.assertIn("Genesis", joined)
            self.assertIn("LOCKED", r["real_sats"])

    def test_working_is_watch_never_sync(self):
        with tempfile.TemporaryDirectory() as repo, \
                tempfile.TemporaryDirectory() as box:
            make_repo(repo)
            make_sandbox(box, state="working")
            r = sp.build_report(repo, box)
            self.assertEqual(r["decision"], "WATCH")

    def test_blocked_surfaces(self):
        with tempfile.TemporaryDirectory() as repo, \
                tempfile.TemporaryDirectory() as box:
            make_repo(repo)
            make_sandbox(box, state="blocked")
            r = sp.build_report(repo, box)
            self.assertEqual(r["decision"], "BLOCKED")

    def test_genesis_hash_crlf_normalized(self):
        with tempfile.TemporaryDirectory() as repo, \
                tempfile.TemporaryDirectory() as gen:
            make_repo(repo)
            deployed = os.path.join(gen, "gui.html")
            with open(deployed, "wb") as fh:
                fh.write(b"<html>gui</html>\r\n")  # Windows copy
            self.assertTrue(sp.check_genesis(repo, deployed)["ok"])
            with open(deployed, "wb") as fh:
                fh.write(b"<html>stale</html>\n")
            self.assertFalse(sp.check_genesis(repo, deployed)["ok"])

    def test_secret_scan_narrow(self):
        with tempfile.TemporaryDirectory() as d:
            ok = os.path.join(d, "ok.md")
            with open(ok, "w") as fh:
                fh.write("seed/password typed by operator at prompt only")
            self.assertEqual(sp.secret_scan([ok]), [])
            bad = os.path.join(d, "bad.md")
            with open(bad, "w") as fh:
                fh.write("nsec1" + "q" * 40)
            self.assertTrue(sp.secret_scan([bad]))

    def test_checklist_all_surfaces(self):
        text = sp.publish_checklist(99, "Thing", "thing-section")
        for surface in ("Discussions", "Wiki", "Board", "Pages",
                        "Genesis", "LOCKED"):
            self.assertIn(surface, text)

    def test_real_repo_website_surface(self):
        # The shipped website must carry the law + footer today; the
        # seamless-pipeline anchor lands with this same change.
        r = sp.check_website(REPO, "seamless-pipeline")
        self.assertTrue(r["ok"], r["problems"])


if __name__ == "__main__":
    unittest.main()


class MirrorStalePlanTests(unittest.TestCase):
    """v2: mirror both STATUS, stale-working, auto-handshake plan."""

    def _box(self, root, root_status, copy_status):
        sub = os.path.join(root, "21-sats-lightning-blackjack-main")
        os.makedirs(sub)
        with open(os.path.join(sub, "gui.html"), "wb") as fh:
            fh.write(b"<html>new</html>\n")
        if root_status is not None:
            with open(os.path.join(root, "STATUS.json"), "w") as fh:
                json.dump(root_status, fh)
        if copy_status is not None:
            with open(os.path.join(sub, "STATUS.json"), "w") as fh:
                json.dump(copy_status, fh)

    def _st(self, state, updated):
        return {"schema": "unsloth-status-file/1",
                "project": "21 Sats (frontend)",
                "model": "Qwen4-35B-A3B-GGUF", "state": state,
                "task": "audit", "summary": "s", "next": "n",
                "blocked_reason": "", "files": [],
                "updated_utc": updated}

    def test_mirror_identical_ok(self):
        from datetime import datetime, timezone
        now = datetime(2026, 12, 21, 17, 0, tzinfo=timezone.utc)
        st = self._st("working", "2026-12-21T16:30:00Z")
        with tempfile.TemporaryDirectory() as box:
            self._box(box, st, dict(st))
            m = sp.mirror_status(box, now=now)
            self.assertTrue(m["identical"])
            self.assertEqual(m["problems"], [])
            self.assertFalse(sp.stale_verdict(m)[0])

    def test_mirror_diverged_newest_wins(self):
        from datetime import datetime, timezone
        now = datetime(2026, 12, 21, 17, 0, tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as box:
            self._box(box, self._st("idle", "2026-12-21T02:05:40Z"),
                      self._st("working", "2026-12-21T02:24:19Z"))
            m = sp.mirror_status(box, now=now)
            self.assertFalse(m["identical"])
            self.assertEqual(m["newest_source"], "repo-copy")
            self.assertEqual(m["effective_state"], "working")
            self.assertTrue(any("diverged" in p for p in m["problems"]))

    def test_stale_working_12h_surfaces(self):
        # The 2026-12-21 audit: working checkpoint 12.5h old.
        from datetime import datetime, timezone
        now = datetime(2026, 12, 21, 14, 57, tzinfo=timezone.utc)
        st = self._st("working", "2026-12-21T02:24:19Z")
        with tempfile.TemporaryDirectory() as box, \
                tempfile.TemporaryDirectory() as repo:
            make_repo(repo)
            self._box(box, st, dict(st))
            m = sp.mirror_status(box, now=now)
            stale, reasons = sp.stale_verdict(m)
            self.assertTrue(stale)
            self.assertIn("12.5h", reasons[0])
            r = sp.build_report(repo, box, now=now)
            self.assertEqual(r["decision"], "STALE")
            self.assertTrue(r["stale"])

    def test_idle_never_stale(self):
        m = {"age_hours": 100.0, "effective_state": "idle"}
        self.assertFalse(sp.stale_verdict(m)[0])

    def test_future_timestamp_flagged(self):
        from datetime import datetime, timezone
        now = datetime(2026, 12, 21, 17, 0, tzinfo=timezone.utc)
        st = self._st("working", "2026-12-22T17:00:00Z")
        with tempfile.TemporaryDirectory() as box:
            self._box(box, st, dict(st))
            m = sp.mirror_status(box, now=now)
            self.assertTrue(any("future" in p for p in m["problems"]))

    def test_plan_green_pr_only_approval_gate(self):
        plan = sp.handshake_plan(
            "WATCH", prs=[{"number": 107, "checks": "green",
                           "mergeable": True}])
        self.assertTrue(any("merge" in s for s in plan["steps"]))
        self.assertEqual(plan["human_gates"],
                         ["PR #107 merge: github approval card"])

    def test_plan_conflict_reconcile_pending_wait(self):
        plan = sp.handshake_plan("WATCH", prs=[
            {"number": 90, "checks": "green", "mergeable": False},
            {"number": 108, "checks": "pending", "mergeable": True},
            {"number": 109, "checks": "failing", "mergeable": True}])
        joined = " ".join(plan["steps"])
        self.assertIn("reconcile", joined)
        self.assertIn("wait", joined)
        self.assertIn("never merge red", joined)
        self.assertEqual(plan["human_gates"], [])

    def test_plan_blocked_is_human_gate(self):
        plan = sp.handshake_plan("BLOCKED")
        self.assertTrue(plan["human_gates"])
        self.assertIn("seeds/passwords at HgX keyboard",
                      plan["only_human_gates"])
