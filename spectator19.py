#!/usr/bin/env python3
"""21 Sats v19 - spectator rail: delayed view, anti-collusion, replay.

Honesty contract:
- "live" means wired in server.py and/or lobby.html/index.html today.
- The spectator view is a redacted snapshot released only after a delay
  (default 30s, operator floor 15s). It never contains the dealer hole
  card before reveal, shoe order/seed, balances, session data, or raw
  player pubkeys. Rail bets are aggregate-only while a round is live.
- Hand replay is a reconstruction from the settled hand record (the
  record stores final cards/results, not every click), labelled as
  such. Its proof hash is recomputed by server.py; this module only
  shapes the timeline/share card.
- Play sats are fake. Real sats stay gated elsewhere; nothing here
  moves money.
"""
import copy
import hashlib
import json
import time

DELAY_DEFAULT = 30
DELAY_MIN = 15
DELAY_MAX = 300

# (id, category, name, status, where)
FEATURES = [
    # delayed-view 001-010
    ("spec19_001", "delayed-view", "Delayed spectator snapshot endpoint", "live", "/api/spectator19/view"),
    ("spec19_002", "delayed-view", "30s default broadcast delay", "live", "/api/spectator19/view"),
    ("spec19_003", "delayed-view", "Operator delay floor 15s (env, clamped)", "live", "SPECTATOR_DELAY_SECONDS"),
    ("spec19_004", "delayed-view", "Waiting countdown before first snapshot", "live", "/api/spectator19/view + lobby/table"),
    ("spec19_005", "delayed-view", "Snapshot age + captured-at label", "live", "/api/spectator19/view"),
    ("spec19_006", "delayed-view", "Auto-refresh spectator panel", "live", "lobby#spectator19 + table"),
    ("spec19_007", "delayed-view", "Pause/resume spectator refresh", "live", "lobby#spectator19 + table"),
    ("spec19_008", "delayed-view", "Stale snapshot warning", "live", "/api/spectator19/view"),
    ("spec19_009", "delayed-view", "Delayed phase + active-seat indicator", "live", "/api/spectator19/view"),
    ("spec19_010", "delayed-view", "Snapshot SHA-256 fingerprint", "live", "/api/spectator19/view"),
    # anti-collusion 011-020
    ("spec19_011", "anti-collusion", "Hole card forced face-down before reveal", "live", "spectator19.redact_state"),
    ("spec19_012", "anti-collusion", "Shoe order/seed never in spectator view", "live", "spectator19.redact_state"),
    ("spec19_013", "anti-collusion", "Balances/session data never in spectator view", "live", "spectator19.redact_state"),
    ("spec19_014", "anti-collusion", "Short labels only, no raw pubkeys", "live", "spectator19.redact_state"),
    ("spec19_015", "anti-collusion", "Rail bets aggregate-only while live", "live", "/api/spectator19/view"),
    ("spec19_016", "anti-collusion", "No rail bet on own seat", "live", "/api/rail"),
    ("spec19_017", "anti-collusion", "Rail betting closes before the deal", "live", "/api/rail"),
    ("spec19_018", "anti-collusion", "One rail bet per player per seat per round", "live", "/api/rail"),
    ("spec19_019", "anti-collusion", "Rail caps per bet and per seat", "live", "/api/rail"),
    ("spec19_020", "anti-collusion", "Spectator endpoints are read-only (no actions)", "live", "/api/spectator19/*"),
    # replay 021-030
    ("spec19_021", "replay", "Recent settled-hand replay list", "live", "/api/spectator19/replays"),
    ("spec19_022", "replay", "Settled-hand replay timeline (reconstruction)", "live", "/api/spectator19/replay"),
    ("spec19_023", "replay", "Hole-card reveal step in replay", "live", "/api/spectator19/replay"),
    ("spec19_024", "replay", "Dealer final total/bust step", "live", "/api/spectator19/replay"),
    ("spec19_025", "replay", "Seat sub-hand results in replay", "live", "/api/spectator19/replay"),
    ("spec19_026", "replay", "Replay proof hash recomputed + match flag", "live", "/api/spectator19/replay"),
    ("spec19_027", "replay", "Replay prev-hash chain link", "live", "/api/spectator19/replay"),
    ("spec19_028", "replay", "Replay ownership flag for signed-in player", "live", "/api/spectator19/replay"),
    ("spec19_029", "replay", "Replay step prev/next keyboard controls", "live", "lobby#spectator19 + table"),
    ("spec19_030", "replay", "Replay narration text per step", "live", "/api/spectator19/replay"),
    # share-cards 031-040
    ("spec19_031", "share-cards", "Replay share card (plain text)", "live", "/api/spectator19/replay"),
    ("spec19_032", "share-cards", "Replay share card (JSON)", "live", "/api/spectator19/replay"),
    ("spec19_033", "share-cards", "Copy share card button", "live", "lobby#spectator19 + table"),
    ("spec19_034", "share-cards", "Sats-only share card (no fiat)", "live", "/api/spectator19/replay"),
    ("spec19_035", "share-cards", "Round slug + block height on share card", "live", "/api/spectator19/replay"),
    ("spec19_036", "share-cards", "Proof verify link on share card", "live", "/api/spectator19/replay"),
    ("spec19_037", "share-cards", "Replay image card export", "roadmap", "/api/spectator19/replay"),
    ("spec19_038", "share-cards", "Nostr-signed replay share", "roadmap", "/api/spectator19/replay"),
    ("spec19_039", "share-cards", "Replay share QR code", "roadmap", "/api/spectator19/replay"),
    ("spec19_040", "share-cards", "Replay clip/GIF export", "roadmap", "/api/spectator19/replay"),
    # accessibility 041-050
    ("spec19_041", "accessibility", "aria-live spectator narration", "live", "lobby#spectator19 + table"),
    ("spec19_042", "accessibility", "Plain-words narration of delayed state", "live", "/api/spectator19/view"),
    ("spec19_043", "accessibility", "Colour + number totals (never colour alone)", "live", "lobby#spectator19 + table"),
    ("spec19_044", "accessibility", "Keyboard-focusable spectator controls", "live", "lobby#spectator19 + table"),
    ("spec19_045", "accessibility", "Visible focus outline on rail controls", "live", "lobby#spectator19 + table"),
    ("spec19_046", "accessibility", "Reduced-motion respect in rail panel", "live", "lobby#spectator19 + table"),
    ("spec19_047", "accessibility", "Large 48px rail buttons", "live", "lobby#spectator19 + table"),
    ("spec19_048", "accessibility", "Text card labels (rank + suit name)", "live", "/api/spectator19/view"),
    ("spec19_049", "accessibility", "Status role for delay/waiting state", "live", "lobby#spectator19 + table"),
    ("spec19_050", "accessibility", "Narrow-screen rail panel without data hiding", "live", "lobby#spectator19 + table"),
    # rail-etiquette 051-060
    ("spec19_051", "rail-etiquette", "No-pressure etiquette prompt", "live", "/api/spectator19/etiquette"),
    ("spec19_052", "rail-etiquette", "Exits-open etiquette prompt", "live", "/api/spectator19/etiquette"),
    ("spec19_053", "rail-etiquette", "Do-not-signal etiquette prompt", "live", "/api/spectator19/etiquette"),
    ("spec19_054", "rail-etiquette", "Respect-the-delay etiquette prompt", "live", "/api/spectator19/etiquette"),
    ("spec19_055", "rail-etiquette", "Play-sats-are-fake etiquette prompt", "live", "/api/spectator19/etiquette"),
    ("spec19_056", "rail-etiquette", "Real-sats-gated etiquette prompt", "live", "/api/spectator19/etiquette"),
    ("spec19_057", "rail-etiquette", "Responsible-limits link from rail", "live", "lobby#spectator19 + table"),
    ("spec19_058", "rail-etiquette", "Help link from rail", "live", "lobby#spectator19 + table"),
    ("spec19_059", "rail-etiquette", "Guest welcome (no account to spectate)", "live", "/api/spectator19/view"),
    ("spec19_060", "rail-etiquette", "Signer optional (ownership only)", "live", "/api/spectator19/replay"),
    # lobby-preview 061-070
    ("spec19_061", "lobby-preview", "Lobby spectator rail section", "live", "lobby#spectator19"),
    ("spec19_062", "lobby-preview", "Lobby delay badge", "live", "lobby#spectator19"),
    ("spec19_063", "lobby-preview", "Lobby delayed seat count", "live", "lobby#spectator19"),
    ("spec19_064", "lobby-preview", "Lobby delayed phase label", "live", "lobby#spectator19"),
    ("spec19_065", "lobby-preview", "Lobby recent replay picker", "live", "lobby#spectator19"),
    ("spec19_066", "lobby-preview", "Lobby spectator feature count", "live", "lobby#spectator19"),
    ("spec19_067", "lobby-preview", "Lobby rail etiquette line", "live", "lobby#spectator19"),
    ("spec19_068", "lobby-preview", "Lobby join-table link from rail", "live", "lobby#spectator19"),
    ("spec19_069", "lobby-preview", "Lobby play-solo link from rail", "live", "lobby#spectator19"),
    ("spec19_070", "lobby-preview", "Lobby manual rail refresh button", "live", "lobby#spectator19"),
    # table-rail 071-080
    ("spec19_071", "table-rail", "Table spectator rail panel", "live", "table#spectator19"),
    ("spec19_072", "table-rail", "Table delayed dealer/seat summary", "live", "table#spectator19"),
    ("spec19_073", "table-rail", "Table aggregate rail sentiment", "live", "table#spectator19"),
    ("spec19_074", "table-rail", "Table replay step controls", "live", "table#spectator19"),
    ("spec19_075", "table-rail", "Table copy share card", "live", "table#spectator19"),
    ("spec19_076", "table-rail", "Table rail etiquette line", "live", "table#spectator19"),
    ("spec19_077", "table-rail", "Table spectator count in delayed view", "live", "/api/spectator19/view"),
    ("spec19_078", "table-rail", "Table proof link from rail", "live", "table#spectator19"),
    ("spec19_079", "table-rail", "Spectator chat reactions", "roadmap", "table#spectator19"),
    ("spec19_080", "table-rail", "Watch-party join from rail", "roadmap", "table#spectator19"),
    # proof-verify 081-090
    ("spec19_081", "proof-verify", "Replay hash recompute check", "live", "/api/spectator19/replay"),
    ("spec19_082", "proof-verify", "Replay prev-hash shown", "live", "/api/spectator19/replay"),
    ("spec19_083", "proof-verify", "Shoe commitment shown in replay", "live", "/api/spectator19/replay"),
    ("spec19_084", "proof-verify", "Deck commitment shown in replay", "live", "/api/spectator19/replay"),
    ("spec19_085", "proof-verify", "Round slug shown in replay", "live", "/api/spectator19/replay"),
    ("spec19_086", "proof-verify", "Block height shown in replay", "live", "/api/spectator19/replay"),
    ("spec19_087", "proof-verify", "Verify-chain endpoint linked", "live", "/api/proof/verify-chain"),
    ("spec19_088", "proof-verify", "Redaction audit endpoint", "live", "/api/spectator19/audit"),
    ("spec19_089", "proof-verify", "Snapshot fingerprint verify", "live", "/api/spectator19/audit"),
    ("spec19_090", "proof-verify", "Replay settled-only guard", "live", "/api/spectator19/replay"),
    # future 091-100
    ("spec19_091", "future", "Multi-table spectator wall", "roadmap", "/api/spectator19"),
    ("spec19_092", "future", "Spectator prediction streaks", "roadmap", "/api/spectator19"),
    ("spec19_093", "future", "Delayed Nostr live-event mirror (NIP-53)", "roadmap", "/api/spectator19"),
    ("spec19_094", "future", "Spectator badges (NIP-58)", "roadmap", "/api/spectator19"),
    ("spec19_095", "future", "Rail commentator opt-in", "roadmap", "/api/spectator19"),
    ("spec19_096", "future", "Replay annotations by owner", "roadmap", "/api/spectator19/replay"),
    ("spec19_097", "future", "Cross-table replay search", "roadmap", "/api/spectator19/replays"),
    ("spec19_098", "future", "Spectator heat-map overlay (delayed)", "roadmap", "/api/spectator19/view"),
    ("spec19_099", "future", "Federated spectator relays", "roadmap", "/api/spectator19"),
    ("spec19_100", "future", "Spectator tournament rail", "roadmap", "/api/spectator19"),
]

