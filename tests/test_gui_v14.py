#!/usr/bin/env python3
"""v14 GUI-100 tests: registry, arcade layer markers, docs, bugfix carried."""
import pathlib, re, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
class TestV14(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = (ROOT/"server.py").read_text()
        cls.pages = {n:(ROOT/n).read_text() for n in
                     ["index.html","lobby.html","website/index.html"]}
    def test_version18(self):
        self.assertIn("VERSION = 18", self.server)
    def test_exactly_100_gui_entries_unique(self):
        ids = re.findall(r'"(gui14_\d{3}_[a-z0-9_]+)"', self.server)
        self.assertEqual(len(ids), 100); self.assertEqual(len(set(ids)), 100)
    def test_rebuild_beta_pages(self):
        for name in ["index.html","lobby.html"]:
            html=self.pages[name]
            for marker in ["v18.0","prefers-reduced-motion","sats"]:
                self.assertIn(marker, html, f"{name} missing {marker}")
        self.assertIn("BLACKJACK", self.pages["index.html"])
        self.assertIn("PLAY SOLO", self.pages["lobby.html"])
    def test_sound_muted_default(self):
        self.assertIn("soundOn", self.pages["index.html"])
    def test_bugfix_carried(self):
        self.assertIn("def player_stats", self.server)
        self.assertIn("_enforce_turn_deadline", self.server)
    def test_docs(self):
        gui = (ROOT/"docs/GUI-100.md").read_text()
        self.assertEqual(len(re.findall(r"gui14_\d{3}_", gui)), 100)
        disc = (ROOT/"DISCUSSIONS.md").read_text()
        for s in ["Announcements","Q&A","Ideas","Show and tell","v14 is live"]:
            self.assertIn(s, disc)
        self.assertIn("GUI-100.md", (ROOT/"README.md").read_text())
        self.assertIn("v14.0.0", (ROOT/"CHANGELOG.md").read_text())
if __name__ == "__main__":
    unittest.main()
