"""Regression checks for the local Unsloth frontend build (gui.html).

The GUI surface was built locally on the operator laptop
(21-sats-gui/gui.html, auth-fixed copy in the repo folder) and pushed
2026-12-19. It is additive: /gui + /gui.html, same /api/* contract and
HttpOnly-cookie auth as /blackjack. Real sats stay gated by the
dealer Bitcoin node + LND only-way rule.
"""
import os
import pathlib
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


class GuiSurface(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gui = read("gui.html")
        cls.server = read("server.py")

    def test_route_wired(self):
        self.assertIn("STATIC_GUI", self.server)
        self.assertIn('path in ("/gui", "/gui.html")', self.server)

    def test_cookie_auth_no_token_storage(self):
        # Auth tokens live in HttpOnly cookies, never web storage.
        self.assertIn('credentials: "same-origin"', self.gui)
        self.assertNotIn("sessionStorage.setItem(\"21sats_session\"", self.gui)  # table code only, never auth
        self.assertNotIn("localStorage.setItem", self.gui)
        self.assertNotIn('"Bearer "', self.gui)

    def test_only_way_real_sats_language(self):
        self.assertIn("Only way real sats run: dealer runs a Bitcoin "
                      "node (Core RPC verified) + LND (direct REST "
                      "verified) locally. Absolutely no exceptions.",
                      self.gui)
        self.assertIn("real_sats_allowed", self.gui)
        self.assertIn('$("curReal").disabled = !realAllowed', self.gui)

    def test_dynamic_html_escaped(self):
        self.assertIn("escapeHTML(String(c.rank))", self.gui)
        self.assertIn("escapeHTML(String(h.result))", self.gui)
        self.assertIn("escapeHTML(String(name))", self.gui)

    def test_wallet_tab(self):
        # Wallet tab (gui-wallet-tab increment, 2026-12-19): faucet,
        # ledger, withdraw wired; deposits honestly locked; exits open.
        for needle in ('data-tab="wallet"', 'id="paneWallet"',
                       '"/api/faucet"', '"/api/history"', '"/api/withdraw"',
                       "confirm: true", "never gated",
                       "deposits stay locked until the operator proof"):
            self.assertIn(needle, self.gui)

    def test_platform_standards(self):
        for needle in ('name="theme-color"', 'class="skip"',
                       'id="tableMain"', "prefers-contrast: more",
                       "forced-colors: active", "Responsible play",
                       "1-866-531-2600", "1-800-GAMBLER",
                       "More surfaces:", "/blackjack?solo=1"):
            self.assertIn(needle, self.gui)

    def test_demo_mode_labelled_fake(self):
        self.assertIn("DEMO MODE", self.gui)
        self.assertIn("fake sats", self.gui)

    def test_full_house_audit_fixes(self):
        # 2026-12-20 full-house audit M2/L1/L2/L3/L5 + M1 teardown
        for n in ('ArrowRight','ArrowLeft','history.replaceState','21sats_table_code','aria-keyshortcuts="h"'):
            self.assertIn(n,self.gui)
        site=pathlib.Path(ROOT,"website/index.html").read_text() if pathlib.Path(ROOT,"website/index.html").exists() else ""
        if site: self.assertIn("/gui",site)
        off=pathlib.Path(ROOT,"play-offline.html").read_text() if pathlib.Path(ROOT,"play-offline.html").exists() else ""
        if off: self.assertIn("free, offline (fake sats)",off)

    def test_link_contrast_no_browser_default(self):
        # Live-rendering proof 2026-12-20: responsible-play link measured
        # 1.5:1 (browser-default anchor on dark felt). Gold #e8b33c on
        # felt/panel backgrounds computes 5.97-9.14:1 (AA); hover ink higher.
        self.assertIn("a{color:var(--gold)}", self.gui)
        self.assertIn("a:hover{color:var(--ink)}", self.gui)

if __name__ == "__main__":
    unittest.main()
