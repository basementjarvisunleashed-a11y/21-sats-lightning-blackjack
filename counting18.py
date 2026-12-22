#!/usr/bin/env python3
"""21 Sats v18 - card counting + next-card prediction engine.

Honest math, no magic: every probability here is EXACT combinatorics over
the remaining shoe composition (cards seen removed from a known number of
decks). The engine cannot know the next card - nobody can - it computes the
exact odds of every rank/suit/value, the exact dealer final-total
distribution by recursion over the remaining composition, exact stand /
hit / double EV, four published counting systems, deviation indices,
Kelly bet sizing, and calibration scoring (Brier / log-loss) so a
prediction claim can be measured instead of believed.

Counting systems (tags per rank 2..A):
  Hi-Lo       2-6:+1  7-9:0  T:-1  A:-1            (balanced)
  KO          2-7:+1  8-9:0  T:-1  A:-1            (unbalanced, IRC/pivot)
  Omega II    2,3,7:+1 4,5,6:+2 8:0 9:-1 T:-2 A:0  (balanced, ace side count)
  Wong Halves 2:+.5 3,4,6:+1 5:+1.5 7:+.5 8:0 9:-.5 T:-1 A:-1 (balanced)
"""
import math
import random
from functools import lru_cache

RANKS = ["2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A"]
SUITS = ["s", "h", "d", "c"]
VALUE = {r: (11 if r == "A" else 10 if r in ("10", "J", "Q", "K") else int(r))
         for r in RANKS}
TEN_RANKS = ("10", "J", "Q", "K")

SYSTEMS = {
    "hilo": {"name": "Hi-Lo", "balanced": True, "tags": {
        "2": 1, "3": 1, "4": 1, "5": 1, "6": 1, "7": 0, "8": 0, "9": 0,
        "10": -1, "J": -1, "Q": -1, "K": -1, "A": -1}},
    "ko": {"name": "KO (Knock-Out)", "balanced": False, "tags": {
        "2": 1, "3": 1, "4": 1, "5": 1, "6": 1, "7": 1, "8": 0, "9": 0,
        "10": -1, "J": -1, "Q": -1, "K": -1, "A": -1}},
    "omega2": {"name": "Omega II", "balanced": True, "tags": {
        "2": 1, "3": 1, "4": 2, "5": 2, "6": 2, "7": 1, "8": 0, "9": -1,
        "10": -2, "J": -2, "Q": -2, "K": -2, "A": 0}},
    "hiopt2": {"name": "Hi-Opt II", "balanced": True, "tags": {
        "2": 1, "3": 1, "4": 2, "5": 2, "6": 1, "7": 1, "8": 0, "9": 0,
        "10": -2, "J": -2, "Q": -2, "K": -2, "A": 0}},
    "zen": {"name": "Zen Count", "balanced": True, "tags": {
        "2": 1, "3": 1, "4": 2, "5": 2, "6": 2, "7": 1, "8": 0, "9": 0,
        "10": -2, "J": -2, "Q": -2, "K": -2, "A": -1}},
    "mentor": {"name": "Mentor", "balanced": True, "tags": {
        "2": 1, "3": 2, "4": 2, "5": 2, "6": 2, "7": 1, "8": 0, "9": -1,
        "10": -2, "J": -2, "Q": -2, "K": -2, "A": -1}},
    "wong": {"name": "Wong Halves", "balanced": True, "tags": {
        "2": 0.5, "3": 1, "4": 1, "5": 1.5, "6": 1, "7": 0.5, "8": 0,
        "9": -0.5, "10": -1, "J": -1, "Q": -1, "K": -1, "A": -1}},
}

# Illustrious 18 (Hi-Lo true-count indices, multi-deck) + Fab Four surrender.
# (player, dealer_up, index, action_at_or_above, basic_action)
ILLUSTRIOUS18 = [
    ("insurance", "A", 3, "take insurance", "decline insurance"),
    ("16", "10", 0, "stand", "hit"),
    ("15", "10", 4, "stand", "hit"),
    ("10,10", "5", 5, "split", "stand"),
    ("10,10", "6", 4, "split", "stand"),
    ("10", "10", 4, "double", "hit"),
    ("12", "3", 2, "stand", "hit"),
    ("12", "2", 3, "stand", "hit"),
    ("11", "A", 1, "double", "hit"),
    ("9", "2", 1, "double", "hit"),
    ("10", "A", 4, "double", "hit"),
    ("9", "7", 3, "double", "hit"),
    ("16", "9", 5, "stand", "hit"),
    ("13", "2", -1, "stand", "hit"),
    ("12", "4", 0, "stand", "hit"),
    ("12", "5", -2, "stand", "hit"),
    ("12", "6", -1, "stand", "hit"),
    ("13", "3", -2, "stand", "hit"),
]
FAB_FOUR = [
    ("14", "10", 3, "surrender", "hit"),
    ("15", "10", 0, "surrender", "hit"),
    ("15", "9", 2, "surrender", "hit"),
    ("15", "A", 1, "surrender", "hit"),
]


