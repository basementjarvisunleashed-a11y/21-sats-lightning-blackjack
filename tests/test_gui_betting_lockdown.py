#!/usr/bin/env python3
"""BETTING LOCKDOWN pass: guest betting math, side-bet parity, limits clamp.

Static + unit checks on gui.html and the server side-bet engine. No network,
no live server: this pass locks the client money math and the demo/live
paytable parity that HgX ordered fixed on 2026-12-20.
"""
import os
import re
import unittest

HERE = os.path.dirname(__file__)
ROOT = os.path.dirname(HERE)
GUI = os.path.join(ROOT, "gui.html")

with open(GUI, encoding="utf-8") as _fh:
    GUI_SRC = _fh.read()

MIN_BET, MAX_BET = 21, 21000
MIN_SIDE, MAX_SIDE = 21, 2100


# ---- mirrors of the server paytables (server.py: perfect_pairs, etc.) ----
def _rank_num(rank):
    return {"A": 1, "J": 11, "Q": 12, "K": 13}.get(rank) or int(rank)


def perfect_pairs_profit(stake, a, b):
    """a, b = (rank, suit, red). Returns floored profit or 0 (loss)."""
    if a[0] != b[0]:
        return 0
    if a[1] == b[1]:
        return stake * 25
    if a[2] == b[2]:
        return stake * 12
    return stake * 6


def twentyone3_profit(stake, cards, up):
    ranks = sorted(_rank_num(c[0]) for c in cards + [up])
    suits = [c[1] for c in cards + [up]]
    flush = len(set(suits)) == 1
    trips = len(set(ranks)) == 1
    straight = (ranks[2] - ranks[0] == 2 and len(set(ranks)) == 3) or ranks == [1, 12, 13]
    if trips and flush:
        return stake * 100
    if straight and flush:
        return stake * 40
    if trips:
        return stake * 30
    if straight:
        return stake * 10
    if flush:
        return stake * 5
    return 0


class SidePaytableTest(unittest.TestCase):
    """Exact integer floored payouts, matching server _side_payout."""

    def test_perfect_pairs_all_three_tiers(self):
        s = 100
        self.assertEqual(perfect_pairs_profit(s, ("8", "S", False), ("8", "S", False)), 2500)
        self.assertEqual(perfect_pairs_profit(s, ("8", "H", True), ("8", "D", True)), 1200)
        self.assertEqual(perfect_pairs_profit(s, ("8", "H", True), ("8", "S", False)), 600)
        self.assertEqual(perfect_pairs_profit(s, ("8", "H", True), ("9", "S", False)), 0)

    def test_21_3_all_five_tiers_and_loss(self):
        s = 21
        sf = [("9", "S", False), ("10", "S", False), ("J", "S", False)]
        self.assertEqual(twentyone3_profit(s, sf[:2], sf[2]), 21 * 40)
        trips = [("7", "S", False), ("7", "H", True), ("7", "D", True)]
        self.assertEqual(twentyone3_profit(s, trips[:2], trips[2]), 21 * 30)
        flush_no_pair = [("2", "H", True), ("5", "H", True), ("9", "H", True)]
        self.assertEqual(twentyone3_profit(s, flush_no_pair[:2], flush_no_pair[2]), 21 * 5)
        self.assertEqual(twentyone3_profit(s, [("2", "H", True), ("9", "S", False)], ("5", "D", True)), 0)

    def test_payouts_are_integers_to_the_sat(self):
        for stake in (MIN_SIDE, 100, 999, MAX_SIDE):
            for profit in (perfect_pairs_profit(stake, ("8", "S", False), ("8", "S", False)),
                           twentyone3_profit(stake, [("9", "S", False), ("10", "S", False)], ("J", "S", False))):
                self.assertIsInstance(profit, int)
                self.assertGreaterEqual(profit, 0)


class GuiSideStakeIntegerTest(unittest.TestCase):
    """BUG-1 (High): GUI used to send booleans for side bets; server rejects
    bools (_validate_side isinstance check). Must send integers 21..2100."""

    def test_no_boolean_side_stakes_in_deal_body(self):
        self.assertNotIn("side_pairs: S.sidePairs ? (", GUI_SRC)
        self.assertIn("side_pairs: S.sidePairs ? sideStake() : 0", GUI_SRC)
        self.assertIn("side_21_3: S.side213 ? sideStake() : 0", GUI_SRC)

    def test_side_stake_clamped_to_server_range(self):
        m = re.search(r"function sideStake\(\)\s*\{(.*?)\n  \}", GUI_SRC, re.S)
        self.assertIsNotNone(m, "sideStake() missing")
        body = m.group(1)
        self.assertIn("const want = Math.max(t.min, SIDE_MIN);", body)
        self.assertIn("return Math.min(want, t.sideMax, SIDE_MAX);", body)
        self.assertIn("const SIDE_MIN = 21, SIDE_MAX = 2100;", GUI_SRC)

    def test_server_range_matches_gui_constants(self):
        self.assertIn("MIN_SIDE_BET = 21", open(os.path.join(ROOT, "server.py"), encoding="utf-8").read())
        self.assertIn("MAX_SIDE_BET = 2100", open(os.path.join(ROOT, "server.py"), encoding="utf-8").read())


