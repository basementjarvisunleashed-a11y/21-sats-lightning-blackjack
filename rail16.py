#!/usr/bin/env python3
"""21 Sats v16 - rail/side-bet watcher features. Stdlib only.

Source of truth is server.py, not this file:
- Rail picks are exactly server RAIL_ODDS / _RAIL_PAYOUT:
  win 1.9x, lose 1.9x, blackjack 9.0x, bust 3.5x (total return
  including stake, floored). "win"/"lose" are the seat's main-game
  net > 0 / < 0; "bust" is the SEAT busting (all its hands > 21),
  not the dealer; "blackjack" is the seat's first two cards.
  There is NO push pick: a push (main net 0) refunds win/lose picks.
- Side bets are exactly server SIDE_BET_LABELS + side_bet_odds():
  same keys, same profit-odds paytables, same computed RTP/edge
  (payout = stake + floored profit). Do not invent numbers here;
  if server.py changes a paytable, change this table to match.

Status honesty: "live" means implemented AND reachable through the
server wiring that exists today (rail16 endpoints or the named
server endpoint in "where"). Everything else is "roadmap", however
much helper code exists in this module. Known wiring gaps in
server.py (not fixable from here): the /api/rail16/watcher handler
does not pass the caller's identity, so watcher() cannot attribute
rail bets to the caller until it does; the leaderboard handler
selects no ts/currency/seat, so weekly/currency-split/most-backed-
seat views cannot be served yet; watch-party codes are minted but
never persisted and there is no join handler (the lobby ignores
?party=), so joining a party does not exist yet; there is no
rail16 notifications endpoint or preference store (only generic
Web Push subscribe/test), so rail notifications are roadmap.
"""
import math
import secrets