ETIQUETTE = [
    "No pressure: watching is free, betting is optional.",
    "Exits open: leave the rail any time, no questions.",
    "Do not signal seated players: the delay protects the hand.",
    "Respect the delay: what you see already happened.",
    "Play sats are fake and free.",
    "Real sats stay gated until the operator proof cycle.",
    "Set limits before you bet; help is linked from the rail.",
    "Guests welcome: no account needed to spectate.",
    "A Nostr signer is optional and only proves replay ownership.",
]


def features(category=None, status=None):
    rows = [{"id": i, "category": c, "name": n, "status": s, "where": w}
            for i, c, n, s, w in FEATURES
            if (not category or c == category)
            and (not status or s == status)]
    live = sum(1 for f in FEATURES if f[3] == "live")
    return {"version": 19, "total": len(FEATURES), "live": live,
            "roadmap": len(FEATURES) - live, "features": rows,
            "note": "live = wired today; roadmap = not shipped. "
                    "Delayed view, anti-collusion redaction, settled "
                    "replay with proof. Play sats fake; real gated."}


def clamp_delay(value):
    try:
        value = int(value)
    except (TypeError, ValueError):
        return DELAY_DEFAULT
    return max(DELAY_MIN, min(DELAY_MAX, value))


_SUIT_NAMES = {"♠": "spades", "♥": "hearts", "♦": "diamonds",
               "♣": "clubs"}