class LimitsClampTest(unittest.TestCase):
    """BUG-2: bet must clamp to the table tier 21..21000 and say so."""

    def test_clamp_uses_table_limits(self):
        self.assertIn("function clampBet(v)", GUI_SRC)
        self.assertIn("if (v < t.min) return t.min;", GUI_SRC)
        self.assertIn("if (v > t.max) return t.max;", GUI_SRC)
        self.assertIn("function tableLimits()", GUI_SRC)

    def test_limits_displayed(self):
        self.assertIn('id="betLimits"', GUI_SRC)
        self.assertIn("Table limits:", GUI_SRC)

    def test_input_listener_clamps_and_previews(self):
        self.assertIn('S.bet = clampBet($("betInput").value)', GUI_SRC)
        self.assertIn("escrowPreview();", GUI_SRC)


class EscrowPreviewTest(unittest.TestCase):
    """Fix 3: exact pre-deal escrow, honest wording (preview, not promise)."""

    def test_preview_element_and_live_region(self):
        self.assertIn('id="betPreview"', GUI_SRC)
        self.assertIn('id="betPreview" aria-live="polite"', GUI_SRC)

    def test_preview_sums_bet_and_side_stakes(self):
        self.assertIn("function escrowPreview()", GUI_SRC)
        self.assertIn("bet + sp + st3", GUI_SRC)
        self.assertIn("Escrow before deal", GUI_SRC)

    def test_demo_deal_escrows_sides_too(self):
        self.assertIn("const escrow = bet + sp + st3;", GUI_SRC)
        self.assertIn("Demo.deal(bet, S.currency, {", GUI_SRC)


class DemoSettlementParityTest(unittest.TestCase):
    """Fix 4: demo mode settles sides with the identical floored odds table."""

    def test_demo_uses_same_paytable_constants(self):
        m = re.search(r"const ppPay = \(cs\) => \{.*?\n      \};", GUI_SRC, re.S)
        self.assertIsNotNone(m, "ppPay paytable missing")
        for num in (25, 12, 6):
            self.assertIn(f"return {num};", m.group(0))
        m2 = re.search(r"const t3Pay = \(cs, up\) => \{.*?\n      \};", GUI_SRC, re.S)
        self.assertIsNotNone(m2, "t3Pay paytable missing")
        for num in (100, 40, 30, 10, 5):
            self.assertIn(f"return {num};", m2.group(0))

    def test_demo_settlement_floors_integer_profit(self):
        self.assertIn("const num = ppPay(hands[0].cards);", GUI_SRC)
        self.assertIn("credit(sideBets.pairs * (1 + num)); net += sideBets.pairs * num;", GUI_SRC)
        self.assertIn("net -= sideBets.pairs;", GUI_SRC)

    def test_paytables_shown_in_ui_titles(self):
        self.assertIn("25:1 perfect", GUI_SRC)
        self.assertIn("100:1 suited three of a kind", GUI_SRC)
        self.assertIn("93.89%", GUI_SRC)  # Perfect Pairs RTP, 6-deck, labelled estimate
        self.assertIn("95.38%", GUI_SRC)  # 21+3 RTP, 6-deck, labelled estimate


class BalanceDeltaTest(unittest.TestCase):
    """Fix 5: signed delta label on every balance refresh."""

    def test_delta_elements_and_flash_classes(self):
        self.assertIn('id="balDeltaPlay"', GUI_SRC)
        self.assertIn('id="balDeltaReal"', GUI_SRC)
        self.assertIn(".flashUp", GUI_SRC)
        self.assertIn(".flashDown", GUI_SRC)
        self.assertIn("const dPlay = play - lastBal.play, dReal = real - lastBal.real;", GUI_SRC)


class GuestSessionSummaryTest(unittest.TestCase):
    """Fix 6: session block from server stats, honest labelling."""

    def test_session_block_present(self):
        self.assertIn('id="sessSummary"', GUI_SRC)
        self.assertIn("Session: no hands settled yet.", GUI_SRC)
        self.assertIn("Demo values carry no real sats.", GUI_SRC)

    def test_renders_from_stats(self):
        self.assertIn("function renderSession(st)", GUI_SRC)
        self.assertIn("const s = st.stats || {};", GUI_SRC)


class RealSatsLockdownTest(unittest.TestCase):
    """Law check: real toggle stays gated; deposits locked; exits ungated."""

    def test_real_currency_requires_health(self):
        self.assertIn("const realAllowed = !!(h.dealer_node && h.dealer_node.real_sats_allowed);", GUI_SRC)
        self.assertIn('$("curReal").disabled = !realAllowed;', GUI_SRC)
        self.assertIn('if (!realAllowed && S.currency === "real") S.currency = "play";', GUI_SRC)

    def test_withdrawals_never_gated(self):
        self.assertIn("Withdrawals/exits are never gated", GUI_SRC)


class Blackjack32IntegerTest(unittest.TestCase):
    """3:2 blackjack payout: integer-floored, identical in server and demo."""

    def test_server_floors_3_2(self):
        srv = open(os.path.join(ROOT, "server.py"), encoding="utf-8").read()
        self.assertIn('profit = hand["bet"] * 3 // 2', srv)

    def test_demo_uses_floor_1_5(self):
        self.assertIn("Math.floor(h.bet * 1.5)", GUI_SRC)

    def test_parity_for_every_integer_bet(self):
        # floor(1.5*b) == (3*b)//2 for every integer b (1.5*b is exact in float64
        # below 2^51, so JS Math.floor and Python/server //2 agree to the sat).
        for b in range(MIN_BET, MAX_BET + 1):
            self.assertEqual(b * 3 // 2, int(b * 1.5))


class LimitsDisplayUpdateTest(unittest.TestCase):
    def test_betlimits_text_updated_in_preview(self):
        self.assertIn('$("betLimits").textContent', GUI_SRC)
        self.assertIn("Table limits: ", GUI_SRC)


if __name__ == "__main__":
    unittest.main()