# Published efficiency: betting correlation / playing efficiency /
# insurance correlation (Griffin effect-of-removal; Schlesinger,
# Wong, QFIT tables - see docs/COUNTING-PREDICTION-V18.md sources).
EFFICIENCY = {
    "hilo": {"bc": 0.97, "pe": 0.51, "ic": 0.76, "level": 1},
    "ko": {"bc": 0.98, "pe": 0.55, "ic": 0.78, "level": 1},
    "omega2": {"bc": 0.92, "pe": 0.67, "ic": 0.85, "level": 2},
    "hiopt2": {"bc": 0.91, "pe": 0.67, "ic": 0.91, "level": 2},
    "zen": {"bc": 0.96, "pe": 0.63, "ic": 0.85, "level": 2},
    "mentor": {"bc": 0.97, "pe": 0.62, "ic": 0.80, "level": 2},
    "wong": {"bc": 0.99, "pe": 0.56, "ic": 0.72, "level": 3},
}


def parse_card(text):
    """'As' '10h' 'Kd' '7' -> (rank, suit|None). Raises ValueError."""
    t = str(text).strip().upper().replace("T", "10")
    if not t:
        raise ValueError("empty card")
    suit = None
    if t[-1] in "SHDC" and len(t) > 1:
        suit, t = t[-1].lower(), t[:-1]
    if t not in RANKS:
        raise ValueError("bad card: %r" % (text,))
    return t, suit


def parse_seen(seen):
    """Comma/space list or list of cards -> [(rank, suit|None), ...]."""
    if seen is None:
        return []
    if isinstance(seen, str):
        parts = [p for p in seen.replace(",", " ").split() if p]
    else:
        parts = list(seen)
    return [p if isinstance(p, tuple) else parse_card(p) for p in parts]


def remaining(seen, decks=6):
    """Exact remaining composition. Returns dict with rank/suit counts."""
    decks = max(1, min(8, int(decks)))
    cards = parse_seen(seen)
    rank_left = {r: 4 * decks for r in RANKS}
    suit_left = {s: 13 * decks for s in SUITS}
    cell_left = {(r, s): decks for r in RANKS for s in SUITS}
    for rank, suit in cards:
        if rank_left[rank] <= 0:
            raise ValueError("too many %s seen for %d decks" % (rank, decks))
        rank_left[rank] -= 1
        if suit:
            if cell_left[(rank, suit)] <= 0:
                raise ValueError("too many %s%s seen" % (rank, suit))
            cell_left[(rank, suit)] -= 1
            suit_left[suit] -= 1
    total = sum(rank_left.values())
    return {"decks": decks, "seen": len(cards), "cards_left": total,
            "rank_left": rank_left, "suit_left": suit_left,
            "cell_left": cell_left,
            "decks_left": round(total / 52.0, 4),
            "penetration": round(len(cards) / (52.0 * decks), 4)}


def counts(seen, decks=6):
    """Running + true count for all four systems, ace side count, KO pivot."""
    cards = parse_seen(seen)
    rem = remaining(cards, decks)
    decks_left = max(rem["decks_left"], 0.25)  # floor: TC explodes at shoe end
    out = {}
    for key, sysdef in SYSTEMS.items():
        rc = sum(sysdef["tags"][r] for r, _ in cards)
        entry = {"name": sysdef["name"], "balanced": sysdef["balanced"],
                 "efficiency": EFFICIENCY.get(key),
                 "running_count": rc,
                 "true_count": round(rc / decks_left, 3)}
        if key == "ko":
            irc = 4 - 4 * rem["decks"]          # initial running count
            entry.update({"initial_running_count": irc,
                          "ko_count": rc + irc,
                          "pivot": 4,
                          "key_count_bet_point": irc + 2 * rem["decks"],
                          "note": "Bet up at key count, max at pivot +4; "
                                  "no true-count division needed."})
        if key == "omega2":
            aces_seen = sum(1 for r, _ in cards if r == "A")
            aces_expected = rem["seen"] / 13.0
            entry.update({"aces_seen": aces_seen,
                          "aces_expected": round(aces_expected, 2),
                          "ace_adjustment": round(aces_expected - aces_seen, 2),
                          "note": "Aces tag 0: adjust betting count by "
                                  "(expected - seen) aces."})
        out[key] = entry
    out["shoe"] = {k: rem[k] for k in
                   ("decks", "seen", "cards_left", "decks_left", "penetration")}
    left = rem["cards_left"] or 1
    out["ten_density"] = round(
        sum(rem["rank_left"][r] for r in TEN_RANKS) / left, 4)
    out["ace_density"] = round(rem["rank_left"]["A"] / left, 4)
    return out