# (id, category, name, status, where)
FEATURES = [
    ("rail16_001", "rail-core", "Spectator rail betting from lobby, no seat needed", "live", "/api/rail"),
    ("rail16_002", "rail-core", "Rail pick: seat wins (win)", "live", "/api/rail"),
    ("rail16_003", "rail-core", "Rail pick: seat loses (lose)", "live", "/api/rail"),
    ("rail16_004", "rail-core", "Rail pick: seat blackjack (blackjack)", "live", "/api/rail"),
    ("rail16_005", "rail-core", "Rail pick: seat busts (bust)", "live", "/api/rail"),
    ("rail16_006", "rail-core", "Rail win/lose picks refunded on push (no push pick)", "live", "/api/rail"),
    ("rail16_007", "rail-core", "Rail bet caps + responsible limits", "live", "/api/rail"),
    ("rail16_008", "rail-core", "Rail bet timer countdown", "roadmap", "/api/rail16"),
    ("rail16_009", "rail-core", "Rail auto-refund unplayed round", "live", "/api/rail"),
    ("rail16_010", "rail-core", "Rail bet history per watcher", "live", "/api/rail/history"),
    ("rail16_011", "side-bets", "Perfect Pairs published odds", "live", "/api/odds"),
    ("rail16_012", "side-bets", "21+3 published odds", "live", "/api/odds"),
    ("rail16_013", "side-bets", "Any Pair side bet", "live", "/api/odds"),
    ("rail16_014", "side-bets", "Hot 3 side bet", "live", "/api/odds"),
    ("rail16_015", "side-bets", "Bust It side bet", "live", "/api/odds"),
    ("rail16_016", "side-bets", "Dealer Pair side bet", "live", "/api/odds"),
    ("rail16_017", "side-bets", "Side bet RTP/edge calculator", "live", "/api/rail16/odds"),
    ("rail16_018", "side-bets", "Side bets combinable in one placement", "live", "/api/deal"),
    ("rail16_019", "side-bets", "Side bet per-bet cap (21-2100 sats)", "live", "/api/odds"),
    ("rail16_020", "side-bets", "Side bet result, odds and payout in seat state", "live", "/api/state"),
    ("rail16_021", "rail-variants", "Rail streak bet (next 3 rounds)", "roadmap", "/api/rail16"),
    ("rail16_022", "rail-variants", "Rail exact-total prediction", "roadmap", "/api/rail16"),
    ("rail16_023", "rail-variants", "Rail first-card colour prediction", "roadmap", "/api/rail16"),
    ("rail16_024", "rail-variants", "Rail over/under dealer total", "roadmap", "/api/rail16"),
    ("rail16_025", "rail-variants", "Rail insurance-watch bet", "roadmap", "/api/rail16"),
    ("rail16_026", "rail-variants", "Rail split-watch bet", "roadmap", "/api/rail16"),
    ("rail16_027", "rail-variants", "Rail double-down-watch bet", "roadmap", "/api/rail16"),
    ("rail16_028", "rail-variants", "Rail surrender-watch bet", "roadmap", "/api/rail16"),
    ("rail16_029", "rail-variants", "Rail jackpot-watch bet", "roadmap", "/api/rail16"),
    ("rail16_030", "rail-variants", "Rail free prediction (no sats)", "roadmap", "/api/rail16"),
    ("rail16_031", "leaderboards", "Rail leaderboard by net sats", "live", "/api/rail16/leaderboard"),
    ("rail16_032", "leaderboards", "Rail leaderboard by win rate", "live", "/api/rail16/leaderboard?kind=win_rate"),
    ("rail16_033", "leaderboards", "Side-bet leaderboard by net", "roadmap", "/api/rail16/leaderboard"),
    ("rail16_034", "leaderboards", "Side-bet leaderboard by biggest hit", "roadmap", "/api/rail16/leaderboard"),
    ("rail16_035", "leaderboards", "Weekly rail leaderboard", "roadmap", "/api/rail16/leaderboard"),
    ("rail16_036", "leaderboards", "Weekly side-bet leaderboard", "roadmap", "/api/rail16/leaderboard"),
    ("rail16_037", "leaderboards", "All-time watcher leaderboard", "roadmap", "/api/rail16/leaderboard"),
    ("rail16_038", "leaderboards", "Leaderboard movement arrows", "roadmap", "/api/rail16"),
    ("rail16_039", "leaderboards", "Own rank pinned row", "roadmap", "/api/rail16/leaderboard"),
    ("rail16_040", "leaderboards", "Leaderboard anti-collusion flags", "roadmap", "/api/rail16"),
    ("rail16_041", "watcher-xp", "Watcher XP for rail bets", "roadmap", "/api/rail16/watcher"),
    ("rail16_042", "watcher-xp", "Watcher XP for watching rounds", "roadmap", "/api/rail16/watcher"),
    ("rail16_043", "watcher-xp", "Watcher levels + titles", "live", "/api/rail16/watcher"),
    ("rail16_044", "watcher-xp", "Watcher streaks daily", "roadmap", "/api/rail16"),
    ("rail16_045", "watcher-xp", "Watcher win streak fire", "roadmap", "/api/rail16"),
    ("rail16_046", "watcher-xp", "Watcher badges (NIP-58 ready)", "roadmap", "/api/rail16/watcher"),
    ("rail16_047", "watcher-xp", "Watcher missions daily", "roadmap", "/api/rail16/watcher"),
    ("rail16_048", "watcher-xp", "Watcher missions weekly", "roadmap", "/api/rail16"),
    ("rail16_049", "watcher-xp", "Watcher season pass (earned)", "roadmap", "/api/rail16"),
    ("rail16_050", "watcher-xp", "Watcher profile card", "roadmap", "/api/rail16"),
    ("rail16_051", "watch-parties", "Watch party code minting (not persisted)", "live", "/api/rail16/party"),
    ("rail16_052", "watch-parties", "Watch party join by code", "roadmap", "/api/rail16/party"),
    ("rail16_053", "watch-parties", "Watch party chat", "roadmap", "/api/rail16"),
    ("rail16_054", "watch-parties", "Watch party shared picks", "roadmap", "/api/rail16"),
    ("rail16_055", "watch-parties", "Watch party leaderboard", "roadmap", "/api/rail16"),
    ("rail16_056", "watch-parties", "Watch party host controls", "roadmap", "/api/rail16"),
    ("rail16_057", "watch-parties", "Watch party invite via Nostr DM", "roadmap", "/api/rail16"),
    ("rail16_058", "watch-parties", "Watch party reactions", "roadmap", "/api/rail16"),
    ("rail16_059", "watch-parties", "Watch party recap card", "roadmap", "/api/rail16"),
    ("rail16_060", "watch-parties", "Watch party scheduled start", "roadmap", "/api/rail16"),
    ("rail16_061", "notifications", "Notify: round starting", "roadmap", "/api/rail16"),
    ("rail16_062", "notifications", "Notify: your rail bet settled", "roadmap", "/api/rail16"),
    ("rail16_063", "notifications", "Notify: streak at risk", "roadmap", "/api/rail16"),
    ("rail16_064", "notifications", "Notify: leaderboard overtaken", "roadmap", "/api/rail16"),
    ("rail16_065", "notifications", "Notify: watch party starting", "roadmap", "/api/rail16"),
    ("rail16_066", "notifications", "Notify: jackpot growing", "roadmap", "/api/rail16"),
    ("rail16_067", "notifications", "Notification quiet hours", "roadmap", "/api/rail16"),
    ("rail16_068", "notifications", "Notification per-table mute", "roadmap", "/api/rail16"),
    ("rail16_069", "notifications", "Web Push subscription (generic, not rail events)", "live", "/api/push/subscribe"),
    ("rail16_070", "notifications", "Nostr DM notifications", "roadmap", "/api/rail16"),
    ("rail16_071", "social-proof", "Rail picks signed on Nostr", "roadmap", "/api/rail16"),
    ("rail16_072", "social-proof", "Rail settlements in hash-chained ledger", "live", "/api/proof/verify-chain"),
    ("rail16_073", "social-proof", "Side-bet proof bundle", "roadmap", "/api/rail16"),
    ("rail16_074", "social-proof", "Watcher flex cards", "roadmap", "/api/rail16"),
    ("rail16_075", "social-proof", "Rail win share to X/Nostr", "roadmap", "/api/rail16"),
    ("rail16_076", "social-proof", "Public rail aggregates (leaderboard + sentiment)", "live", "/api/rail16/leaderboard"),
    ("rail16_077", "social-proof", "Table rail heat map", "roadmap", "/api/rail16"),
    ("rail16_078", "social-proof", "Crowd sentiment meter", "live", "/api/rail16/sentiment"),
    ("rail16_079", "social-proof", "Most-backed seat indicator", "roadmap", "/api/rail16/sentiment"),
    ("rail16_080", "social-proof", "Contrarian badge", "roadmap", "/api/rail16"),
    ("rail16_081", "safety-fair", "Rail/side responsible limits", "live", "/api/responsible"),
    ("rail16_082", "safety-fair", "Rail self-exclusion honoured", "live", "/api/responsible"),
    ("rail16_083", "safety-fair", "Reality check (generic session)", "live", "/api/responsible"),
    ("rail16_084", "safety-fair", "No rail bet on own seat (anti-collusion)", "live", "/api/rail"),
    ("rail16_085", "safety-fair", "Rail odds fixed published constants", "live", "/api/rail16/odds"),
    ("rail16_086", "safety-fair", "Rail settlement audit trail", "live", "/api/rail/history"),
    ("rail16_087", "safety-fair", "Side-bet house edge disclosed", "live", "/api/odds"),
    ("rail16_088", "safety-fair", "Watcher age/geo gate note", "roadmap", "/api/rail16"),
    ("rail16_089", "safety-fair", "Rail dispute proof export", "roadmap", "/api/rail16"),
    ("rail16_090", "safety-fair", "Fair-play verify (generic proof chain)", "live", "/api/proof/verify-chain"),
    ("rail16_091", "future", "Rail parlay builder", "roadmap", "/api/rail16"),
    ("rail16_092", "future", "Rail live cash-out", "roadmap", "/api/rail16"),
    ("rail16_093", "future", "Rail peer-to-peer matching", "roadmap", "/api/rail16"),
    ("rail16_094", "future", "Side-bet DLC settlement", "roadmap", "/api/rail16"),
    ("rail16_095", "future", "Rail hold-invoice escrow", "roadmap", "/api/rail16"),
    ("rail16_096", "future", "Rail BOLT12 payouts", "roadmap", "/api/rail16"),
    ("rail16_097", "future", "Rail tournament brackets", "roadmap", "/api/rail16"),
    ("rail16_098", "future", "Rail prediction markets", "roadmap", "/api/rail16"),
    ("rail16_099", "future", "Cross-table rail portfolio", "roadmap", "/api/rail16"),
    ("rail16_100", "future", "Rail AI commentary opt-in", "roadmap", "/api/rail16"),
]

