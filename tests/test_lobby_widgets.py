"""v14.1 simple lobby + widgets: plain words, labeled buttons, persisted layout."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import server  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def lobby():
    for path in (os.path.join(ROOT, "lobby.html"),
                 os.path.join(ROOT, "..", "lobby.html")):
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                return f.read()
    raise AssertionError("lobby.html not found")


class LobbyWidgets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = lobby()

    def test_simple_front_door(self):
        for marker in ("PLAY SOLO", "PLAY AT THE TABLE", "Your next step",
                       "First time here?", "All games", "simple-hero"):
            self.assertIn(marker, self.html)

    def test_all_twelve_widgets(self):
        for wid in ("identity", "wallet", "node", "hiscore", "tables",
                    "catalog", "proof", "vip", "responsible", "relays",
                    "invite", "settings"):
            self.assertIn("id:'%s'" % wid, self.html, wid)

    def test_widget_controls_labeled_and_persisted(self):
        for marker in ("Customize this page", "Drag to move", "Move up",
                       "Move down", "Hide this card", "Show details",
                       "Hide details", "Reset layout to default",
                       "hgx_lobby_widgets_v1", "hidden-tray"):
            self.assertIn(marker, self.html)

    def test_plain_words_no_mystery(self):
        for marker in ("Who you are", "Your money", "The Bitcoin computer",
                       "High scores", "Tables you can join", "Fair-play proof",
                       "Stay in control", "Have an invite?"):
            self.assertIn(marker, self.html)

    def test_steam_style_library(self):
        for marker in ("GAMES", "LOBBY", "COMMUNITY", "PROFILE",
                       "Favorites", "Search your games", "Last played",
                       "Play time", "Store Page", "Discussions", "Guides",
                       "Support", "Activity", "Friends who play", "Notes",
                       "Achievements", "steam-play", "hgx_fav_games",
                       "hgx_notes"):
            self.assertIn(marker, self.html, marker)

    def test_championship_modes_and_player_bar(self):
        for marker in ("CLASSIC", "SIT-N-GO", "WORLD TOUR", "PLAY NOW",
                       "Private Table: CREATE", "FIND MATCH",
                       "Weekly rankings", "Missions", "NEXT SATS IN",
                       "Get free play sats", "player-bar", "Bets 21"):
            self.assertIn(marker, self.html, marker)
        self.assertNotIn("gems shop", self.html.lower())

    def test_registry_grew_and_unique(self):
        ids = [f[0] for f in server.FEATURE_REGISTRY]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertGreaterEqual(len(ids), 286)
        self.assertIn("lobby_widget_grid", ids)
        self.assertEqual(server.VERSION, 14)  # 14.1 keeps int health version


if __name__ == "__main__":
    unittest.main()