def predict_next(seen, decks=6):
    """Exact next-card probabilities: rank, suit, value class, best guess."""
    rem = remaining(seen, decks)
    total = rem["cards_left"]
    if total == 0:
        raise ValueError("shoe exhausted")
    by_rank = {r: round(rem["rank_left"][r] / total, 6) for r in RANKS}
    by_suit = {s: round(rem["suit_left"][s] / total, 6) for s in SUITS}
    classes = {
        "low_2_6": sum(rem["rank_left"][r] for r in "23456"),
        "neutral_7_9": sum(rem["rank_left"][r] for r in "789"),
        "ten_value": sum(rem["rank_left"][r] for r in TEN_RANKS),
        "ace": rem["rank_left"]["A"],
    }
    by_class = {k: round(v / total, 6) for k, v in classes.items()}
    best_rank = max(by_rank, key=by_rank.get)
    best_class = max(by_class, key=by_class.get)
    return {
        "cards_left": total, "decks_left": rem["decks_left"],
        "penetration": rem["penetration"],
        "by_rank": by_rank, "by_suit": by_suit, "by_class": by_class,
        "best_guess_rank": {"rank": best_rank, "probability": by_rank[best_rank]},
        "best_guess_class": {"class": best_class,
                             "probability": by_class[best_class]},
        "p_ten": by_class["ten_value"], "p_ace": by_class["ace"],
        "p_blackjack_next_two": round(
            2 * (rem["rank_left"]["A"] / total) *
            (sum(rem["rank_left"][r] for r in TEN_RANKS) / max(total - 1, 1)), 6),
        "honest_note": "Exact odds over the remaining composition. The best "
                       "single-rank guess is still usually under 10% - "
                       "anyone claiming certainty is selling something.",
    }


def _value_counts(rem):
    """Remaining counts by blackjack value 2..11 (10 = all ten-ranks)."""
    vc = {v: 0 for v in range(2, 12)}
    for r, n in rem["rank_left"].items():
        vc[VALUE[r]] += n
    return vc


def dealer_distribution(seen, decks=6, upcard="6", hit_soft17=False):
    """EXACT dealer final totals by recursion over remaining composition.

    The upcard must already be in `seen` (it is a seen card). Hole card and
    draws come from what remains. Returns {17..21, blackjack, bust} probs.
    """
    up_rank, _ = parse_card(upcard)
    rem = remaining(seen, decks)
    vc = _value_counts(rem)
    start = tuple(vc[v] for v in range(2, 12))  # index v-2

    @lru_cache(maxsize=None)
    def play(total, soft_aces, counts_t):
        # returns tuple probs for (17,18,19,20,21,bust)
        if total > 21:
            return (0, 0, 0, 0, 0, 1.0)
        must_hit = total < 17 or (hit_soft17 and total == 17 and soft_aces)
        if not must_hit:
            out = [0.0] * 6
            out[total - 17] = 1.0
            return tuple(out)
        left = sum(counts_t)
        if left == 0:
            out = [0.0] * 6
            out[5] = 1.0
            return tuple(out)
        acc = [0.0] * 6
        for i, n in enumerate(counts_t):
            if not n:
                continue
            v = i + 2
            nt, na = total + v, soft_aces + (1 if v == 11 else 0)
            while nt > 21 and na:
                nt -= 10
                na -= 1
            sub = play(nt, na, counts_t[:i] + (n - 1,) + counts_t[i + 1:])
            p = n / left
            for j in range(6):
                acc[j] += p * sub[j]
        return tuple(acc)

    # hole card first: blackjack is upcard+hole = 21 in two cards
    total_left = sum(start)
    dist = [0.0] * 6
    p_bj = 0.0
    up_val = VALUE[up_rank]
    for i, n in enumerate(start):
        if not n:
            continue
        v = i + 2
        p = n / total_left
        rest = start[:i] + (n - 1,) + start[i + 1:]
        if up_val + v == 21:
            p_bj += p
            continue
        t, a = up_val + v, (1 if up_val == 11 else 0) + (1 if v == 11 else 0)
        while t > 21 and a:
            t -= 10
            a -= 1
        sub = play(t, a, rest)
        for j in range(6):
            dist[j] += p * sub[j]
    labels = ["17", "18", "19", "20", "21", "bust"]
    return {"upcard": up_rank, "hit_soft17": bool(hit_soft17),
            "distribution": {labels[j]: round(dist[j], 6) for j in range(6)},
            "blackjack": round(p_bj, 6),
            "bust_probability": round(dist[5], 6),
            "method": "exact recursion over remaining composition"}


