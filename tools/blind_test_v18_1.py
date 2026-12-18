#!/usr/bin/env python3
"""v18.1 blind-test re-run (Issue #12) - larger holdout, honest calibration.

Protocol (fixed before looking at holdout results):
  * Calibration-fit seeds 5000-5059 (6 decks): fit each counting system's
    true-count -> P(next ten) linear map. These seeds are NOT scored.
  * Holdout seeds (never used in v18 development or fitting):
      6 decks: 10000-10199 (200 shoes), 2 decks: 11000-11099,
      1 deck: 12000-12099. Deal to 75% penetration.
  * At every draw, before the card falls, record: exact composition
    probabilities (ten/ace/low/rank/rank x suit), all seven systems'
    running/true counts (checked against an independent tag table below),
    and each system's fitted P(ten).
  * Score Brier + log loss vs a constant base-rate predictor, overall and
    by penetration bucket (0-25 / 25-50 / 50-75%).
  * Heatmap cells: rank x suit multiclass Brier/log loss; stand-EV grid
    sign/monotonicity checks at shoe checkpoints.
  * EV/Kelly vs shoe state: basic-strategy hand simulation (S17, DAS
    ignored/no splits, double allowed, BJ 3:2, no surrender/insurance)
    betting flat vs ramp vs half-Kelly by pre-hand Hi-Lo true count;
    realised edge by true-count bucket with shoe-cluster bootstrap CI.
    The Kelly edge model (-0.50% + 0.50%/TC) is an assumption being
    tested, not a fact being asserted.

Run:  python3 tools/blind_test_v18_1.py [--quick] > docs/COUNTING-BLIND-TEST-V18.1.json
"""
import json
import math
import random
import sys
from collections import defaultdict

sys.path.insert(0, ".")
import counting18 as c18

RANKS, SUITS, TEN = c18.RANKS, c18.SUITS, set(c18.TEN_RANKS)
SYSTEM_KEYS = ["hilo", "ko", "omega2", "hiopt2", "zen", "mentor", "wong"]

# Independent tag table (second transcription from published system
# definitions) - the seven-systems check compares engine vs this.
INDEPENDENT_TAGS = {
    "hilo":   dict(zip(RANKS, [1, 1, 1, 1, 1, 0, 0, 0, -1, -1, -1, -1, -1])),
    "ko":     dict(zip(RANKS, [1, 1, 1, 1, 1, 1, 0, 0, -1, -1, -1, -1, -1])),
    "omega2": dict(zip(RANKS, [1, 1, 2, 2, 2, 1, 0, -1, -2, -2, -2, -2, 0])),
    "hiopt2": dict(zip(RANKS, [1, 1, 2, 2, 1, 1, 0, 0, -2, -2, -2, -2, 0])),
    "zen":    dict(zip(RANKS, [1, 1, 2, 2, 2, 1, 0, 0, -2, -2, -2, -2, -1])),
    "mentor": dict(zip(RANKS, [1, 2, 2, 2, 2, 1, 0, -1, -2, -2, -2, -2, -1])),
    "wong":   dict(zip(RANKS, [.5, 1, 1, 1.5, 1, .5, 0, -.5, -1, -1, -1, -1, -1])),
}


def shoe(seed, decks):
    rng = random.Random(seed)
    cards = [(r, s) for r in RANKS for s in SUITS] * decks
    rng.shuffle(cards)
    return cards


def iter_states(seed, decks, penetration=0.75):
    """Yield (seen_list, next_card) at each draw to penetration."""
    cards = shoe(seed, decks)
    seen = []
    for card in cards[: int(len(cards) * penetration)]:
        yield seen, card
        seen = seen + [card[0] + card[1]]


def fit_system_maps():
    """Linear P(ten) = a + b*TC per system, fit on calibration seeds only."""
    xs = defaultdict(list)
    ys = []
    for seed in range(5000, 5060):
        for seen, (rank, _suit) in iter_states(seed, 6):
            cnt = c18.counts(seen, 6)
            for k in SYSTEM_KEYS:
                xs[k].append(cnt[k]["true_count"])
            ys.append(1 if rank in TEN else 0)
    maps = {}
    my = sum(ys) / len(ys)
    for k in SYSTEM_KEYS:
        mx = sum(xs[k]) / len(xs[k])
        cov = sum((x - mx) * (y - my) for x, y in zip(xs[k], ys))
        var = sum((x - mx) ** 2 for x in xs[k])
        b = cov / var if var else 0.0
        maps[k] = {"a": my - b * mx, "b": b, "fit_n": len(ys)}
    return maps