MIN_SIDE_BET = 21
MAX_SIDE_BET = 2100
MIN_RAIL_BET = 21
MAX_RAIL_BET = 2100
RAIL_SEAT_CAP = 21000

# Mirrors server.py side_bet_odds() exactly: keys/labels from
# SIDE_BET_LABELS, "pays" strings and rtp/house_edge (4dp) from the
# computed paytables, payouts as (num, den) PROFIT odds.
_EXACT = "exact enumeration, fresh 6-deck shoe"
SIDE_BETS = {
    "pairs": {
        "name": "perfect pairs",
        "pays": "mixed 6:1, coloured 12:1, perfect 25:1",
        "payouts": {"mixed": (6, 1), "coloured": (12, 1), "perfect": (25, 1)},
        "rtp": 0.9389, "edge": 0.0611, "house_edge": 0.0611,
        "method": _EXACT, "settles": "at the deal",
    },
    "twentyone3": {
        "name": "21+3",
        "pays": "flush 5:1, straight 10:1, trips 30:1, "
                "straight flush 40:1, suited trips 100:1",
        "payouts": {"flush": (5, 1), "straight": (10, 1), "trips": (30, 1),
                    "straight_flush": (40, 1), "suited_trips": (100, 1)},
        "rtp": 0.9538, "edge": 0.0462, "house_edge": 0.0462,
        "method": _EXACT, "settles": "at the deal",
    },
    "any_pair": {
        "name": "any pair",
        "pays": "your pair or dealer's pair 11:2",
        "payouts": {"pair": (11, 2)},
        "rtp": 0.9259, "edge": 0.0741, "house_edge": 0.0741,
        "method": _EXACT, "settles": "round end (hole card public)",
    },
    "hot_3": {
        "name": "hot 3",
        "pays": "19 pays 1:1, 20 pays 2:1, 21 pays 5:1, "
                "suited 21 pays 25:1, three 7s pay 100:1 (ace=1)",
        "payouts": {"19": (1, 1), "20": (2, 1), "21": (5, 1),
                    "suited_21": (25, 1), "three_7s": (100, 1)},
        "rtp": 0.9323, "edge": 0.0677, "house_edge": 0.0677,
        "method": _EXACT, "settles": "at the deal",
    },
    "bust_it": {
        "name": "bust it",
        "pays": "dealer busts: 3 cards 3:2, 4 cards 3:1, 5 cards 6:1, "
                "6 cards 12:1, 7 cards 20:1, 8+ cards 40:1; "
                "void/refunded if dealer does not play out",
        "payouts": {"bust_3": (3, 2), "bust_4": (3, 1), "bust_5": (6, 1),
                    "bust_6": (12, 1), "bust_7": (20, 1), "bust_8_plus": (40, 1)},
        "rtp": 0.9487, "edge": 0.0513, "house_edge": 0.0513,
        "method": "infinite-deck dealer recursion (S17), conditional "
                  "on dealer playing out; P(dealer bust)=0.2825",
        "settles": "round end",
    },
    "dealer_pair": {
        "name": "dealer pair",
        "pays": "dealer's first two pair 23:2",
        "payouts": {"pair": (23, 2)},
        "rtp": 0.9244, "edge": 0.0756, "house_edge": 0.0756,
        "method": _EXACT, "settles": "round end (hole card public)",
    },
}