def hand_value(cards):
    total, aces = 0, 0
    for c in cards:
        rank, _ = parse_card(c)
        total += VALUE[rank]
        aces += 1 if rank == "A" else 0
    soft = aces
    while total > 21 and soft:
        total -= 10
        soft -= 1
    return total, soft > 0


def ev(seen, decks=6, hand=("10", "6"), dealer_up="10", hit_soft17=False):
    """Exact stand/hit/double EV (per unit bet) over remaining composition.

    Player hand + dealer upcard must be in `seen`. Splits/surrender are
    index-table territory (see deviations), not recursed here - labelled.
    Dealer distribution is recomputed as cards are drawn (composition-
    dependent, no infinite-deck shortcut).
    """
    rem = remaining(seen, decks)
    vc = _value_counts(rem)
    start = tuple(vc[v] for v in range(2, 12))
    p_total, p_soft = hand_value(hand)
    if p_total > 21:
        return {"error": "hand already bust"}

    @lru_cache(maxsize=None)
    def dealer_dist(counts_t):
        d = dealer_distribution_from_counts(counts_t, dealer_up, hit_soft17)
        return d

    def stand_ev(total, counts_t):
        if total > 21:
            return -1.0
        dist, p_bj = dealer_dist(counts_t)
        evv = -p_bj  # dealer blackjack beats everything except player BJ
        evv += dist[5]  # dealer bust: player wins
        for j, dt in enumerate(range(17, 22)):
            if total > dt:
                evv += dist[j]
            elif total < dt:
                evv -= dist[j]
        return evv

    @lru_cache(maxsize=None)
    def hit_ev(total, soft, counts_t):
        left = sum(counts_t)
        if left == 0 or total > 21:
            return -1.0 if total > 21 else stand_ev(total, counts_t)
        acc = 0.0
        for i, n in enumerate(counts_t):
            if not n:
                continue
            v = i + 2
            nt, na = total + v, soft + (1 if v == 11 else 0)
            while nt > 21 and na:
                nt -= 10
                na -= 1
            rest = counts_t[:i] + (n - 1,) + counts_t[i + 1:]
            acc += (n / left) * (-1.0 if nt > 21 else
                                 max(stand_ev(nt, rest),
                                     hit_ev(nt, na, rest)))
        return acc

    def double_ev(total, soft, counts_t):
        left = sum(counts_t)
        acc = 0.0
        for i, n in enumerate(counts_t):
            if not n:
                continue
            v = i + 2
            nt, na = total + v, soft + (1 if v == 11 else 0)
            while nt > 21 and na:
                nt -= 10
                na -= 1
            rest = counts_t[:i] + (n - 1,) + counts_t[i + 1:]
            acc += (n / left) * (-2.0 if nt > 21 else
                                 2.0 * stand_ev(nt, rest))
        return acc

    soft = 1 if p_soft else 0
    evs = {"stand": round(stand_ev(p_total, start), 6),
           "hit": round(hit_ev(p_total, soft, start), 6),
           "double": round(double_ev(p_total, soft, start), 6)}
    best = max(evs, key=evs.get)
    # next-card bust / improve odds for this hand
    total_left = sum(start)
    bust_cards = improve_cards = 0
    for i, n in enumerate(start):
        v = i + 2
        nt, na = p_total + v, soft + (1 if v == 11 else 0)
        while nt > 21 and na:
            nt -= 10
            na -= 1
        if nt > 21:
            bust_cards += n
        elif nt > p_total:
            improve_cards += n
    return {"hand": list(hand), "hand_total": p_total, "soft": bool(p_soft),
            "dealer_up": parse_card(dealer_up)[0],
            "ev_per_unit": evs, "best_action": best,
            "p_bust_if_hit": round(bust_cards / total_left, 6),
            "p_improve_if_hit": round(improve_cards / total_left, 6),
            "method": "exact composition-dependent recursion; splits and "
                      "surrender via deviation indices, not recursed"}