def score_binary(rows):
    """rows: [(p, y)] -> Brier/logloss vs in-sample base rate."""
    n = len(rows)
    base = sum(y for _, y in rows) / n
    eps = 1e-12
    return {
        "n": n, "base_rate": round(base, 5),
        "brier": round(sum((p - y) ** 2 for p, y in rows) / n, 6),
        "base_brier": round(sum((base - y) ** 2 for _, y in rows) / n, 6),
        "log_loss": round(-sum(y * math.log(max(p, eps)) +
                               (1 - y) * math.log(max(1 - p, eps))
                               for p, y in rows) / n, 6),
    }


def reliability(rows):
    out = []
    for lo in [i / 10 for i in range(10)]:
        sel = [(p, y) for p, y in rows if lo <= p < lo + 0.1]
        if sel:
            out.append({"bucket": "%.1f-%.1f" % (lo, lo + 0.1),
                        "n": len(sel),
                        "mean_predicted": round(sum(p for p, _ in sel) / len(sel), 4),
                        "observed": round(sum(y for _, y in sel) / len(sel), 4)})
    return out


def pen_bucket(seen_n, decks):
    pen = seen_n / (52 * decks)
    return "0-25%" if pen < 0.25 else "25-50%" if pen < 0.5 else "50-75%"


def run_holdout(maps, quick=False):
    configs = [(6, range(10000, 10020 if quick else 10200)),
               (2, range(11000, 11010 if quick else 11100)),
               (1, range(12000, 12010 if quick else 12100))]
    exact = {"ten": [], "ace": [], "low": []}
    exact_by_pen = defaultdict(list)
    exact_by_decks = defaultdict(list)
    system_rows = {k: [] for k in SYSTEM_KEYS}
    rank_brier = rank_ll = cell_brier = cell_ll = 0.0
    rank_base_brier = 0.0
    n_pred = 0
    tag_mismatches = 0
    shoe_wins = shoe_total = 0
    for decks, seeds in configs:
        for seed in seeds:
            shoe_rows, shoe_base = [], []
            for seen, (rank, suit) in iter_states(seed, decks):
                pred = c18.predict_next(seen, decks)
                cnt = c18.counts(seen, decks)
                # independent seven-system check
                for k in SYSTEM_KEYS:
                    rc = sum(INDEPENDENT_TAGS[k][c18.parse_card(c)[0]]
                             for c in seen)
                    if abs(rc - cnt[k]["running_count"]) > 1e-9:
                        tag_mismatches += 1
                    tc = cnt[k]["true_count"]
                    p = min(0.95, max(0.05, maps[k]["a"] + maps[k]["b"] * tc))
                    system_rows[k].append((p, 1 if rank in TEN else 0))
                y_ten = 1 if rank in TEN else 0
                exact["ten"].append((pred["p_ten"], y_ten))
                exact["ace"].append((pred["p_ace"], 1 if rank == "A" else 0))
                exact["low"].append((pred["by_class"]["low_2_6"],
                                     1 if rank in "23456" else 0))
                exact_by_pen[pen_bucket(len(seen), decks)].append(
                    (pred["p_ten"], y_ten))
                exact_by_decks[str(decks)].append((pred["p_ten"], y_ten))
                shoe_rows.append((pred["p_ten"], y_ten))
                # multiclass rank + rank x suit cell scoring
                for r in RANKS:
                    y = 1.0 if r == rank else 0.0
                    rank_brier += (pred["by_rank"][r] - y) ** 2
                    rank_base_brier += (1 / 13 - y) ** 2
                rank_ll += -math.log(max(pred["by_rank"][rank], 1e-12))
                rem = c18.remaining(seen, decks)
                total = rem["cards_left"]
                for r in RANKS:
                    for s in SUITS:
                        y = 1.0 if (r, s) == (rank, suit) else 0.0
                        cell_brier += (rem["cell_left"][(r, s)] / total - y) ** 2
                cell_ll += -math.log(max(rem["cell_left"][(rank, suit)] / total, 1e-12))
                n_pred += 1
            s = score_binary(shoe_rows)
            shoe_total += 1
            shoe_wins += 1 if s["brier"] < s["base_brier"] else 0
    return {
        "predictions": n_pred, "shoes": shoe_total,
        "exact_p_ten": score_binary(exact["ten"]),
        "exact_p_ten_reliability": reliability(exact["ten"]),
        "exact_p_ace": score_binary(exact["ace"]),
        "exact_p_low_2_6": score_binary(exact["low"]),
        "exact_p_ten_by_penetration": {k: score_binary(v) for k, v in
                                       sorted(exact_by_pen.items())},
        "exact_p_ten_by_decks": {k: score_binary(v) for k, v in
                                 sorted(exact_by_decks.items())},
        "shoes_exact_beats_base": "%d/%d" % (shoe_wins, shoe_total),
        "systems_fitted_p_ten": {k: score_binary(v)
                                 for k, v in system_rows.items()},
        "rank_multiclass": {"brier": round(rank_brier / n_pred, 6),
                            "base_brier": round(rank_base_brier / n_pred, 6),
                            "log_loss": round(rank_ll / n_pred, 6),
                            "base_log_loss": round(math.log(13), 6)},
        "heatmap_rank_suit_cells": {"brier": round(cell_brier / n_pred, 6),
                                    "log_loss": round(cell_ll / n_pred, 6),
                                    "base_log_loss": round(math.log(52), 6)},
        "seven_system_tag_mismatches": tag_mismatches,
    }


