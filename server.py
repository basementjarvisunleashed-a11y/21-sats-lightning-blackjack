#!/usr/bin/env python3
"""
21 Sats - Lightning Blackjack v2 server.

Open-source, self-hosted private table. Run it on your own machine or
server, invite who you like, keep it private with TABLE_ACCESS_CODE.

Server-authoritative: cards, bets, escrow, balances and payouts are
decided here, never in the browser. Play-sats and real-sats balances are
separate ledgers. Real sats move only through the LNbits cashier wallet
whose keys live in a config file on the laptop, read server-side and
never sent to the browser or logged.

Stdlib only. No pip dependencies.
"""
import hashlib
import json
import os
import random
import hmac
import secrets
import sqlite3
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import nostr as nostr_lib

PORT = int(os.environ.get("PORT", "2121"))
BIND_HOST = os.environ.get("BIND_HOST", "0.0.0.0")
# Optional shared secret for private online games. When set, every API
# call (except /api/health) must send it as the X-Table-Code header.
TABLE_ACCESS_CODE = os.environ.get("TABLE_ACCESS_CODE", "")
ALLOW_REAL_SATS = os.environ.get("ALLOW_REAL_SATS", "1") == "1"
# Nostr: comma-separated relay URLs (ws:// or wss://). When set, settled
# hands are published as kind-1 notes from the table's own keypair.
NOSTR_RELAYS = [r.strip() for r in os.environ.get("NOSTR_RELAYS", "").split(",") if r.strip()]
NOSTR_PUBLISH = os.environ.get("NOSTR_PUBLISH_RESULTS", "1") == "1" and bool(NOSTR_RELAYS)
DATA_DIR = Path(os.environ.get("DATA_DIR", "/data"))
CONFIG_PATH = Path(os.environ.get("CASHIER_CONFIG", "/config/cashier.json"))
LNBITS_URL = os.environ.get("LNBITS_URL", "http://host.docker.internal:5000").rstrip("/")
MOCK_LNBITS = os.environ.get("LNBITS_MOCK", "") == "1"
STATIC_INDEX = Path(os.environ.get("STATIC_INDEX", "/app/index.html"))

MIN_BET = 21
MAX_BET = 21000
FAUCET = 21000
MAX_DEPOSIT = 210000
MAX_WITHDRAW = 210000

SUITS = [("\u2660", False), ("\u2665", True), ("\u2666", True), ("\u2663", False)]
RANKS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]

LOCK = threading.RLock()