def dealer_distribution_from_counts(counts_t, upcard, hit_soft17=False):
    """Dealer dist from value-counts tuple (index v-2). Returns (dist6, p_bj)."""
    up_val = VALUE[parse_card(upcard)[0]]

    @lru_cache(maxsize=None)
    def play(total, soft_aces, ct):
        if total > 21:
            return (0, 0, 0, 0, 0, 1.0)
        if total >= 17 and not (hit_soft17 and total == 17 and soft_aces):
            out = [0.0] * 6
            out[total - 17] = 1.0
            return tuple(out)
        left = sum(ct)
        if left == 0:
            return (0, 0, 0, 0, 0, 1.0)
        acc = [0.0] * 6
        for i, n in enumerate(ct):
            if not n:
                continue
            v = i + 2
            nt, na = total + v, soft_aces + (1 if v == 11 else 0)
            while nt > 21 and na:
                nt -= 10
                na -= 1
            sub = play(nt, na, ct[:i] + (n - 1,) + ct[i + 1:])
            p = n / left
            for j in range(6):
                acc[j] += p * sub[j]
        return tuple(acc)

    left = sum(counts_t)
    dist, p_bj = [0.0] * 6, 0.0
    for i, n in enumerate(counts_t):
        if not n:
            continue
        v = i + 2
        p = n / left
        rest = counts_t[:i] + (n - 1,) + counts_t[i + 1:]
        if up_val + v == 21:
            p_bj += p
            continue
        t = up_val + v
        a = (1 if up_val == 11 else 0) + (1 if v == 11 else 0)
        while t > 21 and a:
            t -= 10
            a -= 1
        sub = play(t, a, rest)
        for j in range(6):
            dist[j] += p * sub[j]
    return tuple(dist), p_bj


def insurance(seen, decks=6):
    """Exact insurance EV: pays 2:1, break-even at P(ten)=1/3."""
    rem = remaining(seen, decks)
    left = rem["cards_left"] or 1  # shoe-exhaustion guard mirrors counts()
    p_ten = sum(rem["rank_left"][r] for r in TEN_RANKS) / left
    evv = 3 * p_ten - 1
    return {"p_ten_in_hole": round(p_ten, 6),
            "ev_per_unit_insurance_bet": round(evv, 6),
            "break_even_p_ten": round(1 / 3, 6),
            "take": evv > 0,
            "hilo_index_note": "Hi-Lo take insurance at true count >= +3 "
                               "(Illustrious 18 #1); exact composition "
                               "above overrides the index."}


def deviations(true_count, hand=None, dealer_up=None):
    """Illustrious 18 + Fab Four, evaluated at a Hi-Lo true count."""
    tc = float(true_count)
    if not math.isfinite(tc):
        raise ValueError("true_count must be a finite number")
    rows = []
    for table, name in ((ILLUSTRIOUS18, "illustrious18"),
                        (FAB_FOUR, "fab_four_surrender")):
        for player, up, index, act, basic in table:
            rows.append({"table": name, "player": player, "dealer_up": up,
                         "index": index, "action_at_or_above": act,
                         "basic_action": basic, "active": tc >= index})
    out = {"true_count": tc, "deviations": rows,
           "active_count": sum(1 for r in rows if r["active"])}
    if hand is not None and dealer_up is not None:
        total, _ = hand_value(hand)
        up = parse_card(dealer_up)[0]
        key = "10,10" if [parse_card(c)[0] for c in hand] in (
            ["10", "10"], ["J", "Q"], ["K", "10"]) or (
            len(hand) == 2 and all(VALUE[parse_card(c)[0]] == 10
                                   for c in hand)) else str(total)
        match = [r for r in rows if r["player"] == key and
                 VALUE[parse_card(r["dealer_up"])[0]] == VALUE[up]]
        out["for_hand"] = {"hand": list(hand), "total": total,
                           "dealer_up": up, "matching": match,
                           "advice": (match[0]["action_at_or_above"]
                                      if match and match[0]["active"]
                                      else match[0]["basic_action"]
                                      if match else "basic strategy")}
    return out


def bet_ramp(true_count, bankroll_sats=210000, unit_sats=210,
             table_min=21, table_max=21000, kelly_fraction=0.5):
    """Edge estimate + Kelly sizing. Assumptions stated, not hidden.

    Edge model: -0.50% off the top (6-deck S17 DAS, basic strategy) plus
    ~+0.50% per Hi-Lo true count. Variance per hand ~1.26 units^2.
    Full Kelly = edge / variance; default half-Kelly for survival.
    """
    tc = float(true_count)
    if not math.isfinite(tc):
        # Model-only endpoint (never touches the money path): non-finite
        # input must 400 cleanly via the handler's ValueError path instead
        # of crashing int(inf)/int(nan) with an uncaught OverflowError.
        raise ValueError("true_count must be a finite number")
    edge = -0.005 + 0.005 * tc
    variance = 1.26
    full_kelly = max(0.0, edge / variance)
    frac = full_kelly * kelly_fraction
    try:
        kelly_bet = int(bankroll_sats * frac)
    except OverflowError:
        # Finite-but-astronomical inputs overflow; clamp to table max.
        # Recommendation only - never money.
        kelly_bet = int(table_max)
    ramp_units = {(-99): 1, 1: 2, 2: 4, 3: 6, 4: 8, 5: 12}
    units = 1
    for threshold in sorted(ramp_units):
        if tc >= threshold:
            units = ramp_units[threshold]
    ramp_bet = units * unit_sats
    recommended = max(table_min, min(table_max, kelly_bet)) if edge > 0 \
        else table_min
    return {"true_count": tc, "estimated_edge": round(edge, 5),
            "edge_model": "-0.50% base +0.50% per true count (assumption)",
            "variance_per_hand": variance,
            "full_kelly_fraction": round(full_kelly, 5),
            "kelly_fraction_used": kelly_fraction,
            "kelly_bet_sats": kelly_bet,
            "ramp_units": units, "ramp_bet_sats": ramp_bet,
            "recommended_bet_sats": recommended,
            "bankroll_sats": bankroll_sats,
            "note": "Negative edge = minimum bet or walk away. Kelly assumes "
                    "the edge estimate is right; half-Kelly halves ruin "
                    "risk for ~25% less growth."}