# Mirrors server.py RAIL_ODDS (total-return multipliers) and
# _RAIL_PAYOUT (exact fractions; payout = amount * num // den).
RAIL_PICKS = {"win": 1.9, "lose": 1.9, "blackjack": 9.0, "bust": 3.5}
_RAIL_PAYOUT = {"win": (19, 10), "lose": (19, 10),
                "blackjack": (9, 1), "bust": (7, 2)}
RAIL_PICK_MEANS = {
    "win": "seat's main-game net > 0 (side bets/insurance excluded)",
    "lose": "seat's main-game net < 0 (side bets/insurance excluded)",
    "blackjack": "seat's first two cards are blackjack",
    "bust": "seat busts (every seat hand over 21) - not the dealer",
}


def _int(value, default=0):
    if isinstance(value, bool):
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def features(cat=None, status=None):
    rows = [{"id": a, "category": b, "name": c, "status": d, "where": e}
            for a, b, c, d, e in FEATURES
            if (not cat or b == cat) and (not status or d == status)]
    return {
        "total": len(FEATURES),
        "live": sum(1 for f in FEATURES if f[3] == "live"),
        "roadmap": sum(1 for f in FEATURES if f[3] == "roadmap"),
        "features": rows,
        "note": "live = implemented and reachable through existing "
                "server wiring; roadmap = designed, not live. Counts "
                "are computed from the list, never asserted.",
    }


