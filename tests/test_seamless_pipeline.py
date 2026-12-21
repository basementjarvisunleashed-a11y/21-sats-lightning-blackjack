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