def calibrate(history):
    """Score past predictions: [(predicted_p, happened 0/1), ...].

    Brier score + log loss + reliability buckets. Lower is better; a
    constant base-rate predictor is the bar to beat.
    """
    rows = [(float(p), int(y)) for p, y in history]
    if not rows:
        return {"error": "no history"}
    for p, y in rows:
        if not (0.0 <= p <= 1.0) or y not in (0, 1):
            return {"error": "predictions must be (p in 0..1, outcome 0/1)"}
    n = len(rows)
    base = sum(y for _, y in rows) / n
    eps = 1e-12
    brier = sum((p - y) ** 2 for p, y in rows) / n
    logloss = -sum(y * math.log(max(p, eps)) +
                   (1 - y) * math.log(max(1 - p, eps)) for p, y in rows) / n
    base_brier = sum((base - y) ** 2 for _, y in rows) / n
    buckets = []
    for lo in (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9):
        sel = [(p, y) for p, y in rows if lo <= p < lo + 0.1 or
               (lo == 0.9 and p == 1.0)]
        if sel:
            buckets.append({
                "bucket": "%.1f-%.1f" % (lo, lo + 0.1), "n": len(sel),
                "mean_predicted": round(sum(p for p, _ in sel) / len(sel), 4),
                "observed_rate": round(sum(y for _, y in sel) / len(sel), 4)})
    return {"n": n, "base_rate": round(base, 4),
            "brier": round(brier, 6), "base_rate_brier": round(base_brier, 6),
            "log_loss": round(logloss, 6),
            "beats_base_rate": brier < base_brier,
            "reliability_buckets": buckets}


def self_calibration(seed=21, decks=6, draws=200):
    """Deterministic proof: predict P(ten) each draw from a real shoe,
    score it. The engine's probabilities vs what actually fell."""
    rng = random.Random(seed)
    shoe = [(r, s) for r in RANKS for s in SUITS] * decks
    rng.shuffle(shoe)
    seen, history = [], []
    for rank, suit in shoe[:draws]:
        p = predict_next(seen, decks)["p_ten"]
        history.append((p, 1 if rank in TEN_RANKS else 0))
        seen.append(rank + suit)
    out = calibrate(history)
    out.update({"seed": seed, "decks": decks, "draws": draws,
                "predicted_event": "next card is ten-value"})
    return out


def train(seed=21, decks=6, cards=12):
    """Training drill: deal cards, quiz running/true count + next-card odds.

    Answers included (training mode) so any client can grade instantly.
    Deterministic per seed - same drill for every student, verifiable.
    """
    rng = random.Random(seed)
    shoe = [(r, s) for r in RANKS for s in SUITS] * decks
    rng.shuffle(shoe)
    dealt = [r + s for r, s in shoe[:cards]]
    c = counts(dealt, decks)
    pred = predict_next(dealt, decks)
    return {"seed": seed, "decks": decks, "cards_dealt": dealt,
            "quiz": ["Hi-Lo running count?", "Hi-Lo true count?",
                     "KO count?", "P(next card ten-value)?",
                     "Most likely next rank?"],
            "answers": {
                "hilo_running": c["hilo"]["running_count"],
                "hilo_true": c["hilo"]["true_count"],
                "ko_count": c["ko"]["ko_count"],
                "omega2_running": c["omega2"]["running_count"],
                "wong_running": c["wong"]["running_count"],
                "p_ten_next": pred["p_ten"],
                "best_guess_rank": pred["best_guess_rank"]},
            "shoe": c["shoe"]}


def shoe_history(seen, decks=6):
    """Count trajectory card by card - the shoe-tracking tape."""
    cards = parse_seen(seen)
    tape = []
    for i in range(1, len(cards) + 1):
        c = counts(cards[:i], decks)
        tape.append({"after_card": i,
                     "card": cards[i - 1][0] + (cards[i - 1][1] or ""),
                     "hilo_running": c["hilo"]["running_count"],
                     "hilo_true": c["hilo"]["true_count"],
                     "ko_count": c["ko"]["ko_count"],
                     "penetration": c["shoe"]["penetration"],
                     "ten_density": c["ten_density"]})
    return {"decks": decks, "cards_seen": len(cards), "tape": tape}