def rail_payout(pick, amount):
    """Total return incl. stake, floored - server _settle_rail_bets."""
    num, den = _RAIL_PAYOUT[pick]
    return _int(amount) * num // den


def odds(stake=100):
    stake = max(1, _int(stake, 100))
    side = {}
    for key, v in SIDE_BETS.items():
        # Profit odds: total return is stake + floored profit,
        # exactly server _side_payout.
        example = {p: stake + stake * num // den
                   for p, (num, den) in v["payouts"].items()}
        side[key] = {
            **v,
            "payouts": {p: [num, den] for p, (num, den) in v["payouts"].items()},
            "min_bet": MIN_SIDE_BET, "max_bet": MAX_SIDE_BET,
            "example_payouts": example,
            "example_profit": {p: total - stake for p, total in example.items()},
            "expected_return": round(stake * v["rtp"], 1),
        }
    return {
        "stake": stake,
        "side_bets": side,
        "rail_picks": {
            k: {"multiplier": m, "payout": rail_payout(k, stake),
                "profit": rail_payout(k, stake) - stake,
                "means": RAIL_PICK_MEANS[k]}
            for k, m in RAIL_PICKS.items()
        },
        "rail_limits": {"min_bet": MIN_RAIL_BET, "max_bet": MAX_RAIL_BET,
                        "seat_cap": RAIL_SEAT_CAP},
        "note": "Matches server side_bet_odds() / RAIL_ODDS. Side-bet "
                "payouts are profit odds (stake + floored profit); rail "
                "multipliers are total return incl. stake, floored. "
                "No push pick: push refunds win/lose. Bust-it RTP is "
                "as server publishes it (void refunds excluded). "
                "Odds are fixed constants, not stored per bet. "
                "Play sats; only way real sats run is dealer Bitcoin node (Core RPC verified) + LND (direct REST verified) locally - absolutely no exceptions server-side.",
    }


def _row_payout(row, amount):
    """Settled total return for a won row. Trust a stored payout;
    derive it from the pick only when the row carries none."""
    payout = _int(row.get("payout"), 0)
    if payout > 0:
        return payout
    pick = row.get("pick")
    if pick in _RAIL_PAYOUT:
        return rail_payout(pick, amount)
    return payout


