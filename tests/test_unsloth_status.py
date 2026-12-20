"""Unsloth 24/7 status profile: state machine + sync decision gates."""
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import unsloth_status as s  # noqa: E402

NOW = datetime(2026, 12, 19, 22, 0, tzinfo=timezone.utc)


def write(root, rel, data):
    full = os.path.join(root, *rel.split("/"))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    mode = "wb" if isinstance(data, bytes) else "w"
    with open(full, mode) as fh:
        fh.write(data)


def status(state, age_hours=0, **extra):
    base = {"schema": s.STATUS_SCHEMA, "project": "21 Sats (frontend)",
            "model": "Qwen4-35B-A3B-GGUF", "state": state,
            "task": "wallet tab", "summary": "did the thing",
            "next": "Jarvis: handshake PR", "blocked_reason": "",
            "files": ["21-sats-lightning-blackjack-main/gui.html"],
            "updated_utc": (NOW - timedelta(hours=age_hours)).isoformat()}
    base.update(extra)
    return base


class StatusTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        write(self.root, "21-sats-lightning-blackjack-main/gui.html",
              b"<html>gui v2</html>\n")
        write(self.root, "PR-description-x.md", b"# pr\n")
        self.main_gui = os.path.join(self.root, "main-gui.html")
        write(self.root, "main-gui.html", b"<html>gui v1</html>\n")

    def tearDown(self):
        self.tmp.cleanup()

    def profile(self, st=None, last=None):
        if st is not None:
            write(self.root, "STATUS.json", json.dumps(st))
        return s.build_profile(self.root, last, self.main_gui, now=NOW)

    def test_template_is_valid_shape(self):
        self.assertEqual(s.validate_status(
            {**s.TEMPLATE, "state": "working"}), [])

    def test_secret_keys_refused(self):
        problems = s.validate_status(status("working", api_token="x"))
        self.assertTrue(any("secret" in p for p in problems))

    def test_blocked_requires_reason(self):
        self.assertTrue(s.validate_status(status("blocked")))
        self.assertEqual(s.validate_status(
            status("blocked", blocked_reason="GPU OOM")), [])

    def test_no_status_file_is_watch_never_sync(self):
        p = self.profile()
        self.assertEqual(p["state"], "working")
        self.assertEqual(p["decision"], "WATCH")

    def test_working_is_watch_ready_is_sync(self):
        self.assertEqual(self.profile(status("working"))["decision"], "WATCH")
        p = self.profile(status("ready_for_handover"))
        self.assertEqual(p["decision"], "SYNC")
        self.assertTrue(p["gui_changed_vs_main"])

    def test_ready_but_gui_equals_main_is_no_change(self):
        write(self.root, "21-sats-lightning-blackjack-main/gui.html",
              b"<html>gui v1</html>\r\n")  # CRLF twin of main
        p = self.profile(status("ready_for_handover"))
        self.assertFalse(p["gui_changed_vs_main"])
        self.assertEqual(p["decision"], "NO-CHANGE")

    def test_no_change_vs_last_synced_is_silent(self):
        p1 = self.profile(status("ready_for_handover"))
        p2 = self.profile(status("ready_for_handover"), last=p1)
        self.assertEqual(p2["decision"], "NO-CHANGE")
        self.assertEqual(p2["diff_vs_last"],
                         {"added": [], "changed": [], "removed": []})

    def test_blocked_and_stale_surface(self):
        p = self.profile(status("blocked", blocked_reason="model crashed"))
        self.assertEqual(p["decision"], "BLOCKED")
        p = self.profile(status("ready_for_handover", age_hours=48))
        self.assertEqual(p["decision"], "STALE")

    def test_diff_reports_changed_gui(self):
        p1 = self.profile(status("ready_for_handover"))
        write(self.root, "21-sats-lightning-blackjack-main/gui.html",
              b"<html>gui v3</html>\n")
        p2 = self.profile(status("ready_for_handover"), last=p1)
        self.assertEqual(p2["decision"], "SYNC")
        self.assertIn("21-sats-lightning-blackjack-main/gui.html",
                      p2["diff_vs_last"]["changed"])


if __name__ == "__main__":
    unittest.main()