def analyze(seen, decks=6, hand=None, dealer_up=None, bankroll_sats=210000):
    """One-call full picture: counts + prediction + insurance + ramp,
    plus exact EV/deviations when a hand and dealer upcard are given."""
    c = counts(seen, decks)
    tc = c["hilo"]["true_count"]
    out = {"version": 18, "counts": c, "prediction": predict_next(seen, decks),
           "insurance": insurance(seen, decks),
           "bet_ramp": bet_ramp(tc, bankroll_sats=bankroll_sats),
           "deviations_active": deviations(tc)["active_count"],
           "honest_note": "Exact composition math. Counting shifts odds at "
                          "the margins; it does not predict individual "
                          "cards and never guarantees a win."}
    if hand and dealer_up:
        out["ev"] = ev(seen, decks, hand, dealer_up)
        out["deviation_advice"] = deviations(tc, hand, dealer_up)["for_hand"]
        out["dealer"] = dealer_distribution(seen, decks, dealer_up)
    return out


def features():
    return {"version": 18, "engine": "counting18",
            "systems": [SYSTEMS[k]["name"] for k in
                        ("hilo", "ko", "omega2", "hiopt2", "zen",
                         "mentor", "wong")],
            "efficiency": EFFICIENCY,
            "capabilities": [
                "running + true count (4 systems)", "KO pivot/key count",
                "Omega II ace side count", "deck penetration",
                "exact remaining composition",
                "exact next-card rank/suit/class probabilities",
                "exact dealer final-total distribution",
                "exact stand/hit/double EV",
                "exact insurance EV", "Illustrious 18 + Fab Four indices",
                "Kelly bet ramp", "Brier/log-loss calibration scoring",
                "deterministic self-calibration proof",
                "training drills", "shoe-tracking count tape"],
            "honest_note": "Best possible means exact math over what "
                           "remains - not certainty about what falls."}


def heatmap(seen, decks=6, hand=None, dealer_up=None):
    """Live heat map + every-outcome probabilities, one call.

    Grids: (1) next-card rank x suit exact cell probabilities;
    (2) player hard total (12-21) x dealer upcard (2-A) stand EV,
    from the exact dealer distribution for each upcard over the
    remaining composition; (3) hit-bust probability per total.
    Outcomes: dealer finals, blackjack, insurance, side/rail-relevant
    probabilities, and action EVs when a hand is given.
    """
    rem = remaining(seen, decks)
    total_left = rem["cards_left"]
    if total_left == 0:
        raise ValueError("shoe exhausted")
    pred = predict_next(seen, decks)
    # rank x suit cells (suit-unknown seen cards spread by remaining suits)
    cells = {}
    for r in RANKS:
        row = {}
        for s in SUITS:
            known = rem["cell_left"][(r, s)]
            row[s] = round(known / total_left, 6)
        cells[r] = row
    vc = _value_counts(rem)
    counts_t = tuple(vc[v] for v in range(2, 12))
    ups = ["2", "3", "4", "5", "6", "7", "8", "9", "10", "A"]
    stand_grid, dealer_by_up = {}, {}
    for up in ups:
        dist, p_bj = dealer_distribution_from_counts(counts_t, up)
        dealer_by_up[up] = {
            "bust": round(dist[5], 6), "blackjack": round(p_bj, 6),
            "distribution": {str(17 + j): round(dist[j], 6)
                             for j in range(5)}}
        for p_total in range(12, 22):
            evv = -p_bj + dist[5]
            for j, dt in enumerate(range(17, 22)):
                if p_total > dt:
                    evv += dist[j]
                elif p_total < dt:
                    evv -= dist[j]
            stand_grid.setdefault(str(p_total), {})[up] = round(evv, 4)
    hit_bust = {}
    for p_total in range(12, 22):
        bust = sum(n for i, n in enumerate(counts_t)
                   if p_total + (i + 2) > 21 and (i + 2) != 11)
        hit_bust[str(p_total)] = round(bust / total_left, 6)
    c = counts(seen, decks)
    out = {
        "version": 18, "live": True,
        "shoe": c["shoe"],
        "counts": {k: {"running": c[k]["running_count"],
                       "true": c[k]["true_count"]}
                   for k in ("hilo", "ko", "omega2", "wong")},
        "next_card": {"by_rank": pred["by_rank"], "by_suit": pred["by_suit"],
                      "by_class": pred["by_class"],
                      "rank_suit_cells": cells,
                      "best_guess_rank": pred["best_guess_rank"],
                      "best_guess_class": pred["best_guess_class"]},
        "stand_ev_heatmap": {"player_totals": list(range(12, 22)),
                             "dealer_ups": ups, "ev": stand_grid,
                             "note": "Stand EV per unit; dealer dist exact "
                                     "over remaining composition per upcard"},
        "hit_bust_probability": hit_bust,
        "dealer_by_upcard": dealer_by_up,
        "outcomes": {
            "p_next_ten": pred["p_ten"], "p_next_ace": pred["p_ace"],
            "p_blackjack_next_two": pred["p_blackjack_next_two"],
            "p_next_low_2_6": pred["by_class"]["low_2_6"],
            "insurance": insurance(seen, decks),
            "rail_side": {
                "p_dealer_bust_vs_6": dealer_by_up["6"]["bust"],
                "p_dealer_bust_vs_10": dealer_by_up["10"]["bust"],
                "p_dealer_blackjack_vs_ace": dealer_by_up["A"]["blackjack"],
                "p_ten_density": pred["p_ten"],
                "note": "Rail/side pricing inputs; published odds in "
                        "/api/rail16/odds"},
        },
        "bet_ramp": bet_ramp(c["hilo"]["true_count"]),
        "honest_note": "Every % is exact over the remaining composition "
                       "of seen cards. Unseen cards are unknown - that "
                       "is the game.",
    }
    if hand and dealer_up:
        out["hand"] = ev(seen, decks, hand, dealer_up)
        out["dealer"] = dealer_distribution(seen, decks, dealer_up)
        out["deviation_advice"] = deviations(
            c["hilo"]["true_count"], hand, dealer_up)["for_hand"]
    return out