def leaderboard(rows, kind="rail", bettor=None, window_days=None,
                now=None, limit=50):
    """Rail leaderboard from rail_bets rows (bettor/status/amount/
    payout/pick, optionally ts).

    Only settled won/lost rows count toward bets/staked/returned/
    net/win_rate. Pending rows are reported separately and never
    drag net down; refunded rows (push/unplayed) are excluded from
    win_rate and staked, reported separately. There is no side-bet
    row source, so kind=side* is honestly unsupported rather than
    rail data relabelled. Weekly needs ts on rows (the current
    server handler does not select it).
    """
    kind = str(kind or "rail").strip().lower()
    if kind in ("side", "side_bet", "side-bets", "side_bets"):
        return {"kind": kind, "supported": False, "leaderboard": [],
                "note": "No side-bet rows reach rail16 (side results "
                        "live in seat state, not a bettor table); "
                        "side-bet leaderboard is roadmap."}
    if kind == "weekly":
        kind, window_days = "rail", window_days or 7
    if kind not in ("rail", "net", "win_rate", "biggest_hit"):
        return {"kind": kind, "supported": False, "leaderboard": [],
                "note": "kind must be rail, net, win_rate or biggest_hit "
                        "(side-bet kinds are roadmap)."}
    rows = list(rows or [])
    if window_days:
        if not any(r.get("ts") for r in rows):
            return {"kind": kind, "supported": False, "leaderboard": [],
                    "note": "Weekly/windowed leaderboard needs ts on "
                            "rows; the server handler does not select "
                            "it yet. Roadmap until wired."}
        import time as _time
        cutoff = _int(now, int(_time.time())) - int(window_days) * 86400
        rows = [r for r in rows if _int(r.get("ts"), 0) >= cutoff]

    agg = {}
    for r in rows:
        b = r.get("bettor") or "guest"
        a = agg.setdefault(b, {"bettor": b, "bets": 0, "wins": 0,
                               "losses": 0, "staked": 0, "returned": 0,
                               "pending": 0, "pending_staked": 0,
                               "refunded": 0, "biggest_hit": 0})
        amount = max(0, _int(r.get("amount"), 0))
        status = str(r.get("status") or "pending").lower()
        if status == "won":
            payout = _row_payout(r, amount)
            a["bets"] += 1
            a["wins"] += 1
            a["staked"] += amount
            a["returned"] += payout
            a["biggest_hit"] = max(a["biggest_hit"], payout - amount)
        elif status == "lost":
            a["bets"] += 1
            a["losses"] += 1
            a["staked"] += amount
            # A lost row returns 0 whatever stray payout it carries.
        elif status == "refunded":
            a["refunded"] += 1
        else:  # pending or unknown: not settled, never counted as a loss
            a["pending"] += 1
            a["pending_staked"] += amount

    out = []
    for a in agg.values():
        a["settled"] = a["bets"]
        a["net"] = a["returned"] - a["staked"]
        a["win_rate"] = round(a["wins"] / a["bets"], 3) if a["bets"] else 0
        a["you"] = bettor is not None and a["bettor"] == bettor
        out.append(a)
    if kind == "win_rate":
        out.sort(key=lambda x: (-x["win_rate"], -x["net"], -x["bets"],
                                str(x["bettor"])))
    elif kind == "biggest_hit":
        out.sort(key=lambda x: (-x["biggest_hit"], -x["net"],
                                str(x["bettor"])))
    else:
        out.sort(key=lambda x: (-x["net"], -x["win_rate"], -x["bets"],
                                str(x["bettor"])))
    for i, a in enumerate(out, 1):
        a["rank"] = i
    you = next((a for a in out if a["you"]), None)
    return {
        "kind": kind, "supported": True,
        "leaderboard": out[:max(1, _int(limit, 50))],
        "you": you,
        "rows_considered": len(rows),
        "note": "Settled won/lost only in net/win_rate; pending and "
                "refunded reported separately. Rows are ranked as "
                "passed (server handler selects latest 500, no "
                "currency split, so play/real may mix).",
    }


