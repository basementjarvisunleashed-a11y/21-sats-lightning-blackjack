"""Regression checks for frontend issues #26-#29 and presentation #11."""
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


class FrontendIssues(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lobby = read("lobby.html")
        cls.table = read("index.html")

    def test_26_semantic_design_tokens_once(self):
        self.assertEqual(self.lobby.count(":root{--ink:"), 1)
        for token in ("--ink", "--gold", "--felt", "--panel", "--line",
                      "--danger", "--radius-md", "--space-md",
                      "--shadow-card"):
            self.assertIn(token + ":", self.lobby)
            self.assertIn("var(" + token + ")", self.lobby)

    def test_27_table_announcements_and_focus(self):
        for marker in ('id="srAnnounce"', 'aria-live="polite"',
                       "announceState", "lastAnnouncement",
                       "pendingFocusKey", "data-focus-key=\"hit\"",
                       "prefers-reduced-motion", ":focus-visible"):
            self.assertIn(marker, self.table)
        self.assertLess(self.table.index("HIT</button>"),
                        self.table.index("STAND</button>"))
        self.assertLess(self.table.index("STAND</button>"),
                        self.table.index("DOUBLE</button>"))

    def test_28_heatmap_narrow_scroll(self):
        for marker in ('class="heat-scroll"', 'tabindex="0"',
                       "Scroll sideways inside the heat map",
                       'scope="col"', 'scope="row"',
                       "heatEl.scrollLeft=heatScroll",
                       "position:sticky"):
            self.assertIn(marker, self.lobby)

    def test_29_lobby_table_states(self):
        for marker in ("Loading tables", "No tables yet",
                       "Tables could not be loaded", "lastGoodTables",
                       "tableRetry", "/api/registry/games",
                       "Real-sats actions stay disabled"):
            self.assertIn(marker, self.lobby)

    def test_11_valid_document_tail(self):
        self.assertEqual(self.lobby.count("</body>"), 1)
        self.assertEqual(self.lobby.count("</html>"), 1)
        self.assertTrue(self.lobby.rstrip().endswith("</html>"))


if __name__ == "__main__":
    unittest.main()
