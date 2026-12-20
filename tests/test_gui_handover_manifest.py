"""Unsloth GUI handshake manifest: hash trigger, no-regression gate."""
import hashlib
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import gui_handover_manifest as m  # noqa: E402


def write(root, rel, data):
    full = os.path.join(root, *rel.split("/"))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "wb") as fh:
        fh.write(data)


class ManifestTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        write(self.root, "21-sats-lightning-blackjack-main/gui.html",
              b"<html>gui</html>\r\n")
        write(self.root, "21-sats-lightning-blackjack-main/server.py", b"# s\n")
        write(self.root, "PR-description-gui-features.md", b"# pr\n")
        write(self.root, "noise.txt", b"ignore me")

    def tearDown(self):
        self.tmp.cleanup()

    def test_build_includes_only_handover_files(self):
        man = m.build_manifest(self.root)
        paths = [f["path"] for f in man["files"]]
        self.assertEqual(len(paths), 3)
        self.assertNotIn("noise.txt", paths)
        self.assertEqual(man["schema"], m.SCHEMA)
        self.assertTrue(man["manifest_hash"])

    def test_crlf_normalized_hash_matches_repo_copy(self):
        man = m.build_manifest(self.root)
        gui = [f for f in man["files"] if f["path"].endswith("gui.html")][0]
        repo_sha = hashlib.sha256(b"<html>gui</html>\n").hexdigest()
        self.assertEqual(gui["sha256_normalized"], repo_sha)
        self.assertNotEqual(gui["sha256"], repo_sha)
        self.assertFalse(m.gui_changed_vs_main(man, repo_sha))
        self.assertTrue(m.gui_changed_vs_main(man, "0" * 64))

    def test_trigger_only_on_hash_change(self):
        man1 = m.build_manifest(self.root)
        self.assertTrue(m.check_trigger(man1, None))
        self.assertFalse(m.check_trigger(man1, man1))
        write(self.root, "21-sats-lightning-blackjack-main/gui.html",
              b"<html>gui v2</html>\n")
        man2 = m.build_manifest(self.root)
        self.assertTrue(m.check_trigger(man2, man1))

    def test_verify_detects_tamper_and_missing(self):
        man = m.build_manifest(self.root)
        self.assertEqual(m.verify(self.root, man), [])
        write(self.root, "PR-description-gui-features.md", b"# changed\n")
        problems = m.verify(self.root, man)
        self.assertTrue(any("hash mismatch" in p for p in problems))


if __name__ == "__main__":
    unittest.main()