def watcher(rows, rounds_watched=0, bettor=None, player=None):
    """Watcher XP for ONE caller. Identity is explicit: pass
    bettor=/player= (the server handler must pass current_player).
    Without identity, nobody's bets are attributed to the caller -
    the previous behaviour credited the top leaderboard bettor.
    rounds_watched is caller-supplied; the server does not track
    watching yet, so that XP is self-reported."""
    identity = bettor if bettor is not None else player
    rounds = max(0, _int(rounds_watched, 0))
    mine = [r for r in (rows or [])
            if identity is not None and r.get("bettor") == identity]
    placed = len(mine)
    wins = sum(1 for r in mine
               if str(r.get("status") or "").lower() == "won")
    pending = sum(1 for r in mine
                  if str(r.get("status") or "pending").lower()
                  not in ("won", "lost", "refunded"))
    xp = rounds * 5 + placed * 10 + wins * 25
    level = 1 + int(math.sqrt(xp / 100)) if xp else 1
    badges = []
    if placed >= 1:
        badges.append("First Rail")
    if wins >= 5:
        badges.append("Sharp Watcher")
    if rounds >= 50:
        badges.append("Rail Regular")
    return {
        "bettor": identity,
        "identity_known": identity is not None,
        "bets": placed, "wins": wins, "pending": pending,
        "rounds_watched": rounds,
        "xp": xp, "level": level,
        "title": ["Railbird", "Watcher", "Sharp", "Rail Shark",
                  "Legend"][min(level - 1, 4)],
        "badges": badges,
        "missions": [
            {"name": "Watch 5 rounds", "progress": min(rounds, 5), "goal": 5},
            {"name": "Place 3 rail bets",
             "progress": min(placed, 3) if identity is not None else 0,
             "goal": 3},
        ],
        "note": ("XP from your own rail rows plus caller-supplied "
                 "rounds watched (watching is not tracked server-side)."
                 if identity is not None else
                 "Caller identity not supplied by the server handler, "
                 "so no rail bets are attributed; XP is rounds-only. "
                 "Handler must pass current_player as bettor=."),
    }


_PARTY_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # 32, no lookalikes


def party(host="guest"):
    """Mint an unpredictable watch-party code. NOT persisted: the
    server stores nothing and has no join handler, so the code
    joins nothing yet. To make parties real, server.py must store
    code -> {host, members, created} (kv/db) and add a join
    endpoint; until then this is code minting only, labelled so."""
    host = str(host or "guest").strip()[:64] or "guest"
    # 10 chars x 5 bits = 50 bits from the CSPRNG; the old code was
    # sha256(host + current second), guessable by anyone who knew
    # the host name and roughly when the code was minted.
    code = "".join(secrets.choice(_PARTY_ALPHABET) for _ in range(10))
    return {
        "code": code, "host": host,
        "join": "/lobby?party=" + code,
        "persisted": False, "join_supported": False,
        "note": "Code minted only - not stored, and there is no "
                "server join handler yet (lobby ignores ?party=). "
                "Do not advertise join/shared picks/party leaderboard "
                "until server.py persists parties and adds join.",
    }


def party_join(code, guest="guest"):
    """Honest stub: joining does not exist until the server
    persists parties. Never pretend a code was accepted."""
    return {"ok": False, "supported": False,
            "code": str(code or "").strip().upper()[:16],
            "note": "Watch-party join is roadmap: codes are not "
                    "persisted and no join handler exists server-side."}


def notifications():
    """Honest stub: no rail16 notifications endpoint or prefs
    store exists. Generic Web Push subscribe/test exists in
    server.py (/api/push/*) but fires no rail events."""
    return {"supported": False, "endpoint": None,
            "generic_web_push": "/api/push/subscribe",
            "events": [],
            "note": "Rail notifications (round starting, bet settled, "
                    "streak, overtaken, party, jackpot), quiet hours, "
                    "per-table mute and Nostr DM notifications are "
                    "roadmap. Only generic Web Push subscription is live."}


def sentiment(rows):
    """Crowd sentiment from PENDING rail money by pick (settled
    history is not crowd sentiment). by_seat is included only when
    rows carry seat_index/seat - the current server handler does
    not select it, so most-backed-seat stays roadmap."""
    by, by_seat, total, settled = {}, {}, 0, 0
    for r in rows or []:
        status = str(r.get("status") or "pending").lower()
        if status in ("won", "lost", "refunded"):
            settled += 1
            continue
        amount = max(0, _int(r.get("amount"), 0))
        pick = r.get("pick") or "?"
        by[pick] = by.get(pick, 0) + amount
        total += amount
        seat = r.get("seat_index", r.get("seat"))
        if seat is not None:
            by_seat[str(seat)] = by_seat.get(str(seat), 0) + amount
    return {
        "total_staked": total,
        "sentiment": {k: round(v / total, 3) for k, v in by.items()}
                     if total else {},
        "by_pick_staked": by,
        "by_seat_staked": by_seat,
        "settled_rows_excluded": settled,
        "note": "Pending rail bets only; settled/refunded rows excluded."
                + ("" if by_seat else
                   " No seat on rows as passed, so no most-backed-seat view."),
    }