def heatmap_grid_checks():
    """Stand-EV grid sanity at 25/50/75% penetration scripted states."""
    checks = []
    for pen_cards in (78, 156, 234):  # 6 decks: 25/50/75%
        cards = shoe(777, 6)[:pen_cards]
        seen = [r + s for r, s in cards]
        hm = c18.heatmap(seen, 6, hand=("10", "6"), dealer_up="10")
        grid = hm["stand_ev_heatmap"]["ev"]
        mono_total = all(grid[str(t)]["6"] <= grid[str(t + 1)]["6"] + 1e-9
                         for t in range(12, 21))
        cell_sum = sum(sum(row.values())
                       for row in hm["next_card"]["rank_suit_cells"].values())
        checks.append({
            "penetration_cards_seen": pen_cards,
            "stand_ev_monotonic_in_player_total_vs_6": mono_total,
            "stand_20_vs_6_ev": grid["20"]["6"],
            "stand_16_vs_10_ev": grid["16"]["10"],
            "rank_suit_cells_sum": round(cell_sum, 6),
            "dealer_bust_vs_6": hm["dealer_by_upcard"]["6"]["bust"],
            "dealer_bust_vs_10": hm["dealer_by_upcard"]["10"]["bust"],
            "hit_bust_16": hm["hit_bust_probability"]["16"],
        })
    return checks


# --- EV / Kelly hand simulation -------------------------------------------
def hand_total(cards):
    total = sum(c18.VALUE[r] for r, _ in cards)
    aces = sum(1 for r, _ in cards if r == "A")
    soft = aces
    while total > 21 and soft:
        total -= 10
        soft -= 1
    return total, soft > 0


def basic_action(cards, up, can_double):
    total, soft = hand_total(cards)
    u = c18.VALUE[up]
    if soft:
        if total <= 17:
            return "double" if can_double and total >= 13 and 5 <= u <= 6 else "hit"
        if total == 18:
            if can_double and 3 <= u <= 6:
                return "double"
            return "stand" if u in (2, 7, 8) else "hit"
        return "stand"
    if total <= 8:
        return "hit"
    if total == 9:
        return "double" if can_double and 3 <= u <= 6 else "hit"
    if total == 10:
        return "double" if can_double and u <= 9 else "hit"
    if total == 11:
        return "double" if can_double else "hit"
    if total == 12:
        return "stand" if 4 <= u <= 6 else "hit"
    if total <= 16:
        return "stand" if u <= 6 else "hit"
    return "stand"


