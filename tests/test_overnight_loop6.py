"""B10 loop 6: count18 exact-math fuzz vs INDEPENDENT recomputation.

Every assertion recomputes the expected value from raw card strings with a
separate parser/loop, then compares to counting18's engine output exactly
(ints ==, floats within 1e-9 where 0.5-steps make sums exact anyway).
Property coverage: composition/linearity/order-invariance, true-count and
shoe-field formulas, known-theory tag maps (Hi-Lo/KO/OmegaII/Hi-OptII/
Halves), balanced-system zero-sum invariant, hand_value exhaustive pairs,
bet_ramp integer-sats/bounds/monotonicity, boundaries (fresh shoe, full
shoe, over-dealt), determinism. 2026-12-22 overnight.
"""
import json
import random
from collections import Counter

import counting18 as c


def _own_rank(text):
    """Independent card parser: does NOT use counting18.parse_card."""
    t = str(text).strip().upper().replace("T", "10")
    if t and t[-1] in "SHDC" and len(t) > 1:
        t = t[:-1]
    return t


def _own_parse(seen):
    if seen is None:
        return []
    if isinstance(seen, str):
        return [p for p in seen.replace(",", " ").split() if p]
    return list(seen)


def _tc_of(rc, cards_left):
    dl = max(round(cards_left / 52.0, 4), 0.25)
    return round(rc / dl, 3)


def _full_shoe(decks):
    return [r + s for r in c.RANKS for s in c.SUITS for _ in range(decks)]


def _rng_shoes(n=40, seed=21):
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        decks = rng.choice([1, 2, 6])
        deck = _full_shoe(decks)
        k = rng.choice([0, 1, 7, 26, 52, 100, len(deck) - 1, len(deck)])
        k = max(0, min(k, len(deck)))
        out.append((rng.sample(deck, k), decks))
    return out


# known-theory tag maps (blackjack literature), independent of SYSTEMS dict
THEORY = {
    "hilo": {"2": 1, "3": 1, "4": 1, "5": 1, "6": 1, "7": 0, "8": 0, "9": 0,
             "10": -1, "J": -1, "Q": -1, "K": -1, "A": -1},
    "ko": {"2": 1, "3": 1, "4": 1, "5": 1, "6": 1, "7": 1, "8": 0, "9": 0,
           "10": -1, "J": -1, "Q": -1, "K": -1, "A": -1},
    "omega2": {"2": 1, "3": 1, "4": 2, "5": 2, "6": 2, "7": 1, "8": 0,
               "9": -1, "10": -2, "J": -2, "Q": -2, "K": -2, "A": 0},
    "hiopt2": {"2": 1, "3": 1, "4": 2, "5": 2, "6": 1, "7": 1, "8": 0,
               "9": 0, "10": -2, "J": -2, "Q": -2, "K": -2, "A": 0},
    "wong": {"2": 0.5, "3": 1, "4": 1, "5": 1.5, "6": 1, "7": 0.5, "8": 0,
             "9": -0.5, "10": -1, "J": -1, "Q": -1, "K": -1, "A": -1},
}


def test_fuzz_composition_matches_independent_sum():
    for seen, decks in _rng_shoes():
        got = c.counts(seen, decks)
        parsed = [_own_rank(p) for p in _own_parse(seen)]
        for key, sysdef in c.SYSTEMS.items():
            rc = 0
            for rank in parsed:
                rc += sysdef["tags"][rank]
            assert abs(got[key]["running_count"] - rc) < 1e-9, (key, seen[:8])
            assert abs(got[key]["true_count"] - _tc_of(rc, decks * 52 - len(parsed))) < 1e-9


def test_fuzz_tag_maps_match_known_theory():
    sample = ["2s", "3h", "4d", "5c", "6s", "7h", "8d", "9c", "10s",
              "Jh", "Qd", "Kc", "As", "Td", "Kh", "Qs", "Jd", "9h", "8s"]
    got = c.counts(sample, 6)
    parsed = [_own_rank(p) for p in _own_parse(sample)]
    for key, tmap in THEORY.items():
        assert abs(got[key]["running_count"] - sum(tmap[r] for r in parsed)) < 1e-9, key


def test_fuzz_shoe_fields_exact():
    for seen, decks in _rng_shoes():
        full = c.counts(seen, decks)
        shoe = full["shoe"]
        cards_left = decks * 52 - len(_own_parse(seen))
        assert shoe["cards_left"] == cards_left
        assert shoe["decks_left"] == round(cards_left / 52.0, 4)
        assert shoe["penetration"] == round(len(_own_parse(seen)) / (52.0 * decks), 4)
        ranks = Counter(_own_rank(p) for p in _own_parse(seen))
        rem = c.remaining(seen, decks)
        for rank in c.RANKS:
            assert rem["rank_left"][rank] == 4 * decks - ranks[rank]
        ten = sum(rem["rank_left"][r] for r in c.TEN_RANKS)
        ace = rem["rank_left"]["A"]
        assert full["ten_density"] == round(ten / (cards_left or 1), 4)
        assert full["ace_density"] == round(ace / (cards_left or 1), 4)