# --------------------------------------------------------------------------
# Storage
# --------------------------------------------------------------------------
def db():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DATA_DIR / "blackjack.db")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    with db() as c:
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS account (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                play_balance INTEGER NOT NULL,
                real_balance INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS ledger (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts INTEGER NOT NULL,
                currency TEXT NOT NULL,
                delta INTEGER NOT NULL,
                balance_after INTEGER NOT NULL,
                reason TEXT NOT NULL,
                ref TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS hands (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts INTEGER NOT NULL,
                currency TEXT NOT NULL,
                bet INTEGER NOT NULL,
                net INTEGER NOT NULL,
                detail TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS deposits (
                payment_hash TEXT PRIMARY KEY,
                ts INTEGER NOT NULL,
                amount INTEGER NOT NULL,
                bolt11 TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                credited INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS withdrawals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts INTEGER NOT NULL,
                amount INTEGER NOT NULL,
                bolt11 TEXT NOT NULL,
                status TEXT NOT NULL,
                detail TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS kv (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS players (
                pubkey TEXT PRIMARY KEY,
                play_balance INTEGER NOT NULL,
                real_balance INTEGER NOT NULL,
                created INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                pubkey TEXT NOT NULL,
                expires INTEGER NOT NULL
            );
            INSERT OR IGNORE INTO account (id, play_balance, real_balance)
            VALUES (1, %d, 0);
            """
            % FAUCET
        )
        # Migrate v2 single-account DBs: guest player inherits the account.
        for table in ("ledger", "hands", "deposits", "withdrawals"):
            cols = [r[1] for r in c.execute(f"PRAGMA table_info({table})")]
            if "player" not in cols:
                c.execute(f"ALTER TABLE {table} ADD COLUMN player TEXT NOT NULL DEFAULT 'guest'")
        row = c.execute("SELECT play_balance, real_balance FROM account WHERE id=1").fetchone()
        c.execute(
            "INSERT OR IGNORE INTO players (pubkey, play_balance, real_balance, created) VALUES ('guest', ?, ?, ?)",
            (row[0], row[1], int(time.time())),
        )


GUEST = "guest"


def ensure_player(c, player):
    c.execute(
        "INSERT OR IGNORE INTO players (pubkey, play_balance, real_balance, created) VALUES (?, ?, 0, ?)",
        (player, FAUCET, int(time.time())),
    )


def balances(c, player=GUEST):
    ensure_player(c, player)
    row = c.execute(
        "SELECT play_balance, real_balance FROM players WHERE pubkey=?", (player,)
    ).fetchone()
    return {"play": row["play_balance"], "real": row["real_balance"]}


def adjust(c, currency, delta, reason, ref="", player=GUEST):
    ensure_player(c, player)
    col = "play_balance" if currency == "play" else "real_balance"
    c.execute(f"UPDATE players SET {col} = {col} + ? WHERE pubkey=?", (delta, player))
    after = balances(c, player)[currency]
    if after < 0:
        raise ValueError("insufficient balance")
    c.execute(
        "INSERT INTO ledger (ts, currency, delta, balance_after, reason, ref, player) VALUES (?,?,?,?,?,?,?)",
        (int(time.time()), currency, delta, after, reason, ref, player),
    )
    return after


def kv_get(c, key, default=None):
    row = c.execute("SELECT value FROM kv WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default


def kv_set(c, key, value):
    c.execute(
        "INSERT INTO kv (key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, value),
    )


# --------------------------------------------------------------------------
# Cards / shoe (provably fair: committed seed, revealed at reshuffle)
# --------------------------------------------------------------------------
def card_value(card):
    if card["rank"] == "A":
        return 11
    if card["rank"] in ("K", "Q", "J"):
        return 10
    return int(card["rank"])


def hand_value(cards):
    total = sum(card_value(c) for c in cards)
    aces = sum(1 for c in cards if c["rank"] == "A")
    soft = aces > 0
    while total > 21 and aces:
        total -= 10
        aces -= 1
    return {"total": total, "soft": soft and total <= 21}


def is_blackjack(cards):
    return len(cards) == 2 and hand_value(cards)["total"] == 21


class Shoe:
    def __init__(self):
        self.seed = ""
        self.commit = ""
        self.cards = []
        self.previous_seed = ""
        self.reshuffle(reveal=False)

    def reshuffle(self, reveal=True):
        if reveal and self.seed:
            self.previous_seed = self.seed
        self.seed = secrets.token_hex(16)
        self.commit = hashlib.sha256(self.seed.encode()).hexdigest()
        deck = [
            {"rank": r, "suit": s, "red": red}
            for _ in range(6)
            for (s, red) in SUITS
            for r in RANKS
        ]
        rng = random.Random(int(self.seed, 16))
        rng.shuffle(deck)
        self.cards = deck

    def draw(self):
        if not self.cards:
            # Emergency reshuffle: never let a hand die on an empty shoe.
            self.reshuffle()
        return self.cards.pop()


# --------------------------------------------------------------------------
# Game state (single local table, persisted so a restart mid-hand recovers)
# --------------------------------------------------------------------------
GAME = {
    "phase": "betting",  # betting | insurance | player | done
    "currency": "play",
    "dealer": [],
    "hands": [],
    "active": 0,
    "insurance_bet": 0,
    "insurance_taken": False,
    "message": "Place your bet, sir.",
    "player": GUEST,
    "stats": {"hands": 0, "wins": 0, "losses": 0, "pushes": 0, "blackjacks": 0},
}
SHOE = Shoe()


def save_game(c):
    kv_set(c, "game", json.dumps(GAME))
    kv_set(c, "shoe_seed", SHOE.seed)
    kv_set(c, "shoe_cards", json.dumps(SHOE.cards))
    kv_set(c, "shoe_previous_seed", SHOE.previous_seed)


def load_game():
    with db() as c:
        raw = kv_get(c, "game")
        if raw:
            GAME.update(json.loads(raw))
        seed = kv_get(c, "shoe_seed")
        cards = kv_get(c, "shoe_cards")
        if seed and cards:
            SHOE.seed = seed
            SHOE.commit = hashlib.sha256(seed.encode()).hexdigest()
            SHOE.cards = json.loads(cards)
            SHOE.previous_seed = kv_get(c, "shoe_previous_seed", "") or ""


def public_state(c, player=GUEST):
    hide_hole = GAME["phase"] in ("player", "insurance")
    dealer = []
    for i, card in enumerate(GAME["dealer"]):
        if hide_hole and i == 1:
            dealer.append({"face_down": True})
        else:
            dealer.append(card)
    dealer_score = None
    if GAME["dealer"]:
        if hide_hole:
            dealer_score = hand_value([GAME["dealer"][0]])["total"]
        else:
            dealer_score = hand_value(GAME["dealer"])["total"]
    hands = []
    for h in GAME["hands"]:
        v = hand_value(h["cards"])
        hands.append({**h, "total": v["total"], "soft": v["soft"]})
    return {
        "phase": GAME["phase"],
        "currency": GAME["currency"],
        "dealer": dealer,
        "dealer_score": dealer_score,
        "hands": hands,
        "active": GAME["active"],
        "insurance_bet": GAME["insurance_bet"],
        "message": GAME["message"],
        "stats": GAME["stats"],
        "balances": balances(c, player),
        "player": {
            "pubkey": None if player == GUEST else player,
            "npub": None if player == GUEST else nostr_lib.npub_encode(player),
            "guest": player == GUEST,
            "is_turn_player": GAME.get("player", GUEST) == player,
        },
        "nostr": {
            "relays": len(NOSTR_RELAYS),
            "publish_results": NOSTR_PUBLISH,
            "table_npub": table_npub(),
        },
        "limits": {"min_bet": MIN_BET, "max_bet": MAX_BET, "faucet": FAUCET},
        "shoe": {
            "cards_left": len(SHOE.cards),
            "commitment": SHOE.commit,
            "previous_seed": SHOE.previous_seed or None,
        },
        "cashier": cashier_status(),
        "private_table": True,
    }


def deal(c, bet, currency, player=GUEST):
    if GAME["phase"] in ("player", "insurance"):
        raise ValueError("a hand is already in play")
    if currency not in ("play", "real"):
        raise ValueError("currency must be play or real")
    if not isinstance(bet, int) or bet < MIN_BET or bet > MAX_BET:
        raise ValueError(f"bet must be {MIN_BET} to {MAX_BET} sats")
    if currency == "real" and not ALLOW_REAL_SATS:
        raise ValueError("real-sats table is disabled by the operator (ALLOW_REAL_SATS=0)")
    if currency == "real" and not MOCK_LNBITS and not cashier_config():
        raise ValueError("real-sats table is locked: LNbits cashier is not configured yet")
    if len(SHOE.cards) < 78:
        SHOE.reshuffle()
    if balances(c, player)[currency] < bet:
        raise ValueError("insufficient balance for that bet")
    adjust(c, currency, -bet, "bet escrow", player=player)
    GAME.update(
        phase="player",
        currency=currency,
        player=player,
        dealer=[],
        hands=[{"cards": [], "bet": bet, "done": False, "doubled": False,
                "split_aces": False, "result": ""}],
        active=0,
        insurance_bet=bet // 2,
        insurance_taken=False,
    )
    GAME["hands"][0]["cards"].append(SHOE.draw())
    GAME["dealer"].append(SHOE.draw())
    GAME["hands"][0]["cards"].append(SHOE.draw())
    GAME["dealer"].append(SHOE.draw())
    GAME["stats"]["hands"] += 1
    if GAME["dealer"][0]["rank"] == "A":
        GAME["phase"] = "insurance"
        GAME["message"] = (
            "Blackjack for you, ace for the dealer. Insurance, or decline?"
            if is_blackjack(GAME["hands"][0]["cards"])
            else "Dealer shows an ace. Insurance pays 2:1."
        )
    else:
        after_insurance(c, took=False)
    save_game(c)


def after_insurance(c, took):
    currency = GAME["currency"]
    if took:
        if balances(c, GAME.get("player", GUEST))[currency] < GAME["insurance_bet"]:
            raise ValueError("insufficient balance for insurance")
        adjust(c, currency, -GAME["insurance_bet"], "insurance escrow", player=GAME.get("player", GUEST))
        GAME["insurance_taken"] = True
    dealer_bj = is_blackjack(GAME["dealer"])
    player_bj = is_blackjack(GAME["hands"][0]["cards"])
    if dealer_bj or player_bj:
        GAME["phase"] = "done"
        hand = GAME["hands"][0]
        net = -hand["bet"] - (GAME["insurance_bet"] if took else 0)
        msg = ""
        if took and dealer_bj:
            adjust(c, currency, GAME["insurance_bet"] * 3, "insurance payout 2:1", player=GAME.get("player", GUEST))
            net += GAME["insurance_bet"] * 3
            msg += f"Insurance pays {GAME['insurance_bet'] * 2} sats. "
        elif took:
            msg += "Insurance lost. "
        if player_bj and dealer_bj:
            adjust(c, currency, hand["bet"], "push refund", player=GAME.get("player", GUEST))
            net += hand["bet"]
            hand["result"] = "push"
            GAME["stats"]["pushes"] += 1
            msg += "Both blackjack - push."
        elif player_bj:
            profit = hand["bet"] * 3 // 2
            adjust(c, currency, hand["bet"] + profit, "blackjack payout 3:2", player=GAME.get("player", GUEST))
            net += hand["bet"] + profit
            hand["result"] = "BLACKJACK"
            GAME["stats"]["wins"] += 1
            GAME["stats"]["blackjacks"] += 1
            msg += f"Blackjack! Pays 3:2 - {profit} sats profit."
        else:
            hand["result"] = "dealer blackjack"
            GAME["stats"]["losses"] += 1
            msg += "Dealer blackjack. The house collects."
        GAME["message"] = msg
        record_hand(c, net)
    else:
        GAME["phase"] = "player"
        GAME["message"] = (
            "No dealer blackjack. Insurance lost - play your hand."
            if took else "Your move, sir."
        )
    save_game(c)


def record_hand(c, net):
    total_bet = sum(h["bet"] for h in GAME["hands"]) + (
        GAME["insurance_bet"] if GAME["insurance_taken"] else 0
    )
    detail = json.dumps({
        "dealer": GAME["dealer"],
        "hands": GAME["hands"],
        "message": GAME["message"],
    })
    c.execute(
        "INSERT INTO hands (ts, currency, bet, net, detail, player) VALUES (?,?,?,?,?,?)",
        (int(time.time()), GAME["currency"], total_bet, net, detail,
         GAME.get("player", GUEST)),
    )
    publish_result(net, total_bet)


def next_hand(c):
    GAME["hands"][GAME["active"]]["done"] = True
    GAME["active"] += 1
    while GAME["active"] < len(GAME["hands"]):
        h = GAME["hands"][GAME["active"]]
        if h["split_aces"] or hand_value(h["cards"])["total"] >= 21:
            h["done"] = True
            GAME["active"] += 1
        else:
            break
    if GAME["active"] >= len(GAME["hands"]):
        dealer_play(c)
    else:
        GAME["message"] = (
            f"Hand {GAME['active'] + 1}: "
            f"{hand_value(GAME['hands'][GAME['active']]['cards'])['total']}. Your move."
        )
        save_game(c)


def dealer_play(c):
    if any(hand_value(h["cards"])["total"] <= 21 for h in GAME["hands"]):
        while hand_value(GAME["dealer"])["total"] < 17:
            GAME["dealer"].append(SHOE.draw())
    settle(c)


def settle(c):
    GAME["phase"] = "done"
    currency = GAME["currency"]
    dv = hand_value(GAME["dealer"])["total"]
    msgs = []
    net = -sum(h["bet"] for h in GAME["hands"]) - (
        GAME["insurance_bet"] if GAME["insurance_taken"] else 0
    )
    for i, h in enumerate(GAME["hands"]):
        pv = hand_value(h["cards"])["total"]
        tag = f"Hand {i + 1}: " if len(GAME["hands"]) > 1 else ""
        if pv > 21:
            h["result"] = "bust"
            GAME["stats"]["losses"] += 1
            msgs.append(f"{tag}bust, lose {h['bet']}.")
        elif dv > 21 or pv > dv:
            adjust(c, currency, h["bet"] * 2, "win payout", player=GAME.get("player", GUEST))
            net += h["bet"] * 2
            h["result"] = "win"
            GAME["stats"]["wins"] += 1
            msgs.append(
                f"{tag}dealer busts, win {h['bet']} sats." if dv > 21
                else f"{tag}{pv} beats {dv}, win {h['bet']} sats."
            )
        elif pv < dv:
            h["result"] = "lose"
            GAME["stats"]["losses"] += 1
            msgs.append(f"{tag}{pv} loses to {dv}.")
        else:
            adjust(c, currency, h["bet"], "push refund", player=GAME.get("player", GUEST))
            net += h["bet"]
            h["result"] = "push"
            GAME["stats"]["pushes"] += 1
            msgs.append(f"{tag}push at {pv}, bet returned.")
    GAME["message"] = " ".join(msgs)
    record_hand(c, net)
    save_game(c)


def action(c, act, player=GUEST):
    if GAME["phase"] in ("player", "insurance") and GAME.get("player", GUEST) != player:
        raise ValueError("another player is at the table for this hand")
    if GAME["phase"] == "insurance":
        if act == "insurance":
            return after_insurance(c, took=True)
        if act == "no_insurance":
            return after_insurance(c, took=False)
        raise ValueError("insurance decision required")
    if GAME["phase"] != "player":
        raise ValueError("no hand in play")
    h = GAME["hands"][GAME["active"]]
    currency = GAME["currency"]
    if act == "hit":
        if h["split_aces"]:
            raise ValueError("split aces take one card only")
        h["cards"].append(SHOE.draw())
        total = hand_value(h["cards"])["total"]
        if total >= 21:
            return next_hand(c)
        GAME["message"] = f"Hit. {total}."
    elif act == "stand":
        return next_hand(c)
    elif act == "double":
        if len(h["cards"]) != 2 or h["split_aces"]:
            raise ValueError("double is only on the first two cards")
        if balances(c, GAME.get("player", GUEST))[currency] < h["bet"]:
            raise ValueError("insufficient balance to double")
        adjust(c, currency, -h["bet"], "double escrow", player=GAME.get("player", GUEST))
        h["bet"] *= 2
        h["doubled"] = True
        h["cards"].append(SHOE.draw())
        GAME["message"] = f"Doubled. One card only: {hand_value(h['cards'])['total']}."
        return next_hand(c)
    elif act == "split":
        if len(h["cards"]) != 2 or h["cards"][0]["rank"] != h["cards"][1]["rank"]:
            raise ValueError("split requires a pair")
        if len(GAME["hands"]) >= 4:
            raise ValueError("maximum 4 hands")
        if balances(c, GAME.get("player", GUEST))[currency] < h["bet"]:
            raise ValueError("insufficient balance to split")
        adjust(c, currency, -h["bet"], "split escrow", player=GAME.get("player", GUEST))
        second = h["cards"].pop()
        nh = {"cards": [second], "bet": h["bet"], "done": False,
              "doubled": False, "split_aces": False, "result": ""}
        if second["rank"] == "A":
            h["split_aces"] = True
            nh["split_aces"] = True
        GAME["hands"].insert(GAME["active"] + 1, nh)
        h["cards"].append(SHOE.draw())
        nh["cards"].append(SHOE.draw())
        GAME["message"] = f"Split. Playing hand {GAME['active'] + 1} of {len(GAME['hands'])}."
        if h["split_aces"]:
            return next_hand(c)
    else:
        raise ValueError(f"unknown action {act}")
    save_game(c)


# --------------------------------------------------------------------------
# LNbits cashier (keys server-side only, never logged or sent to browser)
# --------------------------------------------------------------------------
def cashier_config():
    try:
        cfg = json.loads(CONFIG_PATH.read_text())
        if cfg.get("adminkey") and cfg.get("inkey"):
            return cfg
    except Exception:
        pass
    return None


class MockLnbits:
    """Test double. Enabled only by LNBITS_MOCK=1, never in production compose."""
    def __init__(self):
        self.invoices = {}

    def wallet(self):
        return {"name": "Mock Cashier", "balance": 0}

    def create_invoice(self, amount, memo):
        h = secrets.token_hex(32)
        bolt11 = f"lnbc{amount}n1mock{h[:24]}"
        self.invoices[h] = {"amount": amount, "paid": True}  # auto-pay in tests
        return {"payment_hash": h, "payment_request": bolt11}

    def check_payment(self, payment_hash):
        inv = self.invoices.get(payment_hash)
        return {"paid": bool(inv and inv["paid"])}

    def decode(self, bolt11):
        # mock invoices encode amount as lnbc<amount>n1mock...
        try:
            amount = int(bolt11[4:].split("n1mock")[0])
        except Exception:
            raise ValueError("cannot decode invoice")
        return {"amount_msat": amount * 1000}

    def pay(self, bolt11):
        return {"payment_hash": secrets.token_hex(32), "status": "success"}


MOCK = MockLnbits() if MOCK_LNBITS else None


def lnbits_request(method, path, key, body=None):
    req = urllib.request.Request(
        LNBITS_URL + path,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"X-Api-Key": key, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")[:300]
        raise ValueError(f"LNbits {method} {path} failed ({e.code}): {detail}")
    except Exception as e:
        raise ValueError(f"LNbits unreachable: {e}")


def cashier_status():
    if MOCK_LNBITS:
        return {"configured": True, "mock": True, "name": "Mock Cashier",
                "balance_sats": 0, "real_table_locked": False}
    cfg = cashier_config()
    if not cfg:
        return {"configured": False, "mock": False,
                "real_table_locked": True,
                "reason": "LNbits cashier wallet not configured yet"}
    try:
        w = lnbits_request("GET", "/api/v1/wallet", cfg["inkey"])
        balance_msat = w.get("balance", 0)
        return {"configured": True, "mock": False,
                "name": cfg.get("name", "21 Sats Cashier"),
                "balance_sats": int(balance_msat) // 1000,
                "real_table_locked": False}
    except Exception as e:
        return {"configured": True, "mock": False,
                "name": cfg.get("name", "21 Sats Cashier"),
                "real_table_locked": True, "reason": str(e)}


def create_deposit(c, amount, player=GUEST):
    if not isinstance(amount, int) or amount < MIN_BET or amount > MAX_DEPOSIT:
        raise ValueError(f"deposit must be {MIN_BET} to {MAX_DEPOSIT} sats")
    if MOCK_LNBITS:
        inv = MOCK.create_invoice(amount, "21 Sats Blackjack deposit")
    else:
        cfg = cashier_config()
        if not cfg:
            raise ValueError("LNbits cashier is not configured yet")
        inv = lnbits_request("POST", "/api/v1/payments", cfg["inkey"], {
            "out": False, "amount": amount,
            "memo": "21 Sats Blackjack deposit (local table)",
            "expiry": 3600,
        })
    payment_hash = inv.get("payment_hash")
    bolt11 = inv.get("payment_request") or inv.get("bolt11")
    if not payment_hash or not bolt11:
        raise ValueError("LNbits did not return an invoice")
    c.execute(
        "INSERT OR REPLACE INTO deposits (payment_hash, ts, amount, bolt11, status, credited, player) VALUES (?,?,?,?, 'pending', 0, ?)",
        (payment_hash, int(time.time()), amount, bolt11, player),
    )
    return {"payment_hash": payment_hash, "bolt11": bolt11, "amount": amount,
            "note": "Pay this invoice from any Lightning wallet. It credits your real-sats balance when it settles."}


def check_deposit(c, payment_hash, player=GUEST):
    row = c.execute("SELECT * FROM deposits WHERE payment_hash=?", (payment_hash,)).fetchone()
    if not row:
        raise ValueError("unknown deposit")
    if row["credited"]:
        return {"status": "paid", "credited": True, "amount": row["amount"],
                "balances": balances(c, player)}
    if MOCK_LNBITS:
        paid = MOCK.check_payment(payment_hash)["paid"]
    else:
        cfg = cashier_config()
        if not cfg:
            raise ValueError("LNbits cashier is not configured yet")
        result = lnbits_request("GET", f"/api/v1/payments/{payment_hash}", cfg["inkey"])
        paid = bool(result.get("paid"))
    if paid:
        adjust(c, "real", row["amount"], "Lightning deposit", payment_hash, player=row["player"])
        c.execute("UPDATE deposits SET status='paid', credited=1 WHERE payment_hash=?",
                  (payment_hash,))
        return {"status": "paid", "credited": True, "amount": row["amount"],
                "balances": balances(c, player)}
    return {"status": "pending", "credited": False, "amount": row["amount"],
            "balances": balances(c, player)}


def withdraw(c, bolt11, player=GUEST):
    bolt11 = (bolt11 or "").strip().lower()
    if not bolt11.startswith("lnbc"):
        raise ValueError("paste a mainnet Lightning invoice (lnbc...)")
    if GAME["phase"] in ("player", "insurance") and GAME["currency"] == "real":
        raise ValueError("finish the real-sats hand before withdrawing")
    if MOCK_LNBITS:
        amount = MOCK.decode(bolt11)["amount_msat"] // 1000
    else:
        cfg = cashier_config()
        if not cfg:
            raise ValueError("LNbits cashier is not configured yet")
        decoded = lnbits_request("GET", f"/api/v1/payments/decode/{bolt11}", cfg["inkey"])
        amount_msat = decoded.get("amount_msat") or decoded.get("amount") or 0
        amount = int(amount_msat) // 1000
    if amount < MIN_BET or amount > MAX_WITHDRAW:
        raise ValueError(f"withdrawal invoice must be {MIN_BET} to {MAX_WITHDRAW} sats")
    if balances(c, player)["real"] < amount:
        raise ValueError("insufficient real-sats balance")
    adjust(c, "real", -amount, "withdrawal escrow", player=player)
    c.execute(
        "INSERT INTO withdrawals (ts, amount, bolt11, status, player) VALUES (?,?,?, 'pending', ?)",
        (int(time.time()), amount, bolt11, player),
    )
    wid = c.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
    try:
        if MOCK_LNBITS:
            result = MOCK.pay(bolt11)
        else:
            cfg = cashier_config()
            result = lnbits_request("POST", "/api/v1/payments", cfg["adminkey"], {
                "out": True, "bolt11": bolt11,
            })
    except Exception as e:
        adjust(c, "real", amount, "withdrawal refund (payment failed)", player=player)
        c.execute("UPDATE withdrawals SET status='failed', detail=? WHERE id=?",
                  (str(e)[:300], wid))
        raise ValueError(f"withdrawal payment failed and was refunded: {e}")
    c.execute("UPDATE withdrawals SET status='paid', detail=? WHERE id=?",
              (str(result.get("payment_hash", ""))[:120], wid))
    return {"status": "paid", "amount": amount, "balances": balances(c, player)}


# --------------------------------------------------------------------------
# Nostr identity + table publishing
# --------------------------------------------------------------------------
_TABLE_KEY = None
_TABLE_NPUB = None


def table_secret():
    """The table's own Nostr keypair, generated once and kept in DATA_DIR.
    This is the table's identity for publishing results - never a player's."""
    global _TABLE_KEY
    if _TABLE_KEY:
        return _TABLE_KEY
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    path = DATA_DIR / "nostr_table_key.json"
    try:
        _TABLE_KEY = json.loads(path.read_text())["secret"]
    except Exception:
        _TABLE_KEY = secrets.token_hex(32)
        path.write_text(json.dumps({"secret": _TABLE_KEY}))
        try:
            os.chmod(path, 0o600)
        except Exception:
            pass
    return _TABLE_KEY


def table_npub():
    global _TABLE_NPUB
    if _TABLE_NPUB is None:
        try:
            _TABLE_NPUB = nostr_lib.npub_encode(
                nostr_lib.pubkey_from_secret(table_secret()))
        except Exception:
            return None
    return _TABLE_NPUB


def publish_result(net, total_bet):
    if not NOSTR_PUBLISH:
        return
    player = GAME.get("player", GUEST)
    who = "a guest" if player == GUEST else nostr_lib.npub_encode(player)[:20] + "..."
    outcome = f"won {net} sats" if net > 0 else (f"lost {-net} sats" if net < 0 else "pushed")
    content = (
        f"21 Sats Blackjack: {who} {outcome} on a {total_bet}-sat "
        f"{GAME['currency']}-sats hand. {GAME['message']}\n"
        f"Shoe commitment: {SHOE.commit[:32]}...\n"
        "#21sats #blackjack #lightning #nostr"
    )
    tags = [["t", "21sats"], ["t", "blackjack"], ["t", "lightning"]]
    if player != GUEST:
        tags.append(["p", player])
    event = nostr_lib.sign_event(table_secret(), 1, content, tags)

    def _publish():
        for relay in NOSTR_RELAYS:
            try:
                result = nostr_lib.publish_to_relay(relay, event)
                print(f"nostr publish {relay}: {result[:120]}", flush=True)
            except Exception as e:
                print(f"nostr publish {relay} failed: {e}", flush=True)

    threading.Thread(target=_publish, daemon=True).start()


def current_player(handler, c):
    token = handler.headers.get("X-Session-Token", "")
    if not token:
        return GUEST
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    row = c.execute(
        "SELECT pubkey FROM sessions WHERE token_hash=? AND expires>?",
        (token_hash, int(time.time())),
    ).fetchone()
    return row["pubkey"] if row else GUEST


def nostr_challenge(c):
    challenge = secrets.token_hex(16)
    kv_set(c, f"challenge:{challenge}", str(int(time.time()) + 300))
    return {
        "challenge": challenge,
        "kind": 22242,
        "instructions": "Sign a kind-22242 event with this challenge as content (NIP-07), then POST it to /api/nostr/login",
    }


def nostr_login(c, event):
    if not isinstance(event, dict) or event.get("kind") != 22242:
        raise ValueError("login event must be kind 22242")
    if abs(int(time.time()) - int(event.get("created_at", 0))) > 300:
        raise ValueError("login event is stale")
    challenge = event.get("content", "")
    expiry = kv_get(c, f"challenge:{challenge}")
    if not expiry or int(expiry) < int(time.time()):
        raise ValueError("unknown or expired challenge")
    if not nostr_lib.verify_event(event):
        raise ValueError("invalid Nostr signature")
    c.execute("DELETE FROM kv WHERE key=?", (f"challenge:{challenge}",))
    pubkey = event["pubkey"]
    ensure_player(c, pubkey)
    token = secrets.token_hex(32)
    c.execute(
        "INSERT INTO sessions (token_hash, pubkey, expires) VALUES (?,?,?)",
        (hashlib.sha256(token.encode()).hexdigest(), pubkey,
         int(time.time()) + 30 * 24 * 3600),
    )
    return {
        "session_token": token,
        "pubkey": pubkey,
        "npub": nostr_lib.npub_encode(pubkey),
        "balances": balances(c, pubkey),
    }


# --------------------------------------------------------------------------
# HTTP layer
# --------------------------------------------------------------------------
def access_ok(handler):
    if not TABLE_ACCESS_CODE:
        return True
    supplied = handler.headers.get("X-Table-Code", "")
    return hmac.compare_digest(supplied, TABLE_ACCESS_CODE)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print(f"{self.address_string()} {fmt % args}", flush=True)

    def send_json(self, obj, status=200):
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > 65536:
            raise ValueError("request too large")
        raw = self.rfile.read(length) if length else b"{}"
        return json.loads(raw.decode() or "{}")

    def do_GET(self):
        path = urlparse(self.path).path
        if path.startswith("/api/") and path != "/api/health" and not access_ok(self):
            return self.send_json({"error": "table access code required", "code_required": True}, 401)
        try:
            with LOCK:
                if path in ("/", "/index.html"):
                    body = STATIC_INDEX.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.end_headers()
                    self.wfile.write(body)
                elif path == "/api/health":
                    with db() as c:
                        state = public_state(c)
                    self.send_json({
                        "ok": True, "service": "21-sats-blackjack", "version": 2,
                        "private_table": True, "access_code_required": bool(TABLE_ACCESS_CODE),
                        "mock_lnbits": MOCK_LNBITS,
                        "cashier_configured": state["cashier"]["configured"],
                        "nostr_relays": len(NOSTR_RELAYS),
                        "table_npub": table_npub(),
                        "phase": state["phase"],
                    })
                elif path == "/api/state":
                    with db() as c:
                        self.send_json(public_state(c, current_player(self, c)))
                elif path == "/api/nostr/challenge":
                    with db() as c:
                        result = nostr_challenge(c)
                        c.commit()
                    self.send_json(result)
                elif path.startswith("/api/deposit/"):
                    with db() as c:
                        self.send_json(check_deposit(c, path.rsplit("/", 1)[1],
                                                     current_player(self, c)))
                        c.commit()
                elif path == "/api/history":
                    with db() as c:
                        player = current_player(self, c)
                        ledger = [dict(r) for r in c.execute(
                            "SELECT ts, currency, delta, balance_after, reason FROM ledger WHERE player=? ORDER BY id DESC LIMIT 50", (player,))]
                        hands = [dict(r) for r in c.execute(
                            "SELECT ts, currency, bet, net FROM hands WHERE player=? ORDER BY id DESC LIMIT 50", (player,))]
                    self.send_json({"ledger": ledger, "hands": hands})
                else:
                    self.send_json({"error": "not found"}, 404)
        except ValueError as e:
            self.send_json({"error": str(e)}, 400)
        except Exception as e:
            self.send_json({"error": f"server error: {e}"}, 500)

    def do_POST(self):
        path = urlparse(self.path).path
        if not access_ok(self):
            return self.send_json({"error": "table access code required", "code_required": True}, 401)
        try:
            body = self.read_json()
            with LOCK, db() as c:
                player = current_player(self, c)
                if path == "/api/nostr/login":
                    result = nostr_login(c, body.get("event"))
                elif path == "/api/nostr/logout":
                    token = self.headers.get("X-Session-Token", "")
                    c.execute("DELETE FROM sessions WHERE token_hash=?",
                              (hashlib.sha256(token.encode()).hexdigest(),))
                    result = {"ok": True}
                elif path == "/api/deal":
                    deal(c, body.get("bet"), body.get("currency", "play"), player)
                    result = public_state(c, player)
                elif path == "/api/action":
                    action(c, body.get("action", ""), player)
                    result = public_state(c, player)
                elif path == "/api/faucet":
                    bal = balances(c, player)["play"]
                    if GAME["phase"] in ("player", "insurance"):
                        raise ValueError("finish the hand before using the faucet")
                    if bal < FAUCET:
                        adjust(c, "play", FAUCET - bal, "play-sats faucet", player=player)
                        GAME["message"] = "Play bankroll topped up to 21,000 sats."
                        save_game(c)
                    result = public_state(c, player)
                elif path == "/api/deposit":
                    result = create_deposit(c, body.get("amount"), player)
                elif path == "/api/withdraw":
                    if body.get("confirm") is not True:
                        raise ValueError("withdrawal needs confirm=true")
                    result = withdraw(c, body.get("bolt11", ""), player)
                else:
                    self.send_json({"error": "not found"}, 404)
                    return
                c.commit()
            self.send_json(result)
        except ValueError as e:
            self.send_json({"error": str(e)}, 400)
        except Exception as e:
            self.send_json({"error": f"server error: {e}"}, 500)


def main():
    init_db()
    load_game()
    server = ThreadingHTTPServer((BIND_HOST, PORT), Handler)
    print(f"21 Sats Blackjack v2 listening on {PORT} (mock_lnbits={MOCK_LNBITS})", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