def simulate_hands(quick=False):
    """Flat vs ramp vs half-Kelly on fresh holdout shoes (seeds 20000+).

    No splits/surrender/insurance (labelled): pairs play as hard/soft
    totals, so absolute edge is worse than full basic strategy; the
    comparison across bet sizing and TC buckets is the point.
    """
    seeds = range(20000, 20020 if quick else 22000)
    strategies = {"flat_1u": [0.0, 0.0], "ramp": [0.0, 0.0],
                  "half_kelly_capped_12u": [0.0, 0.0]}  # [profit_u, wagered_u]
    tc_buckets = defaultdict(lambda: [0, 0.0])  # bucket -> [hands, profit_u flat]
    shoe_profits = {"flat_1u": [], "ramp": [], "half_kelly_capped_12u": []}
    hands = 0
    for seed in seeds:
        cards = shoe(seed, 6)
        cut = int(len(cards) * 0.75)
        seen, i = [], 0
        per_shoe = {k: 0.0 for k in strategies}
        while i + 10 < cut:
            tc = c18.counts(seen, 6)["hilo"]["true_count"]
            ramp = c18.bet_ramp(tc)
            bets = {"flat_1u": 1.0, "ramp": float(ramp["ramp_units"]),
                    "half_kelly_capped_12u": min(
                        12.0, max(1.0, ramp["kelly_bet_sats"] / 210.0))}
            player = [cards[i], cards[i + 2]]
            dealer = [cards[i + 1], cards[i + 3]]
            seen += [r + s for r, s in (player[0], dealer[0], player[1])]
            i += 4
            # hole card is unseen during player decisions, seen after
            p_bj = hand_total(player)[0] == 21
            d_bj = hand_total(dealer)[0] == 21
            stake_mult = 1.0
            if not p_bj and not d_bj:
                while True:
                    act = basic_action(player, dealer[0][0], len(player) == 2)
                    if act == "stand":
                        break
                    player.append(cards[i])
                    seen.append(cards[i][0] + cards[i][1])
                    i += 1
                    if act == "double":
                        stake_mult = 2.0
                        break
                    if hand_total(player)[0] >= 21:
                        break
                if hand_total(player)[0] <= 21:
                    while hand_total(dealer)[0] < 17:
                        dealer.append(cards[i])
                        seen.append(cards[i][0] + cards[i][1])
                        i += 1
            seen.append(dealer[1][0] + dealer[1][1])
            pt, dt = hand_total(player)[0], hand_total(dealer)[0]
            if p_bj and d_bj:
                result = 0.0
            elif p_bj:
                result = 1.5
            elif d_bj or pt > 21:
                result = -1.0
            elif dt > 21 or pt > dt:
                result = 1.0
            elif pt < dt:
                result = -1.0
            else:
                result = 0.0
            result *= stake_mult
            hands += 1
            bucket = ("TC<0" if tc < 0 else "TC 0-1" if tc < 1 else
                      "TC 1-2" if tc < 2 else "TC 2-3" if tc < 3 else "TC>=3")
            tc_buckets[bucket][0] += 1
            tc_buckets[bucket][1] += result
            for name, bet in bets.items():
                strategies[name][0] += result * bet
                strategies[name][1] += bet * stake_mult
                per_shoe[name] += result * bet
        for name in strategies:
            shoe_profits[name].append(per_shoe[name])
    rng = random.Random(42)
    out = {"hands": hands, "shoes": len(shoe_profits["flat_1u"]),
           "rules": "6-deck S17, BJ 3:2, double any first two, "
                    "NO splits/surrender/insurance (labelled simplification)",
           "strategies": {}, "realised_edge_by_hilo_tc": {}}
    for name, (profit, wagered) in strategies.items():
        boots = []
        profits = shoe_profits[name]
        for _ in range(2000):
            boots.append(sum(rng.choice(profits) for _ in profits))
        boots.sort()
        out["strategies"][name] = {
            "profit_units": round(profit, 2),
            "wagered_units": round(wagered, 2),
            "roi_per_unit_wagered": round(profit / wagered, 5) if wagered else None,
            "shoe_bootstrap_95ci_profit_units": [round(boots[50], 2),
                                                 round(boots[1949], 2)]}
    for bucket in ("TC<0", "TC 0-1", "TC 1-2", "TC 2-3", "TC>=3"):
        n, profit = tc_buckets[bucket]
        out["realised_edge_by_hilo_tc"][bucket] = {
            "hands": n, "edge_per_hand": round(profit / n, 5) if n else None}
    return out


def main():
    quick = "--quick" in sys.argv
    maps = fit_system_maps()
    result = {
        "test": "v18.1 blind-test re-run (Issue #12)",
        "protocol": {
            "fit_seeds": "5000-5059 (6 decks, not scored)",
            "holdout_seeds": "6d 10000-10199, 2d 11000-11099, 1d 12000-12099",
            "hand_sim_seeds": "20000-21999 (6 decks, 2000 shoes)",
            "penetration": "deal to 75%; scored by 0-25/25-50/50-75% buckets",
            "quick": quick},
        "system_fit_maps": {k: {"a": round(v["a"], 5), "b_per_tc": round(v["b"], 5)}
                            for k, v in maps.items()},
        "holdout": run_holdout(maps, quick),
        "heatmap_grid_checks": heatmap_grid_checks(),
        "ev_kelly_simulation": simulate_hands(quick),
        "honest_note": "Exact composition probabilities are mathematically "
                       "calibrated by construction; the test measures how "
                       "small the usable signal is. Counting-system maps "
                       "are lossy compressions of the exact composition. "
                       "Kelly edge model is an assumption; realised edge "
                       "by TC bucket is reported with variance, not spun.",
    }
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