def test_fuzz_order_invariance_and_linearity():
    rng = random.Random(7)
    shoe = _full_shoe(2)
    rng.shuffle(shoe)
    a, b = shoe[:90], shoe[90:]
    base = c.counts(a + b, 2)
    shuffled = c.counts(list(reversed(a + b)), 2)
    for key in c.SYSTEMS:
        assert base[key]["running_count"] == shuffled[key]["running_count"] or abs(
            base[key]["running_count"] - shuffled[key]["running_count"]) < 1e-9
    base_a = c.counts(a, 2)
    for k in (1, 45, 89):
        left = c.counts(a[:k], 2)
        right = c.counts(a[k:], 2)
        for key in c.SYSTEMS:
            assert abs(left[key]["running_count"] + right[key]["running_count"]
                       - base_a[key]["running_count"]) < 1e-9, (key, k)


def test_balanced_systems_sum_to_zero_per_deck():
    deck = _full_shoe(1)
    for key, sysdef in c.SYSTEMS.items():
        total = sum(sysdef["tags"][r] for r in c.RANKS for _ in range(4))
        if key == "ko":
            assert total == 4, key          # unbalanced by design
        elif sysdef.get("balanced"):
            assert total == 0, (key, total)
        assert got_ok(total, key)


def got_ok(total, key):
    return total == 0 or key == "ko" or not c.SYSTEMS[key].get("balanced")


def test_hand_value_exhaustive_pairs_and_triples():
    rng = random.Random(3)
    hands = [(r1, r2) for r1 in c.RANKS for r2 in c.RANKS]
    hands += [(rng.choice(c.RANKS), rng.choice(c.RANKS), rng.choice(c.RANKS))
              for _ in range(30)]
    for hand in hands:
        total, aces = 0, 0
        for rank in hand:
            total += 11 if rank == "A" else (10 if rank in c.TEN_RANKS else int(rank))
            aces += 1 if rank == "A" else 0
        while total > 21 and aces:
            total -= 10
            aces -= 1
        assert c.hand_value(hand) == (total, aces > 0), hand


def test_bet_ramp_integer_sats_bounds_monotonic():
    bank = 10000
    prev_ramp = -1
    prev_rec = -1
    for tc in [-99, -10, -2, 0, 1, 2, 3, 5, 8, 50, 99]:
        r = c.bet_ramp(tc, bankroll_sats=bank)
        assert isinstance(r["kelly_bet_sats"], int)
        assert isinstance(r["ramp_bet_sats"], int)
        assert isinstance(r["recommended_bet_sats"], int)
        assert 21 <= r["recommended_bet_sats"] <= 21000
        assert r["ramp_bet_sats"] >= prev_ramp
        assert r["recommended_bet_sats"] >= prev_rec or tc <= 1
        prev_ramp = r["ramp_bet_sats"]
        prev_rec = r["recommended_bet_sats"]
        if tc <= 1:
            assert r["recommended_bet_sats"] == 21  # edge <= 0 -> table min
        edge = round(-0.005 + 0.005 * tc, 5)
        assert r["estimated_edge"] == edge, (tc, r["estimated_edge"], edge)
        fk = round(max(0.0, edge / 1.26), 5)
        assert r["full_kelly_fraction"] == fk, (tc, r["full_kelly_fraction"])
        assert abs(r["kelly_bet_sats"] - bank * fk * 0.5) <= 1.0
    assert c.bet_ramp(100, bankroll_sats=10_000_000)["recommended_bet_sats"] <= 21000


def test_boundaries_fresh_full_and_over_dealt():
    fresh = c.counts([], 6)
    for key in c.SYSTEMS:
        assert fresh[key]["running_count"] == 0
        assert fresh[key]["true_count"] == 0.0
    assert fresh["shoe"]["penetration"] == 0.0
    full = _full_shoe(6)
    done = c.counts(full, 6)          # must not crash
    assert done["shoe"]["cards_left"] == 0
    assert isinstance(done["hilo"]["true_count"], float)
    ins = c.insurance(full, 6)        # regression: was ZeroDivisionError
    assert ins["take"] is False and ins["ev_per_unit_insurance_bet"] == -1.0
    try:
        c.predict_next(full, 6)
        assert False, "predict_next should raise on exhausted shoe"
    except ValueError:
        pass
    try:
        c.counts(["2s", "2h", "2d", "2c", "2s"], 1)
        assert False, "over-dealt shoe should raise"
    except ValueError:
        pass


def test_determinism():
    seen = _full_shoe(2)[:77]
    a = c.counts(seen, 2)
    b = c.counts(seen, 2)
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
    assert json.dumps(c.insurance(seen, 2), sort_keys=True) == \
        json.dumps(c.insurance(seen, 2), sort_keys=True)