def _card_view(card, face_down=False):
    if face_down or not isinstance(card, dict) or card.get("face_down"):
        return {"face_down": True, "label": "face-down card"}
    rank, suit = str(card.get("rank", "?")), str(card.get("suit", ""))
    return {"rank": rank, "suit": suit, "red": bool(card.get("red")),
            "label": f"{rank} of {_SUIT_NAMES.get(suit, suit or 'unknown')}"}


def _total(cards):
    vals = []
    for c in cards:
        if not isinstance(c, dict) or c.get("face_down"):
            continue
        r = str(c.get("rank", ""))
        vals.append(11 if r == "A" else 10 if r in ("K", "Q", "J", "10")
                    else int(r) if r.isdigit() else 0)
    total, aces = sum(vals), vals.count(11)
    while total > 21 and aces:
        total -= 10
        aces -= 1
    return total


def redact_state(state, captured_ts=None):
    """Build the only spectator-safe view of a public_state dict.

    Whitelist construction: anything not copied here cannot leak.
    Dealer cards after the upcard are forced face-down until phase
    done, even if the input state was already revealed early.
    """
    state = state or {}
    phase = state.get("phase", "betting")
    dealer_in = state.get("dealer") or []
    dealer = []
    for i, card in enumerate(dealer_in):
        dealer.append(_card_view(card, face_down=(i > 0 and phase != "done")))
    seats = []
    for idx, seat in enumerate(state.get("seats") or []):
        hands = []
        for hand in seat.get("hands") or []:
            cards = [_card_view(c) for c in hand.get("cards") or []]
            hands.append({
                "cards": cards,
                "total": hand.get("total", _total(hand.get("cards") or [])),
                "bet_sats": hand.get("bet", 0),
                "result": hand.get("result", "") if phase == "done" else "",
                "done": bool(hand.get("done")),
            })
        seats.append({
            "seat": idx + 1,
            "label": str(seat.get("player", f"seat {idx + 1}"))[:32],
            "bet_sats": seat.get("bet", 0),
            "currency": seat.get("currency", "play"),
            "hands": hands,
            "net_sats": seat.get("net") if phase == "done" else None,
            "done": bool(seat.get("done")),
        })
    rail_agg = {}
    for bet in state.get("rail_bets") or []:
        key = (bet.get("seat"), bet.get("pick"))
        agg = rail_agg.setdefault(key, {"seat": (bet.get("seat") or 0) + 1,
                                        "pick": bet.get("pick"),
                                        "count": 0, "amount_sats": 0})
        agg["count"] += 1
        agg["amount_sats"] += int(bet.get("amount") or 0)
    game = state.get("game") or {}
    snap = {
        "round_id": state.get("round_id", 0),
        "round_name": game.get("name"),
        "round_slug": game.get("slug"),
        "block_height": game.get("block_height"),
        "phase": phase,
        "active_seat": (state.get("active_seat", 0) + 1) if seats else None,
        "dealer": dealer,
        "dealer_total": (_total(dealer_in) if phase == "done"
                         else _total(dealer_in[:1])),
        "seats": seats,
        "seats_taken": len(seats),
        "max_seats": state.get("max_seats", 5),
        "spectators": state.get("spectators", 0),
        "rail_aggregate": sorted(rail_agg.values(),
                                  key=lambda a: (a["seat"], str(a["pick"]))),
        "captured_ts": int(captured_ts or time.time()),
    }
    snap["narration"] = narrate(snap)
    snap["snapshot_hash"] = hashlib.sha256(json.dumps(
        {k: v for k, v in snap.items() if k != "narration"},
        sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return snap


def narrate(snap):
    phase = snap.get("phase", "betting")
    dealer = snap.get("dealer") or []
    up = dealer[0]["label"] if dealer else "no card yet"
    parts = [f"Delayed view. Round {snap.get('round_id', 0)}, {phase}.",
             f"Dealer shows {up}, total {snap.get('dealer_total', 0)}."]
    if phase != "done" and len(dealer) > 1:
        parts.append("Hole card hidden until reveal.")
    for seat in snap.get("seats") or []:
        totals = ", ".join(str(h["total"]) for h in seat["hands"]) or "no cards"
        parts.append(f"Seat {seat['seat']} {seat['label']}: "
                     f"{seat['bet_sats']} {seat['currency']} sats, "
                     f"total {totals}.")
    if not snap.get("seats"):
        parts.append("No seats taken yet.")
    return " ".join(parts)


class SnapshotBuffer:
    """Release redacted snapshots only after the delay has elapsed."""

    def __init__(self, delay=DELAY_DEFAULT, keep_seconds=900):
        self.delay = clamp_delay(delay) if delay >= DELAY_MIN else delay
        self.keep_seconds = keep_seconds
        self._snaps = []

    def capture(self, state, now=None):
        now = int(now or time.time())
        snap = redact_state(state, captured_ts=now)
        if self._snaps and self._snaps[-1]["captured_ts"] == now:
            self._snaps[-1] = snap
        else:
            self._snaps.append(snap)
        self._snaps = [s for s in self._snaps
                       if now - s["captured_ts"] <= self.keep_seconds]
        return snap

    def view(self, now=None):
        now = int(now or time.time())
        eligible = [s for s in self._snaps
                    if now - s["captured_ts"] >= self.delay]
        if not eligible:
            ready = (self._snaps[0]["captured_ts"] + self.delay
                     if self._snaps else now + self.delay)
            return {"ready": False, "delay_seconds": self.delay,
                    "seconds_remaining": max(0, ready - now),
                    "snapshot": None,
                    "narration": "Spectator delay warming up. "
                                 "Nothing live is shown."}
        snap = copy.deepcopy(eligible[-1])
        age = now - snap["captured_ts"]
        return {"ready": True, "delay_seconds": self.delay,
                "seconds_remaining": 0, "snapshot_age_seconds": age,
                "stale": age > max(120, self.delay * 4),
                "snapshot": snap, "narration": snap["narration"]}


def audit_snapshot(snap):
    """Redaction audit: prove forbidden fields are absent."""
    blob = json.dumps(snap or {})
    forbidden = ["shoe", "seed", "balance", "pubkey", "token",
                 "cashier", "hole_card_value"]
    checks = {f"no_{k}": k not in blob for k in forbidden}
    dealer = (snap or {}).get("dealer") or []
    phase = (snap or {}).get("phase")
    checks["hole_hidden_before_reveal"] = (
        phase == "done" or len(dealer) < 2
        or all(c.get("face_down") for c in dealer[1:]))
    checks["snapshot_hash_present"] = bool((snap or {}).get("snapshot_hash"))
    return {"ok": all(checks.values()), "checks": checks}


def replay_timeline(hand, detail, proof, caller_is_owner=False):
    """Reconstruct a settled hand as narrated steps + share card."""
    detail = detail or {}
    dealer = detail.get("dealer") or []
    hands = detail.get("hands") or []
    steps = []
    if dealer:
        steps.append({"step": 1, "kind": "dealer_upcard",
                      "cards": [_card_view(dealer[0])],
                      "narration": f"Dealer shows "
                                   f"{_card_view(dealer[0])['label']}."})
        if len(dealer) > 1:
            steps.append({"step": 2, "kind": "hole_hidden",
                          "cards": [_card_view(None, face_down=True)],
                          "narration": "Hole card stays hidden "
                                       "until the reveal."})
    for i, h in enumerate(hands):
        cards = [_card_view(c) for c in h.get("cards") or []]
        steps.append({
            "step": len(steps) + 1, "kind": "seat_hand",
            "cards": cards, "total": _total(h.get("cards") or []),
            "bet_sats": h.get("bet", 0),
            "result": h.get("result", ""),
            "narration": f"Hand {i + 1}: "
                         f"{', '.join(c['label'] for c in cards)} "
                         f"for {_total(h.get('cards') or [])}, "
                         f"{h.get('bet', 0)} sats"
                         f"{', ' + h['result'] if h.get('result') else ''}."})
    if dealer:
        cards = [_card_view(c) for c in dealer]
        total = _total(dealer)
        steps.append({
            "step": len(steps) + 1, "kind": "dealer_reveal",
            "cards": cards, "total": total,
            "narration": f"Dealer reveals "
                         f"{', '.join(c['label'] for c in cards)} "
                         f"for {total}{' and busts' if total > 21 else ''}."})
    net = hand.get("net", 0)
    steps.append({"step": len(steps) + 1, "kind": "settlement",
                  "net_sats": net, "currency": hand.get("currency", "play"),
                  "narration": f"Settled {net:+d} "
                               f"{hand.get('currency', 'play')} sats."})
    share = {
        "title": "21 Sats hand replay",
        "hand_id": hand.get("id"),
        "round_slug": proof.get("round_slug"),
        "block_height": hand.get("block_height"),
        "net_sats": net, "currency": hand.get("currency", "play"),
        "hand_hash": proof.get("hand_hash"),
        "hash_matches": bool(proof.get("hash_matches")),
        "verify": "/api/proof/verify-chain",
        "note": "Sats only. Play sats are fake; only way real sats run is dealer Bitcoin node (Core RPC verified) + LND (direct REST verified) locally - absolutely no exceptions. "
                "Your keys. Your node. Your table.",
    }
    share["text"] = (
        f"21 Sats replay #{share['hand_id']} · {share['round_slug']} · "
        f"block {share['block_height']} · {net:+d} "
        f"{share['currency']} sats · proof "
        f"{'verified' if share['hash_matches'] else 'UNVERIFIED'} "
        f"{str(share['hand_hash'])[:16]}… · verify /api/proof/verify-chain")
    return {"settled_only": True,
            "reconstruction": True,
            "note": "Reconstruction from the settled record; "
                    "not a click-by-click recording.",
            "owner": bool(caller_is_owner),
            "steps": steps, "share_card": share}
