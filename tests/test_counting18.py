import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import counting18 as c


def test_fresh_shoe_exact():
    p = c.predict_next([], 6)
    assert abs(p["p_ten"] - 96 / 312) < 1e-6
    assert abs(sum(p["by_rank"].values()) - 1) < 1e-5
    assert abs(sum(p["by_class"].values()) - 1) < 1e-5
    ins = c.insurance([], 6)
    assert abs(ins["ev_per_unit_insurance_bet"] - (3 * 96 / 312 - 1)) < 1e-6
    assert ins["take"] is False


def test_counts_four_systems():
    out = c.counts("2s,3h,4d,5c,6s,10h,As", 6)
    assert out["hilo"]["running_count"] == 3
    assert out["ko"]["running_count"] == 3
    assert out["ko"]["initial_running_count"] == -20
    assert out["ko"]["ko_count"] == -17
    assert out["omega2"]["running_count"] == 6
    assert out["omega2"]["aces_seen"] == 1
    assert out["wong"]["running_count"] == 3.0
    # balanced systems sum to zero over a full deck
    deck = [r + s for r in c.RANKS for s in c.SUITS]
    full = c.counts(deck, 1)
    assert full["hilo"]["running_count"] == 0
    assert full["omega2"]["running_count"] == 0
    assert full["wong"]["running_count"] == 0
    assert full["ko"]["running_count"] == 4  # unbalanced by design


def test_rich_shoe_shifts_odds():
    seen = [r + s for r in "23456" for s in "shdc"] * 2  # 40 low cards gone
    assert c.counts(seen, 6)["hilo"]["true_count"] > 7
    assert c.predict_next(seen, 6)["p_ten"] > 0.35
    assert c.insurance(seen, 6)["take"] is True


def test_dealer_distribution_exact():
    d = c.dealer_distribution(["6s"], 6, "6")
    assert abs(d["bust_probability"] - 0.4228) < 0.001  # published value
    total = sum(d["distribution"].values()) + d["blackjack"]
    assert abs(total - 1) < 1e-5
    da = c.dealer_distribution(["As"], 6, "A")
    assert abs(da["blackjack"] - 96 / 311) < 1e-6


def test_ev_16_vs_10():
    out = c.ev(["10s", "6h", "10d"], 6, ("10", "6"), "10")
    assert out["best_action"] == "hit"  # fresh shoe, below deviation index
    assert out["ev_per_unit"]["hit"] > out["ev_per_unit"]["stand"]
    assert abs(out["p_bust_if_hit"] + out["p_improve_if_hit"] - 1) < 1e-5
    # 20 vs 6: stand, strongly positive
    out2 = c.ev(["10s", "Qh", "6d"], 6, ("10", "Q"), "6")
    assert out2["best_action"] == "stand"
    assert out2["ev_per_unit"]["stand"] > 0.6


def test_deviations_and_ramp():
    assert c.deviations(3, ("10", "6"), "10")["for_hand"]["advice"] == "stand"
    assert c.deviations(-2, ("10", "6"), "10")["for_hand"]["advice"] == "hit"
    assert c.bet_ramp(-1)["recommended_bet_sats"] == 21  # table min, neg edge
    rich = c.bet_ramp(4, bankroll_sats=210000)
    assert rich["estimated_edge"] > 0
    assert rich["recommended_bet_sats"] > 21
    assert rich["ramp_units"] == 8


def test_calibration_and_training():
    cal = c.calibrate([(0.9, 1), (0.1, 0), (0.5, 1), (0.5, 0)])
    assert cal["brier"] < cal["base_rate_brier"]
    assert cal["beats_base_rate"] is True
    self_cal = c.self_calibration(seed=21, draws=200)
    assert self_cal["n"] == 200 and 0 < self_cal["brier"] < 0.25
    drill = c.train(seed=21, cards=12)
    assert len(drill["cards_dealt"]) == 12
    recount = c.counts(drill["cards_dealt"], 6)
    assert drill["answers"]["hilo_running"] == recount["hilo"]["running_count"]
    tape = c.shoe_history(drill["cards_dealt"], 6)["tape"]
    assert len(tape) == 12
    assert tape[-1]["hilo_running"] == recount["hilo"]["running_count"]


def test_analyze_one_call():
    seen = [r + s for r in "23456" for s in "shdc"] + ["10s", "6h", "10d"]
    out = c.analyze(seen, 6, ("10", "6"), "10")
    assert out["version"] == 18
    assert out["counts"]["hilo"]["true_count"] > 3
    assert "ev" in out and "dealer" in out and "bet_ramp" in out


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print(name, "ok")


def test_heatmap_live():
    h = c.heatmap("2s,3h,4d,5c,6s,10s,6h,10d", 6, ("10", "6"), "10")
    assert h["live"] is True
    cells = h["next_card"]["rank_suit_cells"]
    assert abs(sum(sum(r.values()) for r in cells.values()) - 1) < 1e-4
    grid = h["stand_ev_heatmap"]["ev"]
    assert grid["20"]["6"] > 0.6 and grid["16"]["10"] < -0.5
    assert 0.6 < h["hit_bust_probability"]["16"] < 0.65
    assert h["outcomes"]["rail_side"]["p_dealer_bust_vs_6"] > 0.4
    assert h["hand"]["best_action"] in ("hit", "stand", "double")


def test_blind_harness_independent_tags():
    # Issue #12: harness tag table is a second transcription; it must
    # agree with the engine for every system over a full deck.
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "blind", os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), "tools", "blind_test_v18_1.py"))
    blind = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(blind)
    for key in blind.SYSTEM_KEYS:
        assert blind.INDEPENDENT_TAGS[key] == c.SYSTEMS[key]["tags"], key
    rows = [(0.3, 1), (0.3, 0), (0.5, 1)]
    s = blind.score_binary(rows)
    assert s["n"] == 3 and 0 < s["brier"] < s["base_brier"] + 1