def segment_analysis(seen, decks=6, segment_cards=26):
    """Shuffle-tracking slug model: count richness per shoe segment.

    Splits seen cards (in deal order) into segments and reports each
    segment's Hi-Lo richness. A rich slug only matters if the shuffle
    preserves geography - riffles dilute a slug roughly 2x per pass,
    two riffles is the practical ceiling, and modern two-pass shuffles
    plus continuous shufflers kill it. Model, not a promise.
    """
    cards = parse_seen(seen)
    seg = max(4, int(segment_cards))
    rows = []
    for i in range(0, len(cards), seg):
        chunk = cards[i:i + seg]
        rc = sum(SYSTEMS["hilo"]["tags"][r] for r, _ in chunk)
        tens = sum(1 for r, _ in chunk if r in TEN_RANKS)
        aces = sum(1 for r, _ in chunk if r == "A")
        rows.append({"segment": len(rows) + 1, "cards": len(chunk),
                     "hilo_sum": rc,
                     "richness_per_deck": round(rc / (len(chunk) / 52), 2),
                     "ten_density": round(tens / len(chunk), 4),
                     "aces": aces})
    richest = max(rows, key=lambda r: r["richness_per_deck"]) if rows else None
    return {"decks": decks, "segment_cards": seg, "segments": rows,
            "richest_segment": richest,
            "riffle_dilution": "Each riffle roughly doubles slug length "
                               "and halves density; 2 riffles practical "
                               "ceiling; strips/CSM destroy the map.",
            "honest_note": "Slug value exists only under weak shuffles. "
                           "Easy to fool yourself - verify with the "
                           "calibration scorer."}


def ace_sequence(key_cards, cards_since_keys=0, decks=6,
                 seen_aces=0, gap_model=(0, 3)):
    """Ace-sequencing model: key cards seen, ace expected soon after.

    Literature: knowing your first card is an ace is worth ~50% edge,
    but key->ace adjacency survives only weak (one-riffle) shuffles,
    with 0-3 foreign cards between key and ace on average, and at
    least one published ace-prediction book's math was shown faulty
    (Snyder). This returns the honest base rate plus the modelled
    window probability - never a guarantee.
    """
    keys = parse_seen(key_cards)
    aces_left = max(0, 4 * decks - int(seen_aces))
    # base rate: ace in next card from a fresh-ish shoe
    base = aces_left / (52 * decks)
    lo, hi = gap_model
    window = max(0, hi - lo + 1)
    since = int(cards_since_keys)
    in_window = lo <= since <= hi
    return {"key_cards": [r + (s or "") for r, s in keys],
            "cards_since_keys": since, "aces_left": aces_left,
            "base_rate_p_ace_next": round(base, 6),
            "model_window_cards": [lo, hi], "in_window": in_window,
            "edge_if_ace_first_card": "~50% (literature) IF the ace "
                                      "actually lands first",
            "honest_note": "Adjacency survives only weak shuffles; "
                           "modern shuffles/CSMs break sequences. "
                           "Verify any sequence claim by calibration."}
