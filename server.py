#!/usr/bin/env python3
"""
21 Sats - Lightning Blackjack v10 server (lobby-first games home).

Open-source, self-hosted private table. Run it on your own machine or
server, invite who you like, keep it private with TABLE_ACCESS_CODE.

Server-authoritative: cards, bets, escrow, balances and payouts are
decided here, never in the browser. Play-sats and real-sats balances are
separate ledgers. Real sats move through the LNbits cashier wallet, bearer Cashu
ecash (mint melt/mint), or a Fedimint gateway Lightning leg
whose keys live in a config file on the laptop, read server-side and
never sent to the browser or logged.

Stdlib only. No pip dependencies.
"""
import base64
import copy
from contextlib import contextmanager
import hashlib
import json
import os
import random
import hmac
import ipaddress
import re
import ssl
import sys
import secrets
import sqlite3
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from xml.sax.saxutils import escape as xml_escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

import nostr as nostr_lib
import qr as qr_lib

PORT = int(os.environ.get("PORT", "2121"))
BIND_HOST = os.environ.get("BIND_HOST", "0.0.0.0")
# Optional shared secret for private online games. When set, every API
# call (except /api/health) must send it as the X-Table-Code header.
TABLE_ACCESS_CODE = os.environ.get("TABLE_ACCESS_CODE", "")
ALLOW_REAL_SATS = os.environ.get("ALLOW_REAL_SATS", "1") == "1"
# v8: per-game access. TABLE_ACCESS_MODE=anyone (default) or invite.
# The dealer switches mode for the next round via POST /api/dealer/access,
# authorized by DEALER_TOKEN (X-Dealer-Token header); with no token set,
# dealer actions are accepted from localhost only.
TABLE_ACCESS_MODE = os.environ.get("TABLE_ACCESS_MODE", "anyone").strip().lower()
if TABLE_ACCESS_MODE not in ("anyone", "invite"):
    TABLE_ACCESS_MODE = "anyone"
DEALER_TOKEN = os.environ.get("DEALER_TOKEN", "")
# v8 dealer sovereignty: the dealer runs Bitcoin Core + LND locally.
# Real sats require the node check to pass (own tip source + LND/cashier
# answering) unless REQUIRE_DEALER_NODE=0. Mock mode always passes.
REQUIRE_DEALER_NODE = os.environ.get("REQUIRE_DEALER_NODE", "1") == "1"
# Optional direct LND REST check (getinfo). Macaroon is server-side only,
# never exposed in any response.
LND_REST_URL = os.environ.get("LND_REST_URL", "").rstrip("/")
LND_MACAROON_HEX = os.environ.get("LND_MACAROON_HEX", "")
# Nostr: comma-separated relay URLs (ws:// or wss://). When set, settled
# hands are published as kind-1 notes from the table's own keypair.
NOSTR_RELAYS = [r.strip() for r in os.environ.get("NOSTR_RELAYS", "").split(",") if r.strip()]
NOSTR_PUBLISH = os.environ.get("NOSTR_PUBLISH_RESULTS", "1") == "1" and bool(NOSTR_RELAYS)
# Fresh-clone friendly defaults: `python3 server.py` in a clone just
# works (static pages beside server.py or one level up in the dev
# layout, data in ./data). Docker/Acer set env overrides explicitly.
_HERE = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("DATA_DIR", "data"))
CONFIG_PATH = Path(os.environ.get("CASHIER_CONFIG", "config/cashier.json"))
LNBITS_URL = os.environ.get("LNBITS_URL", "http://host.docker.internal:5000").rstrip("/")
MOCK_LNBITS = os.environ.get("LNBITS_MOCK", "") == "1"


def _static_default(name):
    for cand in (_HERE / name, _HERE.parent / name, Path("/app") / name):
        if cand.exists():
            return cand
    return _HERE / name


STATIC_INDEX = Path(os.environ.get("STATIC_INDEX")
                    or _static_default("index.html"))
STATIC_LOBBY = Path(os.environ.get("STATIC_LOBBY")
                    or _static_default("lobby.html"))
# v9 LOBBY: play via a website that shows every hosted game, public and
# private. Any table can run a registry; tables heartbeat-announce to
# registries (REGISTRY_URLS) and every registry serves /lobby. Listing
# this table can be toggled by the dealer (LIST_IN_LOBBY default on).
# ANNOUNCE_TO_REGISTRY=1 + PUBLIC_TABLE_URL enable outbound heartbeats.
def _env_bool(name, default=False):
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


REGISTRY_URLS = [u.strip().rstrip("/") for u in
                 os.environ.get("REGISTRY_URLS", "").split(",") if u.strip()]
PUBLIC_TABLE_URL = os.environ.get("PUBLIC_TABLE_URL", "").strip().rstrip("/")
ANNOUNCE_TO_REGISTRY = _env_bool("ANNOUNCE_TO_REGISTRY", False)
LIST_IN_LOBBY = _env_bool("LIST_IN_LOBBY", True)
REGISTRY_HIDE_PRIVATE_URL = _env_bool("REGISTRY_HIDE_PRIVATE_URL", False)
REGISTRY_TTL_SECONDS = max(30, int(os.environ.get("REGISTRY_TTL_SECONDS", "120")))
REGISTRY_RATE_LIMIT = max(1, int(os.environ.get("REGISTRY_RATE_LIMIT", "60")))
# The Genesis Table: the first table, run by its dealer on his own
# Bitcoin Core + LND + laptop, reachable worldwide over Tor. Every
# lobby seeds it by default (pinned first) so it shows even before its
# first heartbeat announce lands; a live signed announce replaces the
# seed card with live state. Set GENESIS_TABLE=1 on the genesis table
# itself (or name the table "Genesis Table").
GENESIS_TABLE = _env_bool("GENESIS_TABLE", False)
GENESIS_TABLE_NAME = os.environ.get("GENESIS_TABLE_NAME", "Genesis Table")
GENESIS_TABLE_URL = os.environ.get(
    "GENESIS_TABLE_URL",
    "http://2fjt3w2qmdkerrmssfd6sicix3gnnaq4vhz7du7sry4j3wz2bj4yitid.onion"
).strip().rstrip("/")
REGISTRY_SEED_GENESIS = _env_bool("REGISTRY_SEED_GENESIS", True)
# Ecash rails. Cashu: bearer tokens in/out via a mint (empty = disabled).
# CASHU_ACCEPT_MINTS: extra mints whose tokens are accepted for deposit
# (melted at that mint); withdrawals always issue from CASHU_MINT_URL.
CASHU_MINT_URL = os.environ.get("CASHU_MINT_URL", "").rstrip("/")
CASHU_ACCEPT_MINTS = [m.strip().rstrip("/") for m in
                      os.environ.get("CASHU_ACCEPT_MINTS", "").split(",") if m.strip()]
CASHU_MOCK = os.environ.get("CASHU_MOCK", "") == "1"
# Fedimint: operator gatewayd (lnv2) joined to a federation. Paths are
# configurable because gatewayd API shapes vary by version.
FEDIMINT_GATEWAY_URL = os.environ.get("FEDIMINT_GATEWAY_URL", "").rstrip("/")
FEDIMINT_FEDERATION_ID = os.environ.get("FEDIMINT_FEDERATION_ID", "")
FEDIMINT_GATEWAY_TOKEN = os.environ.get("FEDIMINT_GATEWAY_TOKEN", "")
FEDIMINT_INVOICE_PATH = os.environ.get("FEDIMINT_INVOICE_PATH", "/lnv2/invoice")
FEDIMINT_INVOICE_STATUS_PATH = os.environ.get(
    "FEDIMINT_INVOICE_STATUS_PATH", "/lnv2/invoice/{payment_hash}")
FEDIMINT_PAY_PATH = os.environ.get("FEDIMINT_PAY_PATH", "/lnv2/pay")
FEDIMINT_MOCK = os.environ.get("FEDIMINT_MOCK", "") == "1"

TABLE_NAME = os.environ.get("TABLE_NAME", "21 Sats")
# Transparency: always open source, Bitcoin-only (sats denominations only).
SOURCE_URL = os.environ.get(
    "SOURCE_URL",
    "https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack")
# v7 PROOF: Bitcoin tip for round naming/stamping. Point BLOCK_TIP_URL at
# your own mempool instance (e.g. http://localhost/api) to self-verify.
# Endpoints used: {BLOCK_TIP_URL}/blocks/tip/height and .../tip/hash.
# BLOCK_TIP_URL="" disables fetching (height reported honestly as null).
# BLOCK_TIP_HEIGHT / BLOCK_TIP_HASH env override = test hook / offline pin.
BLOCK_TIP_URL = os.environ.get("BLOCK_TIP_URL", "https://mempool.space/api").rstrip("/")
BLOCK_TIP_TIMEOUT = float(os.environ.get("BLOCK_TIP_TIMEOUT", "3"))
VERSION = 10
API_VERSION = 10  # stable API contract version (docs/PLATFORM.md)
X_HANDLE = os.environ.get("X_HANDLE", "@basementjarvisu")
if X_HANDLE and not X_HANDLE.startswith("@"):
    X_HANDLE = "@" + X_HANDLE

MIN_BET = 21
MAX_BET = 21000
# Rail betting (v5): guests/spectators bet on seated players before the deal.
# Payouts are total return including stake, floored to whole sats.
MIN_RAIL_BET = 21
MAX_RAIL_BET = 2100
RAIL_SEAT_CAP = 21000  # max total rail amount per seat per round
RAIL_ODDS = {"win": 1.9, "lose": 1.9, "blackjack": 9.0, "bust": 3.5}
_RAIL_PAYOUT = {"win": (19, 10), "lose": (19, 10),
                "blackjack": (9, 1), "bust": (7, 2)}
FAUCET = 21000
MAX_DEPOSIT = 210000
MAX_WITHDRAW = 210000
# Tips + Wall of Fame (v6)
MIN_TIP = 1
MAX_TIP = 21000
TIP_RATE_LIMIT = 20  # per player per minute

SUITS = [("\u2660", False), ("\u2665", True), ("\u2666", True), ("\u2663", False)]
RANKS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]

LOCK = threading.RLock()

# --------------------------------------------------------------------------
# v7 PROOF core: SHA-256 everything, visible to everyone.
#
# Deck algorithm (exact, so anyone can recompute):
#   canonical deck = 6 decks; each deck suits [spade, heart, diamond, club],
#     ranks A,2..10,J,Q,K; card code = rank+suit, e.g. "A\u2660", "10\u2665".
#   server_seed = secrets.token_hex(32); commitment = sha256(server_seed)
#     published BEFORE any entropy is collected or card dealt.
#   client seeds: each contributor's raw seed is hashed sha256(seed);
#     sorted seed-hashes enter the mix (order of arrival cannot matter).
#   block entropy: Bitcoin tip block hash at round start (height if the
#     hash is unavailable, the literal "unavailable" if neither is).
#   final_seed = sha256(server_seed + "|" + ",".join(sorted client
#     seed-hashes) + "|" + block + "|" + shoe_id)   [hex strings, utf-8]
#   shuffle: Fisher-Yates with random.Random(int(final_seed, 16)):
#     for i from len(deck)-1 down to 1: j = rng.randrange(i+1); swap i,j.
#   Cards are drawn by popping from the END of the shuffled list, so the
#     first card dealt is deck[-1].
#   deck_commitment = sha256(canonical_json(deck codes) + final_seed),
#     fixed and published before the first card of the shoe is drawn.
#   At reshuffle the server seed, client seeds, block and full ordered
#     deck are revealed; anyone recomputes final_seed, shuffle and hashes.
#
# Honest limit: a server could grind server seeds BEFORE publishing the
# commitment. It cannot grind against the client seeds or the block hash,
# because neither exists/is known when the commitment is published - that
# is exactly why both are mixed in. Viewers should record the commitment
# (it is also published to Nostr when relays are configured).
#
# Hand/payment chains: every settled hand and every ledger entry carries
# prev_hash + hash = sha256(canonical_json(public fields incl. prev_hash)).
# Canonical JSON = json.dumps(obj, sort_keys=True, separators=(",",":"),
# ensure_ascii=False). Genesis prev_hash is 64 zeroes.
# --------------------------------------------------------------------------
GENESIS_HASH = "0" * 64
CUT_CARD = 78  # reshuffle when fewer than this many cards remain (75% dealt)


def sha256_hex(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def canonical_json(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False)


def canonical_hash(obj):
    return sha256_hex(canonical_json(obj))


def iso_ts(ts):
    if ts is None:
        return None
    return datetime.fromtimestamp(int(ts), timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ")


def card_code(card):
    return f"{card['rank']}{card['suit']}"


def canonical_deck():
    return [{"rank": r, "suit": s, "red": red}
            for _ in range(6) for (s, red) in SUITS for r in RANKS]


def shuffle_deck(final_seed):
    deck = canonical_deck()
    rng = random.Random(int(final_seed, 16))
    for i in range(len(deck) - 1, 0, -1):
        j = rng.randrange(i + 1)
        deck[i], deck[j] = deck[j], deck[i]
    return deck


def derive_final_seed(server_seed, client_seed_hashes, block, shoe_id):
    return sha256_hex("|".join(
        [server_seed, ",".join(sorted(client_seed_hashes)),
         str(block), shoe_id]))


def deck_commitment_for(deck, final_seed):
    return sha256_hex(canonical_json([card_code(c) for c in deck])
                      + final_seed)


def verify_deck_proof(server_seed, client_seeds, block, shoe_id,
                      client_seed_hashes=None):
    """Recompute a shoe from revealed material. client_seeds are raw
    contributor seeds; or pass client_seed_hashes directly."""
    if client_seed_hashes is None:
        client_seed_hashes = [sha256_hex(s) for s in (client_seeds or [])]
    final_seed = derive_final_seed(server_seed, client_seed_hashes,
                                   block, shoe_id)
    deck = shuffle_deck(final_seed)
    return {
        "shoe_id": shoe_id,
        "commitment": sha256_hex(server_seed),
        "client_seed_hashes": sorted(client_seed_hashes),
        "block": str(block),
        "final_seed": final_seed,
        "deck_commitment": deck_commitment_for(deck, final_seed),
        "deck": [card_code(c) for c in deck],
        "first_cards_dealt": [card_code(c) for c in reversed(deck[-12:])],
        "algorithm": ("final_seed=sha256(server_seed|sorted client "
                      "seed-hashes|block|shoe_id); Fisher-Yates "
                      "random.Random(int(final_seed,16)).randrange; "
                      "draw pops from end"),
    }


# --- Bitcoin block tip (height + hash), cached, honest on failure --------
_BLOCK_TIP_CACHE = {"at": 0.0, "value": None, "key": None}


def fetch_block_tip():
    """Return {height, hash, source} - height/hash None when unavailable.
    Never fabricates a height."""
    override_h = os.environ.get("BLOCK_TIP_HEIGHT", "")
    override_hash = os.environ.get("BLOCK_TIP_HASH", "")
    if override_h or override_hash:
        try:
            height = int(override_h) if override_h else None
        except ValueError:
            height = None
        return {"height": height, "hash": override_hash or None,
                "source": "env-override"}
    if not BLOCK_TIP_URL:
        return {"height": None, "hash": None, "source": "disabled"}
    now = time.time()
    cache = _BLOCK_TIP_CACHE
    if cache["value"] is not None and cache["key"] == BLOCK_TIP_URL:
        ttl = 30 if cache["value"]["height"] is not None else 10
        if now - cache["at"] < ttl:
            return cache["value"]
    height = block_hash = None
    try:
        req = urllib.request.Request(
            BLOCK_TIP_URL + "/blocks/tip/height",
            headers={"User-Agent": "21sats-blackjack/8"})
        with urllib.request.urlopen(req, timeout=BLOCK_TIP_TIMEOUT) as r:
            height = int(r.read().decode().strip())
    except Exception:
        height = None
    if height is not None:
        try:
            req = urllib.request.Request(
                BLOCK_TIP_URL + "/blocks/tip/hash",
                headers={"User-Agent": "21sats-blackjack/8"})
            with urllib.request.urlopen(req, timeout=BLOCK_TIP_TIMEOUT) as r:
                block_hash = r.read().decode().strip() or None
        except Exception:
            block_hash = None
    value = {"height": height, "hash": block_hash,
             "source": BLOCK_TIP_URL if height is not None else "unavailable"}
    cache.update(at=now, value=value, key=BLOCK_TIP_URL)
    return value


def round_name_for(height, round_id):
    if height is None:
        return (f"Block unavailable \u00b7 Round {round_id}",
                f"block-unavailable-round-{round_id}")
    return (f"Block {height:,} \u00b7 Round {round_id}",
            f"block-{height}-round-{round_id}")


def _new_round_stamp(round_id):
    tip = fetch_block_tip()
    name, slug = round_name_for(tip["height"], round_id)
    now = int(time.time())
    return {"round_id": round_id, "name": name, "slug": slug,
            "block_height": tip["height"], "block_hash": tip["hash"],
            "block_source": tip["source"], "named_ts": now,
            "named_at": iso_ts(now)}


def current_stamp():
    """Stamp for payments/history: the live round if one is running, else
    the pending (betting) round, naming it from the block tip on first
    use so escrows carry the same game name the round will be dealt as."""
    if GAME.get("phase") in ("insurance", "player", "done") and \
            GAME.get("round_name"):
        return {"round_id": GAME.get("round_id", 0),
                "name": GAME["round_name"], "slug": GAME.get("round_slug"),
                "block_height": GAME.get("block_height"),
                "block_hash": GAME.get("block_hash")}
    pending = GAME.get("pending_round")
    if not pending or pending.get("round_id") != GAME.get("round_id", 0) + 1:
        pending = _new_round_stamp(GAME.get("round_id", 0) + 1)
        GAME["pending_round"] = pending
    return pending


# --------------------------------------------------------------------------
# Storage
# --------------------------------------------------------------------------
def db():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DATA_DIR / "blackjack.db")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def _add_columns(c, table, columns):
    existing = [r[1] for r in c.execute(f"PRAGMA table_info({table})")]
    for name, decl in columns.items():
        if name not in existing:
            c.execute(f"ALTER TABLE {table} ADD COLUMN {name} {decl}")


def _ledger_canonical(row):
    """Public fields of a ledger entry - exactly what /api/proof/payments
    shows, so anyone can recompute entry_hash. ref itself (may hold a
    payment hash) is never published; only sha256(ref) enters the hash."""
    return {
        "id": row["id"], "ts": row["ts"], "player": row["player_label"],
        "currency": row["currency"], "delta": row["delta"],
        "balance_after": row["balance_after"], "reason": row["reason"],
        "ref_hash": sha256_hex(row["ref"] or ""),
        "block_height": row["block_height"],
        "block_hash": row["block_hash"],
        "round_name": row["round_name"], "round_slug": row["round_slug"],
        "backfilled": bool(row["backfilled"]),
        "prev_hash": row["prev_hash"],
    }


def _hand_canonical(row):
    try:
        detail = json.loads(row["detail"])
    except Exception:
        detail = {"raw": row["detail"]}
    return {
        "id": row["id"], "ts": row["ts"], "player": row["player_label"],
        "currency": row["currency"], "bet": row["bet"], "net": row["net"],
        "detail": detail,
        "block_height": row["block_height"],
        "block_hash": row["block_hash"],
        "round_name": row["round_name"], "round_slug": row["round_slug"],
        "shoe_id": row["shoe_id"],
        "shoe_commitment": row["shoe_commitment"],
        "deck_commitment": row["deck_commitment"],
        "backfilled": bool(row["backfilled"]),
        "prev_hash": row["prev_hash"],
    }


def _backfill_chains(c):
    """Chain pre-v7 hands/payments in id order, marked backfilled. Rows
    already chained are left untouched; linkage follows id order."""
    for table, hash_col, canon in (
            ("ledger", "entry_hash", _ledger_canonical),
            ("hands", "hand_hash", _hand_canonical)):
        prev = GENESIS_HASH
        for row in c.execute(f"SELECT * FROM {table} ORDER BY id ASC"):
            row = dict(row)
            if row.get(hash_col):
                prev = row[hash_col]
                continue
            if not row.get("player_label"):
                row["player_label"] = player_label(row.get("player") or GUEST, c)
            row["prev_hash"] = prev
            row["backfilled"] = 1
            digest = canonical_hash(canon(row))
            c.execute(
                f"UPDATE {table} SET player_label=?, prev_hash=?, "
                f"{hash_col}=?, backfilled=1 WHERE id=?",
                (row["player_label"], prev, digest, row["id"]))
            prev = digest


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
            CREATE TABLE IF NOT EXISTS cashu_deposits (
                token_hash TEXT PRIMARY KEY,
                ts INTEGER NOT NULL,
                mint TEXT NOT NULL,
                amount INTEGER NOT NULL,
                credited_amount INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'pending',
                player TEXT NOT NULL DEFAULT 'guest'
            );
            CREATE TABLE IF NOT EXISTS cashu_withdrawals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts INTEGER NOT NULL,
                mint TEXT NOT NULL,
                amount INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                token TEXT,
                detail TEXT NOT NULL DEFAULT '',
                player TEXT NOT NULL DEFAULT 'guest'
            );
            CREATE TABLE IF NOT EXISTS cashu_change (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts INTEGER NOT NULL,
                mint TEXT NOT NULL,
                amount INTEGER NOT NULL,
                proofs_json TEXT NOT NULL,
                token_hash TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS fedimint_deposits (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts INTEGER NOT NULL,
                amount INTEGER NOT NULL,
                bolt11 TEXT NOT NULL,
                payment_hash TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'pending',
                player TEXT NOT NULL DEFAULT 'guest'
            );
            CREATE TABLE IF NOT EXISTS fedimint_withdrawals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts INTEGER NOT NULL,
                amount INTEGER NOT NULL,
                bolt11 TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                detail TEXT NOT NULL DEFAULT '',
                player TEXT NOT NULL DEFAULT 'guest'
            );
            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts INTEGER NOT NULL,
                player TEXT NOT NULL,
                hand_id INTEGER NOT NULL,
                text TEXT NOT NULL,
                net INTEGER NOT NULL,
                currency TEXT NOT NULL,
                UNIQUE(player, hand_id)
            );
            CREATE TABLE IF NOT EXISTS comments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                post_id INTEGER NOT NULL,
                ts INTEGER NOT NULL,
                player TEXT NOT NULL,
                text TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS likes (
                post_id INTEGER NOT NULL,
                player TEXT NOT NULL,
                ts INTEGER NOT NULL,
                PRIMARY KEY (post_id, player)
            );
            CREATE TABLE IF NOT EXISTS rail_bets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts INTEGER NOT NULL,
                round_id INTEGER NOT NULL,
                bettor TEXT NOT NULL,
                seat_player TEXT NOT NULL,
                seat_index INTEGER NOT NULL,
                pick TEXT NOT NULL,
                amount INTEGER NOT NULL,
                currency TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                payout INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS tips (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts INTEGER NOT NULL,
                from_player TEXT NOT NULL,
                to_player TEXT NOT NULL,
                amount INTEGER NOT NULL,
                currency TEXT NOT NULL,
                message TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS guest_tokens (
                token_hash TEXT PRIMARY KEY,
                player TEXT NOT NULL,
                created INTEGER NOT NULL,
                migrated_to TEXT,
                migrated_ts INTEGER
            );
            CREATE TABLE IF NOT EXISTS waitlist (
                player TEXT PRIMARY KEY,
                bet INTEGER NOT NULL,
                currency TEXT NOT NULL,
                side_pairs INTEGER NOT NULL DEFAULT 0,
                side_21_3 INTEGER NOT NULL DEFAULT 0,
                joined_ts INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS invites (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code_hash TEXT NOT NULL UNIQUE,
                label TEXT NOT NULL DEFAULT '',
                max_uses INTEGER NOT NULL DEFAULT 1,
                uses INTEGER NOT NULL DEFAULT 0,
                expires_ts INTEGER,
                revoked INTEGER NOT NULL DEFAULT 0,
                created_ts INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS invite_redemptions (
                player TEXT NOT NULL,
                invite_id INTEGER NOT NULL,
                ts INTEGER NOT NULL,
                PRIMARY KEY (player, invite_id)
            );
            CREATE TABLE IF NOT EXISTS fedi_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                creator TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'founding',
                federation_id TEXT,
                invite_code TEXT,
                transcript_head TEXT NOT NULL DEFAULT '',
                created_ts INTEGER NOT NULL,
                completed_ts INTEGER
            );
            CREATE TABLE IF NOT EXISTS fedi_guardians (
                session_id INTEGER NOT NULL,
                slot INTEGER NOT NULL,
                player TEXT,
                invited_pubkey TEXT,
                invited_label TEXT NOT NULL DEFAULT '',
                name TEXT NOT NULL DEFAULT '',
                endpoint TEXT NOT NULL DEFAULT '',
                runs_core_lnd INTEGER NOT NULL DEFAULT 0,
                ready INTEGER NOT NULL DEFAULT 0,
                accepted_ts INTEGER,
                PRIMARY KEY (session_id, slot)
            );
            CREATE TABLE IF NOT EXISTS fedi_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                ts INTEGER NOT NULL,
                actor TEXT NOT NULL,
                type TEXT NOT NULL,
                detail TEXT NOT NULL,
                prev_hash TEXT NOT NULL,
                event_hash TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS registry_games (
                table_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                url TEXT NOT NULL,
                access TEXT NOT NULL,
                game_name TEXT NOT NULL DEFAULT '',
                block_height INTEGER,
                seats_taken INTEGER NOT NULL DEFAULT 0,
                seats_total INTEGER NOT NULL DEFAULT 5,
                phase TEXT NOT NULL DEFAULT 'betting',
                version INTEGER NOT NULL DEFAULT 9,
                dealer_node_pass INTEGER NOT NULL DEFAULT 0,
                real_sats INTEGER NOT NULL DEFAULT 0,
                table_npub TEXT,
                announced_ts INTEGER NOT NULL,
                last_seen INTEGER NOT NULL,
                expires_ts INTEGER NOT NULL,
                signature_verified INTEGER NOT NULL DEFAULT 0,
                genesis INTEGER NOT NULL DEFAULT 0,
                game_id TEXT NOT NULL DEFAULT 'blackjack'
            );
            CREATE TABLE IF NOT EXISTS reactions (
                post_id INTEGER NOT NULL, player TEXT NOT NULL,
                emoji TEXT NOT NULL, ts INTEGER NOT NULL,
                PRIMARY KEY (post_id, player, emoji));
            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER NOT NULL,
                actor TEXT NOT NULL, action TEXT NOT NULL,
                detail TEXT NOT NULL DEFAULT '');
            INSERT OR IGNORE INTO account (id, play_balance, real_balance)
            VALUES (1, %d, 0);
            """
            % FAUCET
        )
        # Migrate single-account DBs: guest player inherits the account.
        for table in ("ledger", "hands", "deposits", "withdrawals"):
            cols = [r[1] for r in c.execute(f"PRAGMA table_info({table})")]
            if "player" not in cols:
                c.execute(f"ALTER TABLE {table} ADD COLUMN player TEXT NOT NULL DEFAULT 'guest'")
        pcols = [r[1] for r in c.execute("PRAGMA table_info(players)")]
        if "display_name" not in pcols:
            c.execute("ALTER TABLE players ADD COLUMN display_name TEXT")
        # v7 PROOF columns: hash chains + block-height stamps.
        _add_columns(c, "ledger", {
            "player_label": "TEXT", "prev_hash": "TEXT",
            "entry_hash": "TEXT", "block_height": "INTEGER",
            "block_hash": "TEXT", "round_name": "TEXT",
            "round_slug": "TEXT", "backfilled": "INTEGER NOT NULL DEFAULT 0"})
        _add_columns(c, "hands", {
            "player_label": "TEXT", "prev_hash": "TEXT",
            "hand_hash": "TEXT", "block_height": "INTEGER",
            "block_hash": "TEXT", "round_name": "TEXT",
            "round_slug": "TEXT", "shoe_id": "TEXT",
            "shoe_commitment": "TEXT", "deck_commitment": "TEXT",
            "backfilled": "INTEGER NOT NULL DEFAULT 0"})
        _add_columns(c, "tips", {"block_height": "INTEGER",
                                 "round_name": "TEXT"})
        _add_columns(c, "rail_bets", {"block_height": "INTEGER",
                                      "round_name": "TEXT"})
        _add_columns(c, "posts", {"pinned": "INTEGER NOT NULL DEFAULT 0"})
        _add_columns(c, "registry_games",
                     {"genesis": "INTEGER NOT NULL DEFAULT 0",
                      "game_id": "TEXT NOT NULL DEFAULT 'blackjack'"})
        _backfill_chains(c)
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
    """Every payment: balance move + hash-chained, block-stamped ledger
    entry, atomically in the caller's transaction."""
    ensure_player(c, player)
    col = "play_balance" if currency == "play" else "real_balance"
    c.execute(f"UPDATE players SET {col} = {col} + ? WHERE pubkey=?", (delta, player))
    after = balances(c, player)[currency]
    if after < 0:
        raise ValueError("insufficient balance")
    stamp = current_stamp()
    prev_row = c.execute(
        "SELECT entry_hash FROM ledger ORDER BY id DESC LIMIT 1").fetchone()
    prev = prev_row["entry_hash"] if prev_row and prev_row["entry_hash"] \
        else GENESIS_HASH
    ts = int(time.time())
    label = player_label(player, c)
    cur = c.execute(
        "INSERT INTO ledger (ts, currency, delta, balance_after, reason, "
        "ref, player, player_label, prev_hash, block_height, block_hash, "
        "round_name, round_slug, backfilled) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,0)",
        (ts, currency, delta, after, reason, ref, player, label, prev,
         stamp["block_height"], stamp["block_hash"], stamp["name"],
         stamp["slug"]))
    row = {"id": cur.lastrowid, "ts": ts, "player_label": label,
           "currency": currency, "delta": delta, "balance_after": after,
           "reason": reason, "ref": ref,
           "block_height": stamp["block_height"],
           "block_hash": stamp["block_hash"], "round_name": stamp["name"],
           "round_slug": stamp["slug"], "backfilled": 0, "prev_hash": prev}
    c.execute("UPDATE ledger SET entry_hash=? WHERE id=?",
              (canonical_hash(_ledger_canonical(row)), cur.lastrowid))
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
    """One shoe, fully provable (see PROOF core above for the algorithm).

    Lifecycle: created with a published server-seed commitment and NO
    deck yet -> players/guests contribute client seeds during betting ->
    at the first deal the seed is finalized with client + block entropy,
    the deck commitment is fixed/published, then cards are drawn ->
    at reshuffle everything is revealed for recomputation."""

    def __init__(self):
        self.previous = None        # revealed previous shoe (dict)
        self.previous_seed = ""     # compat: previous server seed
        self._new_shoe()

    def _new_shoe(self):
        self.shoe_id = secrets.token_hex(8)
        self.server_seed = secrets.token_hex(32)
        self.commit = sha256_hex(self.server_seed)
        self.created_ts = int(time.time())
        self.client_seeds = []      # [{player,label,seed,seed_hash,ts}]
        self.finalized = False
        self.final_seed = None      # secret until reveal
        self.deck_commitment = None
        self.block_height = None
        self.block_hash = None
        self.block_entropy = None
        self.finalized_ts = None
        self.cards = []
        self.full_deck = []
        self.rounds_played = 0
        self.legacy = False
        # compat aliases
        self.seed = self.server_seed

    def add_client_seed(self, player, label, seed):
        entry = {"player": player, "label": label, "seed": seed,
                 "seed_hash": sha256_hex(seed), "ts": int(time.time())}
        self.client_seeds = [e for e in self.client_seeds
                             if e["player"] != player] + [entry]
        return entry

    def finalize(self, block_height, block_hash):
        """Mix entropy and fix the deck. Must run before any card of this
        shoe is drawn; the deck commitment is the pre-deal publication."""
        if self.finalized:
            return
        self.block_height = block_height
        self.block_hash = block_hash
        self.block_entropy = (block_hash or
                              (str(block_height) if block_height is not None
                               else "unavailable"))
        self.final_seed = derive_final_seed(
            self.server_seed,
            [e["seed_hash"] for e in self.client_seeds],
            self.block_entropy, self.shoe_id)
        self.full_deck = shuffle_deck(self.final_seed)
        self.cards = list(self.full_deck)
        self.deck_commitment = deck_commitment_for(self.full_deck,
                                                   self.final_seed)
        self.finalized = True
        self.finalized_ts = int(time.time())

    def reveal(self):
        return {
            "shoe_id": self.shoe_id,
            "server_seed": self.server_seed,
            "commitment": self.commit,
            "client_seeds": [{"label": e["label"], "seed": e["seed"],
                              "seed_hash": e["seed_hash"], "ts": e["ts"]}
                             for e in self.client_seeds],
            "block_height": self.block_height,
            "block_hash": self.block_hash,
            "block_entropy": self.block_entropy,
            "final_seed": self.final_seed,
            "deck_commitment": self.deck_commitment,
            "deck": [card_code(c) for c in self.full_deck],
            "rounds_played": self.rounds_played,
            "created_ts": self.created_ts,
            "finalized_ts": self.finalized_ts,
            "legacy": self.legacy,
        }

    def reshuffle(self, reveal=True):
        if reveal and self.finalized:
            self.previous = self.reveal()
            self.previous_seed = self.server_seed
        self._new_shoe()

    def draw(self):
        if not self.cards:
            # Emergency reshuffle: never let a hand die on an empty shoe.
            # No betting window, so block entropy only - transcript says so.
            self.reshuffle()
            tip = fetch_block_tip()
            self.finalize(tip["height"], tip["hash"])
        return self.cards.pop()

    def entropy_transcript(self):
        return {
            "shoe_id": self.shoe_id,
            "server_commitment": self.commit,
            "commitment_published_ts": self.created_ts,
            "client_seeds": [{"label": e["label"], "seed": e["seed"],
                              "seed_hash": e["seed_hash"], "ts": e["ts"]}
                             for e in self.client_seeds],
            "client_seed_count": len(self.client_seeds),
            "block_height": self.block_height,
            "block_hash": self.block_hash,
            "block_entropy": self.block_entropy,
            "finalized": self.finalized,
            "finalized_ts": self.finalized_ts,
            "deck_commitment": self.deck_commitment,
            "note": ("No client seeds contributed - server + block entropy "
                     "only." if self.finalized and not self.client_seeds
                     else "Contribute a client seed during betting to mix "
                          "your entropy into the shuffle."
                     if not self.finalized else
                     "Seed finalized with client + block entropy; server "
                     "seed revealed at reshuffle."),
        }

    def public(self):
        return {
            "shoe_id": self.shoe_id,
            "cards_left": len(self.cards),
            "commitment": self.commit,
            "deck_commitment": self.deck_commitment,
            "finalized": self.finalized,
            "entropy": self.entropy_transcript(),
            "previous_seed": self.previous_seed or None,
            "previous": self.previous,
        }

    def to_json(self):
        return json.dumps({
            "shoe_id": self.shoe_id, "server_seed": self.server_seed,
            "commit": self.commit, "created_ts": self.created_ts,
            "client_seeds": self.client_seeds,
            "finalized": self.finalized, "final_seed": self.final_seed,
            "deck_commitment": self.deck_commitment,
            "block_height": self.block_height,
            "block_hash": self.block_hash,
            "block_entropy": self.block_entropy,
            "finalized_ts": self.finalized_ts, "cards": self.cards,
            "full_deck": self.full_deck,
            "rounds_played": self.rounds_played, "legacy": self.legacy,
            "previous": self.previous,
            "previous_seed": self.previous_seed})

    def from_json(self, raw):
        d = json.loads(raw)
        self.shoe_id = d["shoe_id"]
        self.server_seed = d["server_seed"]
        self.seed = self.server_seed
        self.commit = d["commit"]
        self.created_ts = d.get("created_ts") or int(time.time())
        self.client_seeds = d.get("client_seeds") or []
        self.finalized = bool(d.get("finalized"))
        self.final_seed = d.get("final_seed")
        self.deck_commitment = d.get("deck_commitment")
        self.block_height = d.get("block_height")
        self.block_hash = d.get("block_hash")
        self.block_entropy = d.get("block_entropy")
        self.finalized_ts = d.get("finalized_ts")
        self.cards = d.get("cards") or []
        self.full_deck = d.get("full_deck") or []
        self.rounds_played = d.get("rounds_played") or 0
        self.legacy = bool(d.get("legacy"))
        self.previous = d.get("previous")
        self.previous_seed = d.get("previous_seed") or ""


# --------------------------------------------------------------------------
# Game state (multiplayer private table, persisted so a restart recovers)
# --------------------------------------------------------------------------
MAX_SEATS = 5
MIN_SIDE_BET = 21
MAX_SIDE_BET = 2100

GAME = {
    "version": VERSION,
    "mode": "multiplayer",  # multiplayer | solo (per-player session)
    "solo_player": None,
    "round_id": 0,
    "phase": "betting",  # betting | insurance | player | done
    "dealer": [],
    "seats": [],
    "active_seat": 0,
    "message": "Place your bet, sir.",
    "stats": {"hands": 0, "wins": 0, "losses": 0, "pushes": 0, "blackjacks": 0},
    # v7: every game is named after the Bitcoin block height it starts at.
    "round_name": None, "round_slug": None, "block_height": None,
    "block_hash": None, "started_ts": None, "pending_round": None,
    "proof_published_round": 0,
}
SHOE = Shoe()


def save_game(c):
    # Solo sessions persist under their own key; the multiplayer table
    # state ("game") is never overwritten by a solo hand.
    if GAME.get("mode") == "solo" and GAME.get("solo_player"):
        kv_set(c, "solo_game:" + str(GAME["solo_player"]), json.dumps(GAME))
    else:
        kv_set(c, "game", json.dumps(GAME))
    kv_set(c, "shoe_state", SHOE.to_json())
    # legacy keys kept in sync for downgrade safety
    kv_set(c, "shoe_seed", SHOE.server_seed)
    kv_set(c, "shoe_cards", json.dumps(SHOE.cards))
    kv_set(c, "shoe_previous_seed", SHOE.previous_seed)


def _fresh_game(message="Place your bet, sir."):
    stats = GAME.get("stats") or {"hands": 0, "wins": 0, "losses": 0,
                                   "pushes": 0, "blackjacks": 0}
    round_id = GAME.get("round_id", 0)
    GAME.clear()
    GAME.update(version=VERSION, mode="multiplayer", solo_player=None,
                round_id=round_id, phase="betting",
                dealer=[], seats=[], active_seat=0, message=message,
                stats=stats, round_name=None, round_slug=None,
                block_height=None, block_hash=None, started_ts=None,
                pending_round=None, proof_published_round=0)


def load_game():
    with db() as c:
        raw = kv_get(c, "game")
        if raw:
            saved = json.loads(raw)
            if "seats" not in saved:
                # v2 single-player save. Mid-hand escrow was already
                # deducted, so refund it rather than eating the bet.
                GAME.update(saved)
                if saved.get("phase") in ("player", "insurance"):
                    player = saved.get("player", GUEST)
                    currency = saved.get("currency", "play")
                    refund = sum(h.get("bet", 0) for h in saved.get("hands", []))
                    if saved.get("insurance_taken"):
                        refund += saved.get("insurance_bet", 0)
                    if refund:
                        adjust(c, currency, refund,
                               "v3 migration refund (interrupted v2 hand)",
                               player=player)
                    print(f"v3 migration: refunded {refund} {currency} sats "
                          f"to interrupted v2 hand", flush=True)
                    _fresh_game("Table upgraded to v3. Interrupted hand refunded - place your bet, sir.")
                elif saved.get("phase") == "done" and saved.get("hands"):
                    _fresh_game(saved.get("message", "Place your bet, sir."))
                    GAME["phase"] = "done"
                    GAME["dealer"] = saved.get("dealer", [])
                    GAME["seats"] = [{
                        "player": saved.get("player", GUEST),
                        "bet": saved["hands"][0].get("bet", 0),
                        "currency": saved.get("currency", "play"),
                        "hands": saved["hands"], "active_hand": 0,
                        "insurance_bet": saved.get("insurance_bet", 0),
                        "insurance_taken": bool(saved.get("insurance_taken")),
                        "insurance_decided": True,
                        "side_pairs": 0, "side_21_3": 0, "side_results": {},
                        "net": None, "total_bet": 0, "done": True, "settled": True,
                    }]
                else:
                    _fresh_game()
                save_game(c)
            else:
                GAME.clear()
                GAME.update(saved)
                GAME["version"] = VERSION
                GAME.setdefault("round_id", 0)
                GAME.setdefault("active_seat", 0)
                GAME.setdefault("seats", [])
                GAME.setdefault("dealer", [])
                GAME.setdefault("stats", {"hands": 0, "wins": 0, "losses": 0,
                                           "pushes": 0, "blackjacks": 0})
                for key in ("round_name", "round_slug", "block_height",
                            "block_hash", "started_ts", "pending_round"):
                    GAME.setdefault(key, None)
                GAME.setdefault("proof_published_round", 0)
                GAME.setdefault("mode", "multiplayer")
                GAME.setdefault("solo_player", None)
        _reconcile_rail_on_load(c)
        shoe_raw = kv_get(c, "shoe_state")
        if shoe_raw:
            SHOE.from_json(shoe_raw)
        else:
            seed = kv_get(c, "shoe_seed")
            cards = kv_get(c, "shoe_cards")
            if seed and cards:
                # Pre-v7 shoe: keep dealing it, honestly marked legacy -
                # its full deck was never committed, so it cannot be
                # retro-proven. The next shoe is fully provable.
                SHOE.shoe_id = "legacy-" + sha256_hex(seed)[:12]
                SHOE.server_seed = seed
                SHOE.seed = seed
                SHOE.commit = sha256_hex(seed)
                SHOE.cards = json.loads(cards)
                SHOE.full_deck = []
                SHOE.finalized = True
                SHOE.final_seed = seed
                SHOE.deck_commitment = None
                SHOE.legacy = True
                SHOE.previous_seed = kv_get(c, "shoe_previous_seed", "") or ""


def player_label(player, c=None):
    if c is not None:
        try:
            row = c.execute("SELECT display_name FROM players WHERE pubkey=?",
                            (player,)).fetchone()
            if row and row["display_name"]:
                return row["display_name"]
        except Exception:
            pass
    if player == GUEST:
        return "guest"
    if isinstance(player, str) and player.startswith("guest:"):
        return "guest-" + player[6:12]
    try:
        return nostr_lib.npub_encode(player)
    except Exception:
        return str(player)[:16]


def _seat_of(player):
    for i, s in enumerate(GAME["seats"]):
        if s["player"] == player:
            return i, s
    return None, None


def _public_seat(s, player, c=None):
    hands = []
    for h in s["hands"]:
        v = hand_value(h["cards"]) if h["cards"] else {"total": 0, "soft": False}
        hands.append({**h, "total": v["total"], "soft": v["soft"]})
    return {
        "player": _short_label(s["player"], c),
        "you": s["player"] == player,
        "bet": s["bet"],
        "currency": s["currency"],
        "hands": hands,
        "active_hand": s.get("active_hand", 0),
        "insurance_bet": s.get("insurance_bet", 0),
        "insurance_taken": bool(s.get("insurance_taken")),
        "insurance_decided": bool(s.get("insurance_decided")),
        "side_pairs": s.get("side_pairs", 0),
        "side_21_3": s.get("side_21_3", 0),
        "side_results": s.get("side_results", {}),
        "net": s.get("net"),
        "main_net": s.get("main_net"),
        "hand_id": s.get("hand_id"),
        "done": bool(s.get("done")),
    }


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
    seats = [_public_seat(s, player, c) for s in GAME["seats"]]
    # Backward-compat view: caller's seat if seated, else the active seat.
    my_idx, my_seat = _seat_of(player)
    if my_seat is not None:
        view_idx, view = my_idx, seats[my_idx]
    elif seats:
        view_idx = min(GAME.get("active_seat", 0), len(seats) - 1)
        view = seats[view_idx]
    else:
        view_idx, view = 0, None
    is_turn = False
    if my_seat is not None:
        if GAME["phase"] == "player" and GAME.get("active_seat") == my_idx:
            is_turn = True
        elif GAME["phase"] == "insurance" and not my_seat.get("insurance_decided"):
            is_turn = True
    _cashier = cashier_status()
    _fedi = fedi_view(c, player)
    _fedimint = fedimint_status()
    if (_fedi["session"] or {}).get("federation_id"):
        _fedimint["linked_federation_id"] = _fedi["session"]["federation_id"]
        _fedimint["linked_invite_code"] = _fedi["session"]["invite_code"]
    return {
        "version": VERSION,
        "game": game_view(),
        "round_id": GAME.get("round_id", 0),
        "phase": GAME["phase"],
        "dealer": dealer,
        "dealer_score": dealer_score,
        "seats": seats,
        "active_seat": GAME.get("active_seat", 0),
        "max_seats": MAX_SEATS,
        # v2 compatibility fields
        "currency": view["currency"] if view else "play",
        "hands": view["hands"] if view else [],
        "active": view["active_hand"] if view else 0,
        "insurance_bet": view["insurance_bet"] if view else 0,
        "message": GAME["message"],
        "stats": GAME["stats"],
        "balances": balances(c, player),
        "player": {
            "pubkey": player if _is_pubkey(player) else None,
            "npub": nostr_lib.npub_encode(player) if _is_pubkey(player) else None,
            "guest": not _is_pubkey(player),
            "guest_token_identity": isinstance(player, str) and player.startswith("guest:"),
            "label": _short_label(player, c),
            "display_name": _display_name(c, player),
            "is_turn_player": is_turn,
            "seated": my_seat is not None,
            "seat_index": my_idx,
        },
        "nostr": {
            "relays": len(NOSTR_RELAYS),
            "publish_results": NOSTR_PUBLISH,
            "table_npub": table_npub(),
        },
        "limits": {"min_bet": MIN_BET, "max_bet": MAX_BET, "faucet": FAUCET,
                   "min_side_bet": MIN_SIDE_BET, "max_side_bet": MAX_SIDE_BET,
                   "max_seats": MAX_SEATS,
                   "min_rail_bet": MIN_RAIL_BET, "max_rail_bet": MAX_RAIL_BET,
                   "rail_seat_cap": RAIL_SEAT_CAP},
        "rail_bets": _rail_bets_for_state(c, player),
        "rail": {"odds": RAIL_ODDS, "min_bet": MIN_RAIL_BET,
                 "max_bet": MAX_RAIL_BET, "seat_cap": RAIL_SEAT_CAP,
                 "open": GAME["phase"] == "betting" and bool(GAME["seats"]),
                 "note": "Rail bets close when the round is dealt. "
                         "Win/lose is the seat's main-game net only "
                         "(side bets and insurance excluded); a push "
                         "refunds win/lose picks."},
        "shoe": SHOE.public(),
        "proof": proof_summary(c, recent=0),
        "access": access_view(c, player),
        "registry": registry_view(c),
        "dealer_node": dealer_node_check(cashier=_cashier),
        "fedi": _fedi,
        "cashier": _cashier,
        "cashu": cashu_status(),
        "fedimint": _fedimint,
        "private_table": True,
        "transparency": {"version": VERSION, "license": "MIT",
                         "source_url": SOURCE_URL, "open_source": True,
                         "bitcoin_only": True, "denomination": "sats",
                         "proof": "SHA-256 decks, hands and payments; "
                                  "games named by block height",
                         "access": "per-game anyone / invite-only; proof "
                                   "always public",
                         "dealer_node": "dealer runs Bitcoin Core + LND "
                                        "locally; real sats gated on it",
                         "fedi": "found a 4-guardian federation in-game; "
                                 "transcript hash-chained",
                         "lobby": "lobby-first: games list at /, hosted "
                                  "games public and private, catalog at "
                                  "/api/games; any table can run a registry",
                         "doctrine": "everything starts with NIP + "
                                     "Bitcoin; Bitcoin node + Lightning "
                                     "games + Nostr; all games run off "
                                     "the dealer's laptop / local setup"},
        "social": {"table_name": TABLE_NAME, "x_handle": X_HANDLE},
        "announcement": {"motd": kv_get(c, "motd", ""),
                         "maintenance": kv_get(c, "maintenance", "0") == "1"},
        "solo": _solo_public(c, player),
        "spectators": spectator_count(),
        "tournament": tournament_view(c),
        "waitlist": waitlist_view(c, player),
        "wall": wall_of_fame(c, player, recent_limit=5),
        "tips": {"min_tip": MIN_TIP, "max_tip": MAX_TIP,
                 "note": "Tip a seated player; top tippers make the Wall of Fame."},
    }


# ---- v7 PROOF: public, no login - table, dealer, players, guests, viewers
def game_view():
    pending = GAME.get("pending_round")
    if GAME.get("phase") in ("insurance", "player", "done") and \
            GAME.get("round_name"):
        return {"name": GAME["round_name"], "slug": GAME.get("round_slug"),
                "round_id": GAME.get("round_id", 0),
                "phase": GAME["phase"],
                "block_height": GAME.get("block_height"),
                "block_hash": GAME.get("block_hash"),
                "started_ts": GAME.get("started_ts"),
                "started_at": iso_ts(GAME.get("started_ts")),
                "shoe_id": SHOE.shoe_id}
    if pending:
        return {"name": pending["name"], "slug": pending["slug"],
                "round_id": pending["round_id"], "phase": GAME["phase"],
                "block_height": pending["block_height"],
                "block_hash": pending["block_hash"],
                "started_ts": None, "started_at": None,
                "named_at": pending.get("named_at"),
                "shoe_id": SHOE.shoe_id}
    # Nothing named yet: peek at the tip (cached) for display only; the
    # binding name is fixed when betting opens / the round is dealt.
    tip = fetch_block_tip()
    name, slug = round_name_for(tip["height"], GAME.get("round_id", 0) + 1)
    return {"name": name, "slug": slug,
            "round_id": GAME.get("round_id", 0) + 1, "phase": GAME["phase"],
            "block_height": tip["height"], "block_hash": tip["hash"],
            "block_source": tip["source"], "started_ts": None,
            "started_at": None, "shoe_id": SHOE.shoe_id}


def _chain_head(c, table, hash_col):
    row = c.execute(
        f"SELECT COUNT(*) AS n, (SELECT {hash_col} FROM {table} "
        f"ORDER BY id DESC LIMIT 1) AS head FROM {table}").fetchone()
    return {"count": row["n"], "head": row["head"] or GENESIS_HASH}


def _payment_view(row):
    view = _ledger_canonical(dict(row))
    view["entry_hash"] = row["entry_hash"]
    view["at"] = iso_ts(row["ts"])
    return view


def _hand_view(row):
    view = _hand_canonical(dict(row))
    view["hand_hash"] = row["hand_hash"]
    view["at"] = iso_ts(row["ts"])
    return view


def proof_hands(c, limit=50):
    limit = max(1, min(200, int(limit)))
    rows = c.execute("SELECT * FROM hands ORDER BY id DESC LIMIT ?",
                     (limit,)).fetchall()
    return {"hands": [_hand_view(r) for r in rows],
            "chain": _chain_head(c, "hands", "hand_hash")}


def proof_payments(c, limit=50):
    limit = max(1, min(200, int(limit)))
    rows = c.execute("SELECT * FROM ledger ORDER BY id DESC LIMIT ?",
                     (limit,)).fetchall()
    return {"payments": [_payment_view(r) for r in rows],
            "chain": _chain_head(c, "ledger", "entry_hash")}


def _verify_chain(c, table, hash_col, canon):
    prev = GENESIS_HASH
    count = 0
    for row in c.execute(f"SELECT * FROM {table} ORDER BY id ASC"):
        count += 1
        if row["prev_hash"] != prev or not row[hash_col] or \
                canonical_hash(canon(dict(row))) != row[hash_col]:
            return {"ok": False, "count": count, "broken_at": row["id"],
                    "head": prev}
        prev = row[hash_col]
    return {"ok": True, "count": count, "broken_at": None, "head": prev}


def verify_chains(c):
    hands = _verify_chain(c, "hands", "hand_hash", _hand_canonical)
    payments = _verify_chain(c, "ledger", "entry_hash", _ledger_canonical)
    return {"ok": hands["ok"] and payments["ok"],
            "hands": hands, "payments": payments,
            "checked_at": iso_ts(int(time.time()))}


def proof_summary(c, recent=10):
    _fedi = fedi_view(c)
    summary = {
        "version": VERSION,
        "game": game_view(),
        "access": {"mode": access_mode(c),
                   "pending_mode": pending_access_mode(c),
                   "note": "proof is public in both anyone and "
                           "invite-only games"},
        "dealer_node": dealer_node_check(),
        "fedi": {"status": _fedi["status"],
                 "name": (_fedi["session"] or {}).get("name"),
                 "guardians_ready": _fedi["guardians_ready"],
                 "guardians_required": FEDI_GUARDIANS,
                 "threshold": _fedi["threshold"],
                 "federation_id": (_fedi["session"] or {}).get(
                     "federation_id"),
                 "transcript_head": (_fedi["session"] or {}).get(
                     "transcript_head")},
        "shoe": SHOE.public(),
        "chains": {"hands": _chain_head(c, "hands", "hand_hash"),
                   "payments": _chain_head(c, "ledger", "entry_hash")},
        "algorithm": {
            "deck": ("commitment=sha256(server_seed) published before "
                     "entropy; final_seed=sha256(server_seed|sorted "
                     "client seed-hashes|block hash|shoe_id); "
                     "Fisher-Yates random.Random(int(final_seed,16)); "
                     "deck_commitment=sha256(canonical deck codes + "
                     "final_seed) fixed before first card; seed+deck "
                     "revealed at reshuffle"),
            "hands": "hand_hash=sha256(canonical JSON incl. prev_hash)",
            "payments": "entry_hash=sha256(canonical JSON incl. prev_hash)",
            "canonical_json": ("json.dumps(sort_keys=True, "
                               "separators=(',',':'), ensure_ascii=False)"),
            "honest_limits": [
                "A server could grind seeds before publishing the "
                "commitment; it cannot grind against client seeds or "
                "the block hash, which do not exist yet at commitment "
                "time - that is why both are mixed in.",
                "Hash chains prove history was not altered after the "
                "fact only if viewers record/publish chain heads (Nostr "
                "publication anchors them when relays are set).",
                "Block height is null when the tip source is "
                "unreachable - never fabricated.",
            ],
        },
        "endpoints": ["/api/proof", "/api/proof/hands",
                      "/api/proof/payments", "/api/proof/verify-chain",
                      "POST /api/proof/verify", "POST /api/entropy",
                      "/api/dealer/node-check", "/api/fedi"],
    }
    if recent:
        summary["recent_hands"] = proof_hands(c, recent)["hands"]
        summary["recent_payments"] = proof_payments(c, recent)["payments"]
    return summary


def contribute_entropy(c, seed, player=GUEST):
    # Betting phase, or the done table after a reshuffle opened a fresh
    # shoe whose first round has not been seated yet.
    if GAME["phase"] not in ("betting", "done"):
        raise ValueError("client seeds are collected during betting, "
                         "before the deal")
    if SHOE.finalized:
        raise ValueError("this shoe is already finalized - your seed "
                         "counts from the next shoe")
    if not isinstance(seed, str) or not (1 <= len(seed.strip()) <= 128) or \
            not all(ch.isprintable() for ch in seed):
        raise ValueError("seed must be 1 to 128 printable characters "
                         "(it becomes public in the entropy transcript)")
    seed = seed.strip()
    entry = SHOE.add_client_seed(player, _short_label(player, c), seed)
    save_game(c)
    return {"ok": True, "your_seed_hash": entry["seed_hash"],
            "entropy": SHOE.entropy_transcript(),
            "note": "Your seed is public in the transcript and mixed into "
                    "the shuffle at the deal."}


def _validate_bet(bet, currency):
    if currency not in ("play", "real"):
        raise ValueError("currency must be play or real")
    if not isinstance(bet, int) or isinstance(bet, bool) or bet < MIN_BET or bet > MAX_BET:
        raise ValueError(f"bet must be {MIN_BET} to {MAX_BET} sats")
    if currency == "real":
        require_real_sats()


def _validate_side(amount, name):
    if amount is None:
        return 0
    if not isinstance(amount, int) or isinstance(amount, bool) or \
            not (amount == 0 or MIN_SIDE_BET <= amount <= MAX_SIDE_BET):
        raise ValueError(f"{name} side bet must be 0 or {MIN_SIDE_BET} to {MAX_SIDE_BET} sats")
    return amount


def take_seat(c, bet, currency, player=GUEST, side_pairs=0, side_21_3=0):
    if kv_get(c, "maintenance", "0") == "1":
        raise ValueError("table is in maintenance mode - viewing, proof "
                         "and withdrawals stay open")
    if GAME["phase"] in ("player", "insurance"):
        raise ValueError("a round is already in play - join the waitlist")
    apply_pending_access(c)
    require_table_access(c, player, "take a seat")
    _validate_bet(bet, currency)
    side_pairs = _validate_side(side_pairs, "perfect pairs")
    side_21_3 = _validate_side(side_21_3, "21+3")
    if GAME["phase"] == "done":
        # New round: clear the finished table before seating. Settle any
        # rail bets left pending by an interrupted settlement first.
        _settle_rail_bets(c)
        GAME.update(phase="betting", dealer=[], seats=[], active_seat=0)
        # Waitlist priority: veterans are seated before new arrivals.
        # (Never into a solo session - solo is one player vs dealer.)
        if GAME.get("mode") != "solo":
            _promote_waitlist(c)
    if len(GAME["seats"]) >= MAX_SEATS:
        raise ValueError(f"table is full ({MAX_SEATS} seats) - join the waitlist")
    if _seat_of(player)[1] is not None:
        raise ValueError("you already have a seat this round")
    _seat_player(c, bet, currency, player, side_pairs, side_21_3)


def _seat_player(c, bet, currency, player, side_pairs=0, side_21_3=0):
    """Escrow + seat without phase/full checks (callers enforce those)."""
    side_pairs = _validate_side(side_pairs, "perfect pairs")
    side_21_3 = _validate_side(side_21_3, "21+3")
    total = bet + side_pairs + side_21_3
    if balances(c, player)[currency] < total:
        raise ValueError("insufficient balance for bet plus side bets")
    adjust(c, currency, -bet, "bet escrow", player=player)
    if side_pairs:
        adjust(c, currency, -side_pairs, "side bet escrow (perfect pairs)", player=player)
    if side_21_3:
        adjust(c, currency, -side_21_3, "side bet escrow (21+3)", player=player)
    GAME["seats"].append({
        "player": player, "bet": bet, "currency": currency,
        "hands": [{"cards": [], "bet": bet, "done": False, "doubled": False,
                   "split_aces": False, "from_split": False, "result": ""}],
        "active_hand": 0,
        "insurance_bet": bet // 2, "insurance_taken": False,
        "insurance_decided": False,
        "side_pairs": side_pairs, "side_21_3": side_21_3, "side_results": {},
        "net": -total, "main_net": -bet, "total_bet": total,
        "done": False, "settled": False,
    })
    GAME["message"] = (f"{len(GAME['seats'])} of {MAX_SEATS} seats taken. "
                       "Any seated player may deal the round.")
    save_game(c)


# ---- rail betting (v5): guests bet on the seated players ------------------
# Anyone who is not the seat's player - pure guests/spectators and seated
# players backing (or fading) other seats - may bet on a seat during the
# betting phase, before any cards are seen. The solo auto-deal flow has no
# betting window, so rail betting needs seats reserved first.
# Outcomes use the seat's MAIN-GAME net only: side bets and insurance are
# excluded. Push (main net 0) refunds win/lose picks.

def _current_rail_round_id():
    """Rail bets placed while betting belong to the round about to be dealt
    (round_id increments in _start_round); afterwards they are that round's."""
    rid = GAME.get("round_id", 0)
    return rid + 1 if GAME["phase"] == "betting" else rid


def _rail_view(row, player=GUEST):
    return {
        "id": row["id"], "ts": row["ts"], "round_id": row["round_id"],
        "bettor": _short_label(row["bettor"]), "you": row["bettor"] == player,
        "seat_player": _short_label(row["seat_player"]),
        "seat": row["seat_index"], "pick": row["pick"],
        "amount": row["amount"], "currency": row["currency"],
        "status": row["status"], "payout": row["payout"],
        "odds": RAIL_ODDS[row["pick"]],
        "block_height": row["block_height"] if "block_height" in row.keys() else None,
        "round_name": row["round_name"] if "round_name" in row.keys() else None,
    }


def _rail_bets_for_state(c, player=GUEST):
    rows = c.execute(
        "SELECT * FROM rail_bets WHERE round_id=? ORDER BY id ASC",
        (_current_rail_round_id(),)).fetchall()
    return [_rail_view(r, player) for r in rows]


def place_rail_bet(c, seat_index, pick, amount, currency, player=GUEST):
    require_table_access(c, player, "rail-bet")
    if GAME["phase"] != "betting" or not GAME["seats"]:
        raise ValueError(
            "rail betting is open only while seats are reserved and before "
            "the deal - no betting after cards are seen (the solo auto-deal "
            "flow has no rail window; take seats first)")
    if pick not in RAIL_ODDS:
        raise ValueError("pick must be win, lose, blackjack or bust")
    if not isinstance(seat_index, int) or isinstance(seat_index, bool) or \
            not (0 <= seat_index < len(GAME["seats"])):
        raise ValueError("seat must be the index of a reserved seat")
    _validate_bet(amount, currency)  # currency + real-sats gates
    if amount > MAX_RAIL_BET:
        raise ValueError(f"rail bet must be {MIN_RAIL_BET} to {MAX_RAIL_BET} sats")
    seat = GAME["seats"][seat_index]
    if seat["player"] == player:
        raise ValueError("you cannot rail-bet your own seat")
    rid = _current_rail_round_id()
    dup = c.execute(
        "SELECT 1 FROM rail_bets WHERE round_id=? AND bettor=? AND "
        "seat_index=? AND status='pending'", (rid, player, seat_index)).fetchone()
    if dup:
        raise ValueError("one rail bet per player per seat per round")
    exposure = c.execute(
        "SELECT COALESCE(SUM(amount),0) FROM rail_bets WHERE round_id=? "
        "AND seat_index=? AND status='pending'", (rid, seat_index)).fetchone()[0]
    if exposure + amount > RAIL_SEAT_CAP:
        raise ValueError(
            f"rail cap reached for seat {seat_index + 1} "
            f"({RAIL_SEAT_CAP} sats total per seat per round)")
    if balances(c, player)[currency] < amount:
        raise ValueError("insufficient balance for that rail bet")
    adjust(c, currency, -amount, "rail bet escrow",
           ref=f"round {rid} seat {seat_index + 1} {pick}", player=player)
    stamp = current_stamp()
    cur = c.execute(
        "INSERT INTO rail_bets (ts, round_id, bettor, seat_player, "
        "seat_index, pick, amount, currency, status, payout, "
        "block_height, round_name) "
        "VALUES (?,?,?,?,?,?,?,?, 'pending', 0, ?, ?)",
        (int(time.time()), rid, player, seat["player"], seat_index, pick,
         amount, currency, stamp["block_height"], stamp["name"]))
    GAME["message"] = (
        f"Rail bet: {_short_label(player)} backs seat {seat_index + 1} "
        f"({pick}) for {amount} {currency} sats at {RAIL_ODDS[pick]}x.")
    save_game(c)
    row = c.execute("SELECT * FROM rail_bets WHERE id=?",
                    (cur.lastrowid,)).fetchone()
    return _rail_view(row, player)


def rail_history(c, player=GUEST, limit=50):
    rows = c.execute(
        "SELECT * FROM rail_bets WHERE bettor=? ORDER BY id DESC LIMIT ?",
        (player, max(1, min(100, int(limit))))).fetchall()
    return {"rail_bets": [_rail_view(r, player) for r in rows]}


def _seat_main_net(seat):
    if seat.get("main_net") is not None:
        return seat["main_net"]
    return seat.get("net") or 0  # pre-v5 seat fallback


def _settle_rail_bets(c):
    """Settle pending rail bets for the current round. Returns messages."""
    if GAME.get("mode") == "solo":
        # No rail betting on solo hands; never touch the multiplayer
        # round's pending rail bets from a solo settle.
        return []
    rows = c.execute(
        "SELECT * FROM rail_bets WHERE round_id=? AND status='pending' "
        "ORDER BY id ASC", (GAME.get("round_id", 0),)).fetchall()
    msgs = []
    for row in rows:
        idx = row["seat_index"]
        if not (0 <= idx < len(GAME["seats"])):
            adjust(c, row["currency"], row["amount"], "rail bet refund",
                   ref=f"round {row['round_id']} seat gone",
                   player=row["bettor"])
            c.execute("UPDATE rail_bets SET status='refunded', payout=? "
                      "WHERE id=?", (row["amount"], row["id"]))
            continue
        seat = GAME["seats"][idx]
        main_net = _seat_main_net(seat)
        first = seat["hands"][0]["cards"] if seat["hands"] else []
        is_bj = is_blackjack(first) if len(first) == 2 else False
        is_bust = bool(seat["hands"]) and all(
            hand_value(h["cards"])["total"] > 21 for h in seat["hands"])
        pick, amount = row["pick"], row["amount"]
        if pick in ("win", "lose") and main_net == 0:
            status, payout, reason = "refunded", amount, "rail bet refund"
        elif (pick == "win" and main_net > 0) or \
                (pick == "lose" and main_net < 0) or \
                (pick == "blackjack" and is_bj) or \
                (pick == "bust" and is_bust):
            num, den = _RAIL_PAYOUT[pick]
            status, payout, reason = "won", amount * num // den, "rail bet payout"
        else:
            status, payout, reason = "lost", 0, None
        if payout:
            adjust(c, row["currency"], payout, reason,
                   ref=f"round {row['round_id']} seat {idx + 1} {pick}",
                   player=row["bettor"])
        c.execute("UPDATE rail_bets SET status=?, payout=? WHERE id=?",
                  (status, payout, row["id"]))
        label = _short_label(row["bettor"])
        if status == "won":
            msgs.append(f"Rail: {label} {pick} on seat {idx + 1} pays "
                        f"{payout} {row['currency']} sats.")
        elif status == "refunded":
            msgs.append(f"Rail: {label} {pick} on seat {idx + 1} refunded "
                        f"(push).")
        else:
            msgs.append(f"Rail: {label} {pick} on seat {idx + 1} loses "
                        f"{amount}.")
    return msgs


def _refund_pending_rail(c, reason):
    rows = c.execute(
        "SELECT * FROM rail_bets WHERE status='pending'").fetchall()
    for row in rows:
        adjust(c, row["currency"], row["amount"], "rail bet refund",
               ref=reason, player=row["bettor"])
        c.execute("UPDATE rail_bets SET status='refunded', payout=? WHERE id=?",
                  (row["amount"], row["id"]))
    return len(rows)


def _reconcile_rail_on_load(c):
    """Restart safety: a round that never deals refunds its rail bets; a
    finished round settles them; a live round keeps them pending."""
    try:
        pending = c.execute(
            "SELECT COUNT(*) FROM rail_bets WHERE status='pending'"
        ).fetchone()[0]
    except Exception:
        return
    if not pending:
        return
    if GAME["phase"] == "betting" and not GAME["seats"]:
        n = _refund_pending_rail(c, "round never dealt (restart)")
        print(f"rail: refunded {n} bet(s), round never dealt", flush=True)
    elif GAME["phase"] == "done":
        if GAME["seats"]:
            _settle_rail_bets(c)
        else:
            _refund_pending_rail(c, "round gone (restart)")
    # betting with seats / insurance / player: round can still finish.

# ---- side bets -----------------------------------------------------------
def perfect_pairs(cards):
    """Return (name, odds) or (None, 0) for a player's first two cards."""
    a, b = cards[0], cards[1]
    if a["rank"] != b["rank"]:
        return None, 0
    if a["suit"] == b["suit"]:
        return "perfect pair", 25
    if a["red"] == b["red"]:
        return "coloured pair", 12
    return "mixed pair", 6


def _rank_num(rank):
    return {"A": 1, "J": 11, "Q": 12, "K": 13}.get(rank) or int(rank)


def twentyone_plus_three(cards):
    """Player two cards + dealer upcard. Return (name, odds) or (None, 0)."""
    ranks = sorted(_rank_num(c["rank"]) for c in cards)
    suits = [c["suit"] for c in cards]
    flush = len(set(suits)) == 1
    trips = len(set(ranks)) == 1
    straight = (ranks[2] - ranks[0] == 2 and len(set(ranks)) == 3) or ranks == [1, 12, 13]
    if trips and flush:
        return "suited trips", 100
    if straight and flush:
        return "straight flush", 40
    if trips:
        return "three of a kind", 30
    if straight:
        return "straight", 10
    if flush:
        return "flush", 5
    return None, 0


def _settle_side_bets(c, seat):
    results = {}
    for key, stake, fn, cards, label in (
        ("pairs", seat["side_pairs"], perfect_pairs,
         seat["hands"][0]["cards"], "perfect pairs"),
        ("twentyone3", seat["side_21_3"], twentyone_plus_three,
         seat["hands"][0]["cards"] + [GAME["dealer"][0]], "21+3"),
    ):
        if not stake:
            continue
        name, odds = fn(cards)
        payout = stake + stake * odds if name else 0
        if payout:
            adjust(c, seat["currency"], payout,
                   f"{label} payout {odds}:1 ({name})", player=seat["player"])
            seat["net"] += payout
        results[key] = {"stake": stake, "result": name or "no win",
                        "odds": odds, "payout": payout}
    seat["side_results"] = results


def deal(c, bet=None, currency="play", player=GUEST, side_pairs=0, side_21_3=0):
    if GAME["phase"] in ("player", "insurance"):
        raise ValueError("a hand is already in play")
    if GAME["phase"] == "betting" and GAME["seats"]:
        if _seat_of(player)[1] is None:
            raise ValueError("only a seated player can deal this round - take a seat first")
        _start_round(c)
        return
    # Legacy solo flow: auto-seat the caller and deal immediately.
    take_seat(c, bet, currency, player, side_pairs, side_21_3)
    _start_round(c)


# ---- solo play: one player vs the dealer (v10 patch) --------------------
# A solo session is a separate per-player game state (kv
# "solo_game:<player>") run through the exact same engine (deal /
# action / settle / side bets / insurance / proof recording) by
# swapping GAME contents under the global request LOCK. The
# multiplayer table - seats, phase, rail bets, waitlist - is never
# touched, so solo works even while a multiplayer round is in play,
# and a multiplayer round never waits on a solo player. Same gates:
# guest + NIP-07 identity, anyone/invite access, play/real currency
# validation (real sats still need the dealer node check).

def _fresh_solo_game(player):
    return {
        "version": VERSION, "mode": "solo", "solo_player": player,
        "round_id": 0, "phase": "betting", "dealer": [], "seats": [],
        "active_seat": 0,
        "message": "Solo vs Dealer: place your bet and deal instantly.",
        "stats": {"hands": 0, "wins": 0, "losses": 0, "pushes": 0,
                  "blackjacks": 0},
        "round_name": None, "round_slug": None, "block_height": None,
        "block_hash": None, "started_ts": None, "pending_round": None,
        "proof_published_round": 0,
    }


def _load_solo_game(c, player):
    raw = kv_get(c, "solo_game:" + str(player))
    if raw:
        try:
            game = json.loads(raw)
            if isinstance(game, dict) and game.get("mode") == "solo":
                game["solo_player"] = player
                return game
        except Exception:
            pass
    return None


@contextmanager
def _solo_context(c, player):
    """Run engine code against the player's solo game, then restore
    the multiplayer GAME exactly as it was."""
    solo = _load_solo_game(c, player) or _fresh_solo_game(player)
    main = copy.deepcopy(GAME)
    GAME.clear()
    GAME.update(solo)
    try:
        yield GAME
    finally:
        solo_now = copy.deepcopy(GAME)
        GAME.clear()
        GAME.update(main)
        kv_set(c, "solo_game:" + str(player), json.dumps(solo_now))


def solo_deal(c, bet=None, currency="play", player=GUEST,
              side_pairs=0, side_21_3=0):
    """Deal a solo hand immediately - no waiting for other seats.
    With bet=None this is an instant rebet of the last solo bet."""
    with _solo_context(c, player):
        if GAME["phase"] in ("player", "insurance"):
            raise ValueError("your solo hand is already in play - "
                             "finish it first")
        if bet is None:
            last = GAME["seats"][0] if GAME["seats"] else None
            if not last:
                raise ValueError("no previous solo bet to rebet - "
                                 "place a bet first")
            bet, currency = last["bet"], last["currency"]
            side_pairs = last.get("side_pairs", 0)
            side_21_3 = last.get("side_21_3", 0)
            # Clear the finished hand so take_seat re-seats cleanly.
            GAME.update(phase="done", dealer=[], seats=[],
                        active_seat=0)
        deal(c, bet, currency, player, side_pairs, side_21_3)
        save_game(c)


def solo_action(c, act, player=GUEST):
    """Hit/stand/double/split/surrender/insurance on the solo hand."""
    if _load_solo_game(c, player) is None:
        raise ValueError("no solo hand in play - deal solo first")
    with _solo_context(c, player):
        action(c, act, player)
        save_game(c)


def _solo_public(c, player):
    """Public view of the caller's solo session (hole card hidden
    mid-hand, exactly like the multiplayer table)."""
    game = _load_solo_game(c, player)
    if not game:
        return None
    hide = game["phase"] in ("player", "insurance")
    dealer = [{"face_down": True} if hide and i == 1 else card
              for i, card in enumerate(game["dealer"])]
    if game["dealer"]:
        score = hand_value([game["dealer"][0]])["total"] if hide \
            else hand_value(game["dealer"])["total"]
    else:
        score = None
    seats = [_public_seat(s, player, c) for s in game["seats"]]
    last = game["seats"][0] if game["seats"] else None
    return {
        "mode": "solo", "phase": game["phase"], "dealer": dealer,
        "dealer_score": score, "seats": seats,
        "active_seat": 0, "message": game["message"],
        "round_name": game.get("round_name"),
        "round_slug": game.get("round_slug"),
        "block_height": game.get("block_height"),
        "stats": game.get("stats"),
        "last_bet": ({"bet": last["bet"], "currency": last["currency"],
                      "side_pairs": last.get("side_pairs", 0),
                      "side_21_3": last.get("side_21_3", 0)}
                     if last else None),
        "note": "One player vs the dealer. Deals instantly, never "
                "waits for other seats, never disturbs the "
                "multiplayer table.",
    }


def _maybe_reshuffle_after_settle(c):
    """Cut card reached: reveal the old shoe and open a fresh one NOW, so
    the betting phase can collect client-seed entropy for it."""
    if SHOE.finalized and len(SHOE.cards) < CUT_CARD:
        SHOE.reshuffle()
        GAME["message"] = (GAME["message"] +
                           " Shoe reshuffled: previous seed and deck "
                           "revealed in the Proof panel.").strip()
        save_game(c)


def _after_settle(c):
    publish_round_proof(c)
    _maybe_reshuffle_after_settle(c)
    _maybe_promote_after_settle(c)


def _start_round(c):
    stamp = current_stamp()  # names the game after the block height
    GAME["round_id"] = stamp["round_id"]
    GAME["round_name"] = stamp["name"]
    GAME["round_slug"] = stamp["slug"]
    GAME["block_height"] = stamp["block_height"]
    GAME["block_hash"] = stamp["block_hash"]
    GAME["started_ts"] = int(time.time())
    GAME["pending_round"] = None
    if GAME.get("mode") == "solo":
        GAME["round_name"] = (GAME["round_name"] or "Solo") + " \u00b7 Solo vs Dealer"
        GAME["round_slug"] = (GAME["round_slug"] or "solo") + "-solo-" + \
            sha256_hex(str(GAME.get("solo_player")))[:6]
    if SHOE.finalized and len(SHOE.cards) < CUT_CARD:
        # Cut reached without a betting window (e.g. restart): reveal and
        # finalize the new shoe with block entropy only.
        SHOE.reshuffle()
    if not SHOE.finalized:
        # Fix entropy + deck commitment BEFORE any card is drawn, and
        # persist it - this record is the pre-deal publication.
        SHOE.finalize(stamp["block_height"], stamp["block_hash"])
        save_game(c)
    SHOE.rounds_played += 1
    GAME["dealer"] = []
    GAME["active_seat"] = 0
    for seat in GAME["seats"]:
        seat["hands"][0]["cards"].append(SHOE.draw())
    GAME["dealer"].append(SHOE.draw())
    for seat in GAME["seats"]:
        seat["hands"][0]["cards"].append(SHOE.draw())
    GAME["dealer"].append(SHOE.draw())
    GAME["stats"]["hands"] += len(GAME["seats"])
    for seat in GAME["seats"]:
        _settle_side_bets(c, seat)
    side_msgs = []
    for seat in GAME["seats"]:
        for r in seat["side_results"].values():
            if r["payout"]:
                side_msgs.append(f"{player_label(seat['player'])[:12]} side bet: "
                                 f"{r['result']} pays {r['payout']}.")
    if GAME["dealer"][0]["rank"] == "A":
        GAME["phase"] = "insurance"
        GAME["message"] = ("Dealer shows an ace. Insurance pays 2:1 - "
                           "each seat decides. " + " ".join(side_msgs)).strip()
        save_game(c)
    else:
        _resolve_blackjacks(c, side_msgs)


def _record_seat(c, seat):
    if seat.get("settled"):
        return
    seat["settled"] = True
    seat["done"] = True
    detail_obj = {
        "dealer": GAME["dealer"], "hands": seat["hands"],
        "side_results": seat["side_results"], "message": GAME["message"],
        "round_name": GAME.get("round_name"),
        "block_height": GAME.get("block_height"),
        "shoe_id": SHOE.shoe_id, "deck_commitment": SHOE.deck_commitment,
    }
    detail = json.dumps(detail_obj)
    prev_row = c.execute(
        "SELECT hand_hash FROM hands ORDER BY id DESC LIMIT 1").fetchone()
    prev = prev_row["hand_hash"] if prev_row and prev_row["hand_hash"] \
        else GENESIS_HASH
    ts = int(time.time())
    label = player_label(seat["player"], c)
    cur = c.execute(
        "INSERT INTO hands (ts, currency, bet, net, detail, player, "
        "player_label, prev_hash, block_height, block_hash, round_name, "
        "round_slug, shoe_id, shoe_commitment, deck_commitment, "
        "backfilled) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,0)",
        (ts, seat["currency"], seat["total_bet"], seat["net"], detail,
         seat["player"], label, prev, GAME.get("block_height"),
         GAME.get("block_hash"), GAME.get("round_name"),
         GAME.get("round_slug"), SHOE.shoe_id, SHOE.commit,
         SHOE.deck_commitment),
    )
    row = {"id": cur.lastrowid, "ts": ts, "player_label": label,
           "currency": seat["currency"], "bet": seat["total_bet"],
           "net": seat["net"], "detail": detail,
           "block_height": GAME.get("block_height"),
           "block_hash": GAME.get("block_hash"),
           "round_name": GAME.get("round_name"),
           "round_slug": GAME.get("round_slug"), "shoe_id": SHOE.shoe_id,
           "shoe_commitment": SHOE.commit,
           "deck_commitment": SHOE.deck_commitment, "backfilled": 0,
           "prev_hash": prev}
    seat["hand_hash"] = canonical_hash(_hand_canonical(row))
    c.execute("UPDATE hands SET hand_hash=? WHERE id=?",
              (seat["hand_hash"], cur.lastrowid))
    seat["hand_id"] = cur.lastrowid
    publish_result(seat["net"], seat["total_bet"], player=seat["player"],
                   currency=seat["currency"], message=GAME["message"])


def _resolve_blackjacks(c, prefix_msgs=None):
    """After insurance decisions (or immediately vs a non-ace upcard):
    settle seats where dealer or player has blackjack; others play."""
    dealer_bj = is_blackjack(GAME["dealer"])
    msgs = list(prefix_msgs or [])
    for seat in GAME["seats"]:
        if seat.get("settled"):
            continue
        hand = seat["hands"][0]
        player_bj = is_blackjack(hand["cards"])
        if seat["insurance_taken"]:
            if dealer_bj:
                payout = seat["insurance_bet"] * 3
                adjust(c, seat["currency"], payout, "insurance payout 2:1",
                       player=seat["player"])
                seat["net"] += payout
                msgs.append(f"{player_label(seat['player'])[:12]} insurance pays "
                            f"{seat['insurance_bet'] * 2}.")
            else:
                msgs.append(f"{player_label(seat['player'])[:12]} insurance lost.")
        if not (dealer_bj or player_bj):
            continue
        hand["done"] = True
        if player_bj and dealer_bj:
            adjust(c, seat["currency"], hand["bet"], "push refund", player=seat["player"])
            seat["net"] += hand["bet"]
            seat["main_net"] = seat.get("main_net", -hand["bet"]) + hand["bet"]
            hand["result"] = "push"
            GAME["stats"]["pushes"] += 1
            msgs.append(f"{player_label(seat['player'])[:12]}: both blackjack, push.")
        elif player_bj:
            profit = hand["bet"] * 3 // 2
            adjust(c, seat["currency"], hand["bet"] + profit,
                   "blackjack payout 3:2", player=seat["player"])
            seat["net"] += hand["bet"] + profit
            seat["main_net"] = (seat.get("main_net", -hand["bet"])
                                + hand["bet"] + profit)
            hand["result"] = "BLACKJACK"
            GAME["stats"]["wins"] += 1
            GAME["stats"]["blackjacks"] += 1
            msgs.append(f"{player_label(seat['player'])[:12]} blackjack! "
                        f"Pays 3:2 - {profit} sats profit.")
        else:
            hand["result"] = "dealer blackjack"
            GAME["stats"]["losses"] += 1
            msgs.append(f"{player_label(seat['player'])[:12]}: dealer blackjack.")
    # Record settled seats now that the message includes their outcome.
    GAME["message"] = " ".join(msgs)
    for seat in GAME["seats"]:
        if not seat.get("settled") and seat["hands"][0].get("done") and \
                seat["hands"][0].get("result"):
            _record_seat(c, seat)
    _advance_to_next_seat(c, msgs)


def _advance_to_next_seat(c, msgs=None):
    for i, seat in enumerate(GAME["seats"]):
        if not seat.get("done"):
            GAME["active_seat"] = i
            GAME["phase"] = "player"
            turn = (f"{player_label(seat['player'])[:12]} to act: "
                    f"{hand_value(seat['hands'][seat['active_hand']]['cards'])['total']}.")
            GAME["message"] = (" ".join(msgs or []) + " " + turn).strip() \
                if msgs else turn
            save_game(c)
            return
    GAME["phase"] = "done"
    rail_msgs = _settle_rail_bets(c)
    all_msgs = list(msgs or []) + rail_msgs
    if all_msgs:
        GAME["message"] = " ".join(all_msgs)
    save_game(c)
    _after_settle(c)


def _next_hand(c, seat):
    seat["hands"][seat["active_hand"]]["done"] = True
    seat["active_hand"] += 1
    while seat["active_hand"] < len(seat["hands"]):
        h = seat["hands"][seat["active_hand"]]
        if h["split_aces"] or hand_value(h["cards"])["total"] >= 21:
            h["done"] = True
            seat["active_hand"] += 1
        else:
            break
    if seat["active_hand"] >= len(seat["hands"]):
        seat["done"] = True
        _advance_or_dealer(c)
    else:
        GAME["message"] = (
            f"{player_label(seat['player'])[:12]} hand {seat['active_hand'] + 1}: "
            f"{hand_value(seat['hands'][seat['active_hand']]['cards'])['total']}. Your move.")
        save_game(c)


def _advance_or_dealer(c):
    for i, seat in enumerate(GAME["seats"]):
        if not seat.get("done"):
            GAME["active_seat"] = i
            GAME["phase"] = "player"
            GAME["message"] = (
                f"{player_label(seat['player'])[:12]} to act: "
                f"{hand_value(seat['hands'][seat['active_hand']]['cards'])['total']}.")
            save_game(c)
            return
    _dealer_play(c)


def _dealer_play(c):
    live = [h for s in GAME["seats"] if not s.get("settled")
            for h in s["hands"] if h.get("result") != "surrender"]
    if any(hand_value(h["cards"])["total"] <= 21 for h in live):
        while hand_value(GAME["dealer"])["total"] < 17:
            GAME["dealer"].append(SHOE.draw())
    _settle(c)


def _settle(c):
    GAME["phase"] = "done"
    dv = hand_value(GAME["dealer"])["total"]
    msgs = []
    for seat in GAME["seats"]:
        if seat.get("settled"):
            continue
        label = player_label(seat["player"])[:12]
        for i, h in enumerate(seat["hands"]):
            if h.get("result") == "surrender":
                msgs.append(f"{label} surrendered, half bet back.")
                continue
            pv = hand_value(h["cards"])["total"]
            tag = f"{label} hand {i + 1}: " if len(seat["hands"]) > 1 else f"{label}: "
            if pv > 21:
                h["result"] = "bust"
                GAME["stats"]["losses"] += 1
                msgs.append(f"{tag}bust, lose {h['bet']}.")
            elif dv > 21 or pv > dv:
                adjust(c, seat["currency"], h["bet"] * 2, "win payout",
                       player=seat["player"])
                seat["net"] += h["bet"] * 2
                seat["main_net"] = seat.get("main_net", 0) + h["bet"] * 2
                h["result"] = "win"
                GAME["stats"]["wins"] += 1
                msgs.append(f"{tag}dealer busts, win {h['bet']} sats." if dv > 21
                            else f"{tag}{pv} beats {dv}, win {h['bet']} sats.")
            elif pv < dv:
                h["result"] = "lose"
                GAME["stats"]["losses"] += 1
                msgs.append(f"{tag}{pv} loses to {dv}.")
            else:
                adjust(c, seat["currency"], h["bet"], "push refund",
                       player=seat["player"])
                seat["net"] += h["bet"]
                seat["main_net"] = seat.get("main_net", 0) + h["bet"]
                h["result"] = "push"
                GAME["stats"]["pushes"] += 1
                msgs.append(f"{tag}push at {pv}, bet returned.")
        msgs.append(f"{label} net {seat['net']:+d}.")
    GAME["message"] = " ".join(msgs)
    for seat in GAME["seats"]:
        _record_seat(c, seat)
    rail_msgs = _settle_rail_bets(c)
    if rail_msgs:
        GAME["message"] = (GAME["message"] + " " + " ".join(rail_msgs)).strip()
    save_game(c)
    _after_settle(c)


def action(c, act, player=GUEST):
    idx, seat = _seat_of(player)
    if GAME["phase"] == "insurance":
        if seat is None:
            raise ValueError("spectators cannot act - take a seat next round")
        if act not in ("insurance", "no_insurance"):
            raise ValueError("insurance decision required")
        if seat["insurance_decided"]:
            raise ValueError("insurance already decided for your seat")
        if act == "insurance":
            if balances(c, player)[seat["currency"]] < seat["insurance_bet"]:
                raise ValueError("insufficient balance for insurance")
            adjust(c, seat["currency"], -seat["insurance_bet"],
                   "insurance escrow", player=player)
            seat["insurance_taken"] = True
            seat["net"] -= seat["insurance_bet"]
            seat["total_bet"] += seat["insurance_bet"]
        seat["insurance_decided"] = True
        if all(s["insurance_decided"] for s in GAME["seats"]):
            _resolve_blackjacks(c)
        else:
            waiting = [player_label(s["player"])[:12] for s in GAME["seats"]
                       if not s["insurance_decided"]]
            GAME["message"] = ("Dealer shows an ace. Waiting on insurance: "
                               + ", ".join(waiting) + ".")
            save_game(c)
        return
    if GAME["phase"] != "player":
        raise ValueError("no hand in play")
    if seat is None:
        raise ValueError("spectators cannot act - take a seat next round")
    if idx != GAME["active_seat"]:
        raise ValueError("not your turn - another seat is playing")
    h = seat["hands"][seat["active_hand"]]
    currency = seat["currency"]
    if act == "hit":
        if h["split_aces"]:
            raise ValueError("split aces take one card only")
        h["cards"].append(SHOE.draw())
        total = hand_value(h["cards"])["total"]
        if total >= 21:
            return _next_hand(c, seat)
        GAME["message"] = f"{player_label(player)[:12]} hit. {total}."
    elif act == "stand":
        return _next_hand(c, seat)
    elif act == "surrender":
        if len(h["cards"]) != 2 or h.get("from_split") or len(seat["hands"]) != 1:
            raise ValueError("surrender is only as your first action on two cards")
        refund = h["bet"] // 2
        adjust(c, currency, refund, "surrender refund (half bet)", player=player)
        seat["net"] += refund
        seat["main_net"] = seat.get("main_net", 0) + refund
        h["result"] = "surrender"
        GAME["stats"]["losses"] += 1
        GAME["message"] = f"{player_label(player)[:12]} surrendered, {refund} sats back."
        return _next_hand(c, seat)
    elif act == "double":
        if len(h["cards"]) != 2 or h["split_aces"]:
            raise ValueError("double is only on the first two cards")
        if balances(c, player)[currency] < h["bet"]:
            raise ValueError("insufficient balance to double")
        adjust(c, currency, -h["bet"], "double escrow", player=player)
        seat["net"] -= h["bet"]
        seat["main_net"] = seat.get("main_net", 0) - h["bet"]
        seat["total_bet"] += h["bet"]
        h["bet"] *= 2
        h["doubled"] = True
        h["cards"].append(SHOE.draw())
        GAME["message"] = (f"{player_label(player)[:12]} doubled. "
                           f"One card only: {hand_value(h['cards'])['total']}.")
        return _next_hand(c, seat)
    elif act == "split":
        if len(h["cards"]) != 2 or h["cards"][0]["rank"] != h["cards"][1]["rank"]:
            raise ValueError("split requires a pair")
        if len(seat["hands"]) >= 4:
            raise ValueError("maximum 4 hands")
        if balances(c, player)[currency] < h["bet"]:
            raise ValueError("insufficient balance to split")
        adjust(c, currency, -h["bet"], "split escrow", player=player)
        seat["net"] -= h["bet"]
        seat["main_net"] = seat.get("main_net", 0) - h["bet"]
        seat["total_bet"] += h["bet"]
        second = h["cards"].pop()
        nh = {"cards": [second], "bet": h["bet"], "done": False,
              "doubled": False, "split_aces": False, "from_split": True, "result": ""}
        h["from_split"] = True
        if second["rank"] == "A":
            h["split_aces"] = True
            nh["split_aces"] = True
        seat["hands"].insert(seat["active_hand"] + 1, nh)
        h["cards"].append(SHOE.draw())
        nh["cards"].append(SHOE.draw())
        GAME["message"] = (f"{player_label(player)[:12]} split. Playing hand "
                           f"{seat['active_hand'] + 1} of {len(seat['hands'])}.")
        if h["split_aces"]:
            return _next_hand(c, seat)
    else:
        raise ValueError(f"unknown action {act}")
    save_game(c)


# ---- table chat + leaderboard --------------------------------------------
def get_chat(c):
    try:
        return json.loads(kv_get(c, "chat", "[]"))
    except Exception:
        return []


def post_chat(c, text, player=GUEST):
    require_table_access(c, player, "chat")
    if not isinstance(text, str):
        raise ValueError("chat text required")
    text = text.strip()
    if not text or len(text) > 280:
        raise ValueError("chat message must be 1 to 280 characters")
    name = _short_label(player, c)
    chat = get_chat(c)
    chat.append({"ts": int(time.time()), "name": name, "text": text})
    chat = chat[-50:]
    kv_set(c, "chat", json.dumps(chat))
    return {"chat": chat}


def leaderboard(c):
    rows = c.execute(
        """
        SELECT player, COUNT(*) AS hands,
               SUM(CASE WHEN currency='play' THEN net ELSE 0 END) AS net_play,
               SUM(CASE WHEN currency='real' THEN net ELSE 0 END) AS net_real,
               SUM(CASE WHEN net > 0 THEN 1 ELSE 0 END) AS wins,
               MAX(net) AS biggest_win
        FROM hands GROUP BY player ORDER BY hands DESC, net_play DESC LIMIT 20
        """
    ).fetchall()
    return {"leaderboard": [{
        "player": _short_label(r["player"], c),
        "hands": r["hands"],
        "net_play": r["net_play"] or 0,
        "net_real": r["net_real"] or 0,
        "wins": r["wins"] or 0,
        "biggest_win": r["biggest_win"] or 0,
    } for r in rows]}


# ---- v4 social: flex posts, comments, likes, standings -------------------
_COMMENT_TIMES = {}  # player -> [timestamps] in-memory rate limit


def _short_label(player, c=None):
    if c is not None:
        label = player_label(player, c)
        # display names and guest labels pass through; npubs get shortened
        if not label.startswith("npub1"):
            return label
        return label[:16] + "..."
    if player == GUEST:
        return "guest"
    if isinstance(player, str) and player.startswith("guest:"):
        return "guest-" + player[6:12]
    try:
        return nostr_lib.npub_encode(player)[:16] + "..."
    except Exception:
        return str(player)[:16]


def _flex_text(hand, extra=""):
    net, bet, currency = hand["net"], hand["bet"], hand["currency"]
    try:
        detail = json.loads(hand["detail"] or "{}")
    except Exception:
        detail = {}
    results = [h.get("result") for h in detail.get("hands", []) if h.get("result")]
    side_hits = []
    for r in (detail.get("side_results") or {}).values():
        if r.get("payout"):
            side_hits.append(f"{r['result']} +{r['payout']}")
    outcome = (f"+{net} sats" if net > 0 else (f"{net} sats" if net < 0 else "push"))
    label = "real sats" if currency == "real" else "play sats"
    parts = [f"{TABLE_NAME} blackjack: {outcome} ({label}) on a {bet}-sat bet."]
    if results:
        parts.append("Result: " + ", ".join(results) + ".")
    if side_hits:
        parts.append("Side bets hit: " + ", ".join(side_hits) + ".")
    if extra:
        parts.append(extra.strip()[:140])
    parts.append("#21sats #blackjack #bitcoin #lightning #nostr")
    return " ".join(parts)


def _post_view(c, row, player=GUEST):
    likes = c.execute("SELECT COUNT(*) FROM likes WHERE post_id=?",
                      (row["id"],)).fetchone()[0]
    comments = c.execute("SELECT COUNT(*) FROM comments WHERE post_id=?",
                         (row["id"],)).fetchone()[0]
    liked = bool(c.execute("SELECT 1 FROM likes WHERE post_id=? AND player=?",
                           (row["id"], player)).fetchone())
    reactions = {}
    try:
        for r in c.execute(
                "SELECT emoji, COUNT(*) n FROM reactions "
                "WHERE post_id=? GROUP BY emoji", (row["id"],)):
            reactions[r["emoji"]] = r["n"]
    except Exception:
        reactions = {}
    return {
        "id": row["id"], "ts": row["ts"], "player": _short_label(row["player"]),
        "you": row["player"] == player, "hand_id": row["hand_id"],
        "text": row["text"], "net": row["net"], "currency": row["currency"],
        "likes": likes, "comments": comments, "liked": liked,
        "reactions": reactions,
        "pinned": bool(row["pinned"]) if "pinned" in row.keys() else False,
        "x_share_url": "https://twitter.com/intent/tweet?text=" + quote(row["text"]),
        "card_url": f"/api/flex/{row['id']}/card.svg",
    }


def create_flex(c, player=GUEST, hand_id=None, text=None):
    if hand_id is not None:
        if not isinstance(hand_id, int) or isinstance(hand_id, bool):
            raise ValueError("hand_id must be an integer")
        hand = c.execute("SELECT * FROM hands WHERE id=?", (hand_id,)).fetchone()
        if not hand:
            raise ValueError("hand not found")
        if hand["player"] != player:
            raise ValueError("you can only flex your own hands")
    else:
        hand = c.execute(
            "SELECT * FROM hands WHERE player=? ORDER BY id DESC LIMIT 1",
            (player,)).fetchone()
        if not hand:
            raise ValueError("no settled hand to flex yet - play a hand first")
    existing = c.execute("SELECT * FROM posts WHERE player=? AND hand_id=?",
                         (player, hand["id"])).fetchone()
    if existing:
        return {"post": _post_view(c, existing, player), "created": False}
    extra = text if isinstance(text, str) else ""
    flex_text = _flex_text(hand, extra)
    cur = c.execute(
        "INSERT INTO posts (ts, player, hand_id, text, net, currency) VALUES (?,?,?,?,?,?)",
        (int(time.time()), player, hand["id"], flex_text, hand["net"], hand["currency"]))
    row = c.execute("SELECT * FROM posts WHERE id=?", (cur.lastrowid,)).fetchone()
    publish_flex(row)
    return {"post": _post_view(c, row, player), "created": True}


def publish_flex(row):
    if not NOSTR_PUBLISH:
        return False
    tags = [["t", "21sats"], ["t", "blackjack"], ["t", "bitcoin"], ["t", "lightning"]]
    if row["player"] != GUEST:
        tags.append(["p", row["player"]])
    event = nostr_lib.sign_event(table_secret(), 1, row["text"], tags)

    def _publish():
        for relay in NOSTR_RELAYS:
            try:
                result = nostr_lib.publish_to_relay(relay, event)
                print(f"nostr flex publish {relay}: {result[:120]}", flush=True)
            except Exception as e:
                print(f"nostr flex publish {relay} failed: {e}", flush=True)

    threading.Thread(target=_publish, daemon=True).start()
    return True


def list_posts(c, player=GUEST, limit=50):
    try:
        limit = max(1, min(100, int(limit)))
    except Exception:
        limit = 50
    rows = c.execute("SELECT * FROM posts ORDER BY pinned DESC, id DESC LIMIT ?", (limit,)).fetchall()
    return {"posts": [_post_view(c, r, player) for r in rows]}


def flex_card_svg(c, post_id, theme="ice"):
    row = c.execute("SELECT * FROM posts WHERE id=?", (post_id,)).fetchone()
    if not row:
        raise ValueError("post not found")
    hand = c.execute("SELECT * FROM hands WHERE id=?", (row["hand_id"],)).fetchone()
    cards_line, result_line = "", ""
    if hand:
        try:
            detail = json.loads(hand["detail"] or "{}")
        except Exception:
            detail = {}
        def fmt(cards):
            return " ".join(f"{cd['rank']}{cd['suit']}" for cd in cards if "rank" in cd)
        mine = " | ".join(fmt(h.get("cards", [])) for h in detail.get("hands", []))
        dealer = fmt(detail.get("dealer", []))
        if mine:
            cards_line = f"You: {mine}   Dealer: {dealer}"
        results = [h.get("result") for h in detail.get("hands", []) if h.get("result")]
        result_line = ", ".join(results)
    net = row["net"]
    net_text = f"+{net:,}" if net > 0 else f"{net:,}"
    color = "#ffc46b" if net > 0 else ("#ff8a8a" if net < 0 else "#bfe3ff")
    themes = {"ice": ("#07111f", "#10263f"), "orange": ("#1a0e02", "#3a1e00"),
              "green": ("#02140a", "#06301a"), "mono": ("#050505", "#1c1c1c")}
    bg0, bg1 = themes.get(theme, themes["ice"])
    label = "real sats" if row["currency"] == "real" else "play sats"
    esc = xml_escape
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">
<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
<stop offset="0" stop-color="{bg0}"/><stop offset="1" stop-color="{bg1}"/>
</linearGradient></defs>
<rect width="1200" height="630" fill="url(#bg)"/>
<rect x="24" y="24" width="1152" height="582" rx="36" fill="none" stroke="#f7931a" stroke-width="3"/>
<text x="70" y="110" font-family="Georgia,serif" font-size="44" fill="#ffc46b">{esc(TABLE_NAME)} Blackjack</text>
<text x="70" y="170" font-family="Arial,sans-serif" font-size="28" fill="#bfe3ff">Frozen Toronto table &#183; dealer stands on all 17s</text>
<text x="70" y="330" font-family="Arial,sans-serif" font-weight="bold" font-size="130" fill="{color}">{esc(net_text)}</text>
<text x="74" y="385" font-family="Arial,sans-serif" font-size="34" fill="#eaf4ff">sats net ({esc(label)})</text>
<text x="70" y="450" font-family="Arial,sans-serif" font-size="30" fill="#eaf4ff">{esc(result_line)}</text>
<text x="70" y="500" font-family="Arial,sans-serif" font-size="28" fill="#bfe3ff">{esc(cards_line)}</text>
<text x="70" y="565" font-family="Arial,sans-serif" font-size="24" fill="#8fb6d9">{esc(X_HANDLE)} &#183; #21sats #blackjack #bitcoin #lightning #nostr</text>
</svg>"""


def _require_post(c, post_id):
    row = c.execute("SELECT * FROM posts WHERE id=?", (post_id,)).fetchone()
    if not row:
        raise ValueError("post not found")
    return row


def list_comments(c, post_id, player=GUEST):
    _require_post(c, post_id)
    rows = c.execute("SELECT * FROM comments WHERE post_id=? ORDER BY id ASC",
                     (post_id,)).fetchall()
    return {"comments": [{
        "id": r["id"], "ts": r["ts"], "player": _short_label(r["player"]),
        "you": r["player"] == player, "text": r["text"],
    } for r in rows]}


def add_comment(c, post_id, text, player=GUEST):
    _require_post(c, post_id)
    if not isinstance(text, str) or not text.strip() or len(text.strip()) > 280:
        raise ValueError("comment must be 1 to 280 characters")
    now = time.time()
    times = [t for t in _COMMENT_TIMES.get(player, []) if now - t < 60]
    if len(times) >= 10:
        raise ValueError("rate limit: max 10 comments per minute")
    times.append(now)
    _COMMENT_TIMES[player] = times
    cur = c.execute(
        "INSERT INTO comments (post_id, ts, player, text) VALUES (?,?,?,?)",
        (post_id, int(now), player, text.strip()))
    row = c.execute("SELECT * FROM comments WHERE id=?", (cur.lastrowid,)).fetchone()
    return {"comment": {"id": row["id"], "ts": row["ts"],
                        "player": _short_label(row["player"]), "you": True,
                        "text": row["text"]}}


def delete_comment(c, comment_id, player=GUEST):
    row = c.execute("SELECT * FROM comments WHERE id=?", (comment_id,)).fetchone()
    if not row:
        raise ValueError("comment not found")
    if row["player"] != player:
        raise ValueError("you can only delete your own comments")
    c.execute("DELETE FROM comments WHERE id=?", (comment_id,))
    return {"ok": True, "deleted": comment_id}


def toggle_like(c, post_id, player=GUEST):
    _require_post(c, post_id)
    existing = c.execute("SELECT 1 FROM likes WHERE post_id=? AND player=?",
                         (post_id, player)).fetchone()
    if existing:
        c.execute("DELETE FROM likes WHERE post_id=? AND player=?", (post_id, player))
        liked = False
    else:
        c.execute("INSERT INTO likes (post_id, player, ts) VALUES (?,?,?)",
                  (post_id, player, int(time.time())))
        liked = True
    count = c.execute("SELECT COUNT(*) FROM likes WHERE post_id=?",
                      (post_id,)).fetchone()[0]
    return {"post_id": post_id, "liked": liked, "likes": count}


def standings(c, window="all", currency="play", player=GUEST):
    """Ranked standings. points = net + wins*21 (documented formula)."""
    if window not in ("all", "week", "day", "season"):
        raise ValueError("window must be all, week, day or season")
    if currency not in ("play", "real"):
        raise ValueError("currency must be play or real")
    since = 0
    if window == "day":
        since = int(time.time()) - 86400
    elif window == "week":
        since = int(time.time()) - 7 * 86400
    elif window == "season":
        since = int(time.time()) - 90 * 86400
    rows = c.execute(
        "SELECT player, ts, net, detail FROM hands "
        "WHERE currency=? AND ts>=? ORDER BY player, id ASC",
        (currency, since)).fetchall()
    by_player = {}
    for r in rows:
        st = by_player.setdefault(r["player"], {
            "player_key": r["player"], "hands": 0, "wins": 0, "net": 0,
            "biggest_win": 0, "blackjacks": 0, "nets": []})
        st["hands"] += 1
        st["net"] += r["net"]
        st["nets"].append(r["net"])
        if r["net"] > 0:
            st["wins"] += 1
        st["biggest_win"] = max(st["biggest_win"], r["net"])
        try:
            detail = json.loads(r["detail"] or "{}")
            st["blackjacks"] += sum(
                1 for h in detail.get("hands", []) if h.get("result") == "BLACKJACK")
        except Exception:
            pass
    rail_rows = c.execute(
        "SELECT bettor, status, amount, payout FROM rail_bets "
        "WHERE currency=? AND ts>=? AND status IN ('won','lost','refunded')",
        (currency, since)).fetchall()
    for r in rail_rows:
        st = by_player.setdefault(r["bettor"], {
            "player_key": r["bettor"], "hands": 0, "wins": 0, "net": 0,
            "biggest_win": 0, "blackjacks": 0, "nets": []})
        st["rail_net"] = st.get("rail_net", 0) + (r["payout"] - r["amount"])
        st["rail_wins"] = st.get("rail_wins", 0) + (1 if r["status"] == "won" else 0)
        st["rail_bets"] = st.get("rail_bets", 0) + 1
    ranked = []
    for st in by_player.values():
        streak = 0
        for net in reversed(st["nets"]):
            if net > 0 and streak >= 0:
                streak += 1
            elif net < 0 and streak <= 0:
                streak -= 1
            else:
                break
        ranked.append({
            "player": _short_label(st["player_key"], c),
            "you": st["player_key"] == player,
            "hands": st["hands"], "wins": st["wins"],
            "win_rate": round(st["wins"] / st["hands"], 4) if st["hands"] else 0,
            "net": st["net"], "biggest_win": st["biggest_win"],
            "current_streak": streak, "blackjacks": st["blackjacks"],
            "rail_net": st.get("rail_net", 0),
            "rail_wins": st.get("rail_wins", 0),
            "rail_bets": st.get("rail_bets", 0),
            "points": st["net"] + st["wins"] * 21,
        })
    ranked.sort(key=lambda x: (-x["points"], -x["net"], -x["hands"]))
    for i, row in enumerate(ranked, 1):
        row["rank"] = i
    return {"window": window, "currency": currency,
            "points_formula": "points = net + wins*21",
            "standings": ranked[:50]}



# ---- v6: tips, Wall of Fame, guest tokens, history waitlist ---------------
_TIP_TIMES = {}


def _is_pubkey(player):
    return isinstance(player, str) and len(player) == 64 and \
        all(ch in "0123456789abcdef" for ch in player)


def _display_name(c, player):
    try:
        row = c.execute("SELECT display_name FROM players WHERE pubkey=?",
                        (player,)).fetchone()
        return row["display_name"] if row else None
    except Exception:
        return None


def _sanitize_text(text, max_len, what):
    if text is None:
        return ""
    if not isinstance(text, str):
        raise ValueError(f"{what} must be text")
    text = " ".join(text.split())
    # strip control / markup-significant characters
    text = "".join(ch for ch in text if ch.isprintable() and ch not in "<>\"`")
    if len(text) > max_len:
        raise ValueError(f"{what} must be at most {max_len} characters")
    return text


def set_display_name(c, name, player=GUEST):
    if not _is_pubkey(player):
        raise ValueError("log in with Nostr (NIP-07) to set a display name")
    name = _sanitize_text(name, 24, "display name")
    if not name:
        raise ValueError("display name must be 1 to 24 characters")
    ensure_player(c, player)
    c.execute("UPDATE players SET display_name=? WHERE pubkey=?", (name, player))
    return {"ok": True, "display_name": name, "label": name}


def _resolve_tip_recipient(c, seat, player_ref):
    if seat is not None:
        if not isinstance(seat, int) or isinstance(seat, bool) or \
                not (0 <= seat < len(GAME["seats"])):
            raise ValueError("seat must be the index of a seated player")
        return GAME["seats"][seat]["player"]
    if not isinstance(player_ref, str) or not player_ref.strip():
        raise ValueError("tip needs a seat index or a player label/pubkey")
    ref = player_ref.strip()
    # seated player by label first
    for s in GAME["seats"]:
        if ref in (s["player"], player_label(s["player"], c),
                   _short_label(s["player"], c)):
            return s["player"]
    if _is_pubkey(ref):
        ensure_player(c, ref)
        return ref
    row = c.execute("SELECT pubkey FROM players WHERE display_name=?",
                    (ref,)).fetchone()
    if row:
        return row["pubkey"]
    for r in c.execute("SELECT pubkey FROM players").fetchall():
        if ref in (player_label(r["pubkey"], c), _short_label(r["pubkey"], c)):
            return r["pubkey"]
    raise ValueError("unknown player - tip a seated player by seat index")


def publish_tip(tip_row):
    if not NOSTR_PUBLISH:
        return False
    content = (f"{TABLE_NAME} tip: {_short_label(tip_row['from_player'])} tipped "
               f"{_short_label(tip_row['to_player'])} {tip_row['amount']} "
               f"{tip_row['currency']} sats. Wall of Fame grows. "
               "#21sats #blackjack #bitcoin #lightning #nostr")
    tags = [["t", "21sats"], ["t", "blackjack"], ["t", "lightning"]]
    if _is_pubkey(tip_row["to_player"]):
        tags.append(["p", tip_row["to_player"]])
    event = nostr_lib.sign_event(table_secret(), 1, content, tags)
    def _publish():
        for relay in NOSTR_RELAYS:
            try:
                result = nostr_lib.publish_to_relay(relay, event)
                print(f"nostr tip publish {relay}: {result[:120]}", flush=True)
            except Exception as e:
                print(f"nostr tip publish {relay} failed: {e}", flush=True)
    threading.Thread(target=_publish, daemon=True).start()
    return True


def send_tip(c, seat=None, player_ref=None, amount=None, currency="play",
             message="", player=GUEST):
    require_table_access(c, player, "tip")
    if currency not in ("play", "real"):
        raise ValueError("currency must be play or real")
    if not isinstance(amount, int) or isinstance(amount, bool) or \
            amount < MIN_TIP or amount > MAX_TIP:
        raise ValueError(f"tip must be {MIN_TIP} to {MAX_TIP} sats")
    if currency == "real":
        require_real_sats()
    message = _sanitize_text(message, 140, "tip message")
    recipient = _resolve_tip_recipient(c, seat, player_ref)
    if recipient == player:
        raise ValueError("you cannot tip yourself")
    now = time.time()
    times = [t for t in _TIP_TIMES.get(player, []) if now - t < 60]
    if len(times) >= TIP_RATE_LIMIT:
        raise ValueError(f"rate limit: max {TIP_RATE_LIMIT} tips per minute")
    if balances(c, player)[currency] < amount:
        raise ValueError("insufficient balance for that tip")
    times.append(now)
    _TIP_TIMES[player] = times
    adjust(c, currency, -amount, "tip sent",
           ref=f"to {_short_label(recipient, c)}", player=player)
    adjust(c, currency, amount, "tip received",
           ref=f"from {_short_label(player, c)}", player=recipient)
    stamp = current_stamp()
    cur = c.execute(
        "INSERT INTO tips (ts, from_player, to_player, amount, currency, "
        "message, block_height, round_name) VALUES (?,?,?,?,?,?,?,?)",
        (int(now), player, recipient, amount, currency, message,
         stamp["block_height"], stamp["name"]))
    row = c.execute("SELECT * FROM tips WHERE id=?", (cur.lastrowid,)).fetchone()
    announce = (f"Tip: {_short_label(player, c)} sent {amount} {currency} sats "
                f"to {_short_label(recipient, c)}." +
                (f" \"{message}\"" if message else ""))
    GAME["message"] = announce
    save_game(c)
    chat = get_chat(c)
    chat.append({"ts": int(now), "name": "table", "text": announce})
    kv_set(c, "chat", json.dumps(chat[-50:]))
    publish_tip(row)
    return {"tip": _tip_view(c, row, player), "balances": balances(c, player),
            "message": announce}


def _tip_view(c, row, player=GUEST):
    return {"id": row["id"], "ts": row["ts"],
            "from": _short_label(row["from_player"], c),
            "to": _short_label(row["to_player"], c),
            "you_sent": row["from_player"] == player,
            "you_received": row["to_player"] == player,
            "amount": row["amount"], "currency": row["currency"],
            "message": row["message"],
            "block_height": row["block_height"] if "block_height" in row.keys() else None,
            "round_name": row["round_name"] if "round_name" in row.keys() else None}


def wall_of_fame(c, player=GUEST, recent_limit=20):
    week_ago = int(time.time()) - 7 * 86400
    def top(since, currency):
        rows = c.execute(
            "SELECT from_player, SUM(amount) AS total, COUNT(*) AS tips "
            "FROM tips WHERE currency=? AND ts>=? GROUP BY from_player "
            "ORDER BY total DESC, tips DESC LIMIT 10",
            (currency, since)).fetchall()
        return [{"rank": i + 1, "player": _short_label(r["from_player"], c),
                 "you": r["from_player"] == player, "total": r["total"],
                 "tips": r["tips"], "currency": currency}
                for i, r in enumerate(rows)]
    biggest = c.execute(
        "SELECT * FROM tips ORDER BY amount DESC, id ASC LIMIT 1").fetchone()
    most_tipped = c.execute(
        "SELECT to_player, SUM(amount) AS total, COUNT(*) AS tips FROM tips "
        "GROUP BY to_player ORDER BY total DESC LIMIT 1").fetchone()
    recent = c.execute("SELECT * FROM tips ORDER BY id DESC LIMIT ?",
                       (max(1, min(50, int(recent_limit))),)).fetchall()
    return {
        "top_tippers_all_time": {"play": top(0, "play"), "real": top(0, "real")},
        "top_tippers_week": {"play": top(week_ago, "play"),
                             "real": top(week_ago, "real")},
        "biggest_tip": _tip_view(c, biggest, player) if biggest else None,
        "most_tipped": ({"player": _short_label(most_tipped["to_player"], c),
                         "you": most_tipped["to_player"] == player,
                         "total": most_tipped["total"],
                         "tips": most_tipped["tips"]} if most_tipped else None),
        "recent_tips": [_tip_view(c, r, player) for r in recent],
    }


# ---- per-browser guest identity + NIP-07 upgrade migration -----------------
def create_guest_token(c):
    token = secrets.token_urlsafe(24)
    player = "guest:" + secrets.token_hex(8)
    ensure_player(c, player)
    c.execute("INSERT INTO guest_tokens (token_hash, player, created) "
              "VALUES (?,?,?)",
              (hashlib.sha256(token.encode()).hexdigest(), player,
               int(time.time())))
    return {"guest_token": token, "player": player,
            "label": _short_label(player, c), "balances": balances(c, player),
            "note": "Keep this token in your browser. Log in with Nostr "
                    "(NIP-07) to migrate this guest balance to your npub."}


def _guest_player_for_token(c, token):
    if not token:
        return None
    row = c.execute(
        "SELECT player, migrated_to FROM guest_tokens WHERE token_hash=?",
        (hashlib.sha256(token.encode()).hexdigest(),)).fetchone()
    if not row or row["migrated_to"]:
        return None  # unknown or dead (already migrated) token
    return row["player"]


def migrate_guest_to_nostr(c, guest_token, pubkey):
    """One-time move of a per-browser guest identity onto an npub."""
    guest_player = _guest_player_for_token(c, guest_token)
    if not guest_player or guest_player == pubkey:
        return None
    ensure_player(c, pubkey)
    bal = balances(c, guest_player)
    moved = {"play": bal["play"], "real": bal["real"],
             "from": _short_label(guest_player, c)}
    for currency in ("play", "real"):
        if bal[currency]:
            adjust(c, currency, -bal[currency],
                   "guest migration to Nostr identity", player=guest_player)
            adjust(c, currency, bal[currency],
                   "guest migration received (NIP-07 upgrade)", player=pubkey)
    # history attribution follows the person
    for table, col in (("hands", "player"), ("posts", "player"),
                       ("comments", "player"), ("likes", "player"),
                       ("deposits", "player"), ("withdrawals", "player"),
                       ("cashu_deposits", "player"),
                       ("cashu_withdrawals", "player"),
                       ("fedimint_deposits", "player"),
                       ("fedimint_withdrawals", "player"),
                       ("invite_redemptions", "player"),
                       ("waitlist", "player")):
        try:
            c.execute(f"UPDATE {table} SET {col}=? WHERE {col}=?",
                      (pubkey, guest_player))
        except Exception:
            pass
    for col in ("bettor", "seat_player"):
        c.execute(f"UPDATE rail_bets SET {col}=? WHERE {col}=?",
                  (pubkey, guest_player))
    for col in ("from_player", "to_player"):
        c.execute(f"UPDATE tips SET {col}=? WHERE {col}=?",
                  (pubkey, guest_player))
    for seat in GAME["seats"]:
        if seat["player"] == guest_player:
            seat["player"] = pubkey
    save_game(c)
    c.execute("UPDATE guest_tokens SET migrated_to=?, migrated_ts=? "
              "WHERE player=?", (pubkey, int(time.time()), guest_player))
    return moved


# ---- waitlist: priority by history, not first-come-first-served ------------
def _priority(c, player):
    hands = c.execute("SELECT COUNT(*) FROM hands WHERE player=?",
                      (player,)).fetchone()[0]
    ensure_player(c, player)
    created = c.execute("SELECT created FROM players WHERE pubkey=?",
                        (player,)).fetchone()["created"]
    return hands, created


def _waitlist_rows(c):
    rows = c.execute("SELECT * FROM waitlist").fetchall()
    scored = []
    for r in rows:
        hands, created = _priority(c, r["player"])
        scored.append((r, hands, created))
    # longest history first: most hands, then oldest account; join time
    # is only the final tiebreak, never the primary key.
    scored.sort(key=lambda x: (-x[1], x[2], x[0]["joined_ts"]))
    return scored


def waitlist_view(c, player=GUEST):
    out = []
    for i, (r, hands, created) in enumerate(_waitlist_rows(c), 1):
        out.append({
            "position": i, "player": _short_label(r["player"], c),
            "you": r["player"] == player, "bet": r["bet"],
            "currency": r["currency"], "side_pairs": r["side_pairs"],
            "side_21_3": r["side_21_3"], "joined_ts": r["joined_ts"],
            "priority": {"hands_played": hands, "account_created": created,
                         "score": hands},
        })
    mine = next((w["position"] for w in out if w["you"]), None)
    return {"queue": out, "your_position": mine,
            "note": "Priority is by history: most hands played first, then "
                    "oldest account. Not first-come-first-served."}


def join_waitlist(c, bet, currency, player=GUEST, side_pairs=0, side_21_3=0):
    require_table_access(c, player, "join the waitlist")
    _validate_bet(bet, currency)
    side_pairs = _validate_side(side_pairs, "perfect pairs")
    side_21_3 = _validate_side(side_21_3, "21+3")
    if _seat_of(player)[1] is not None and GAME["phase"] in ("betting",):
        raise ValueError("you already have a seat this round")
    c.execute(
        "INSERT INTO waitlist (player, bet, currency, side_pairs, side_21_3, "
        "joined_ts) VALUES (?,?,?,?,?,?) ON CONFLICT(player) DO UPDATE SET "
        "bet=excluded.bet, currency=excluded.currency, "
        "side_pairs=excluded.side_pairs, side_21_3=excluded.side_21_3",
        (player, bet, currency, side_pairs, side_21_3, int(time.time())))
    view = waitlist_view(c, player)
    return {"ok": True, "position": view["your_position"], "waitlist": view,
            "note": "No escrow until you are seated. Veterans (most hands "
                    "played) are seated first when seats open."}


def leave_waitlist(c, player=GUEST):
    cur = c.execute("DELETE FROM waitlist WHERE player=?", (player,))
    return {"ok": True, "removed": bool(cur.rowcount),
            "waitlist": waitlist_view(c, player)}


def _promote_waitlist(c):
    """Seat waitlisted players in priority order into open seats.
    Escrow happens now; insufficient balance skips + drops that player."""
    seated, dropped = [], []
    if GAME["phase"] != "betting":
        return seated
    for r, hands, _created in list(_waitlist_rows(c)):
        if len(GAME["seats"]) >= MAX_SEATS:
            break
        if _seat_of(r["player"])[1] is not None:
            c.execute("DELETE FROM waitlist WHERE player=?", (r["player"],))
            continue
        if not has_invite_rights(c, r["player"]):
            c.execute("DELETE FROM waitlist WHERE player=?", (r["player"],))
            dropped.append(_short_label(r["player"], c) +
                           " (invite-only game)")
            continue
        total = r["bet"] + r["side_pairs"] + r["side_21_3"]
        if balances(c, r["player"])[r["currency"]] < total:
            c.execute("DELETE FROM waitlist WHERE player=?", (r["player"],))
            dropped.append(_short_label(r["player"], c))
            continue
        c.execute("DELETE FROM waitlist WHERE player=?", (r["player"],))
        _seat_player(c, r["bet"], r["currency"], r["player"],
                     r["side_pairs"], r["side_21_3"])
        seated.append(_short_label(r["player"], c))
    if seated or dropped:
        parts = []
        if seated:
            parts.append("Waitlist seated by history priority: "
                         + ", ".join(seated) + ".")
        if dropped:
            parts.append("Waitlist dropped (insufficient balance): "
                         + ", ".join(dropped) + ".")
        GAME["message"] = (GAME.get("message", "") + " " +
                           " ".join(parts)).strip()
        save_game(c)
    return seated


def _maybe_promote_after_settle(c):
    """Round settled: if anyone waits, open the next round and seat them
    in history-priority order. Empty waitlist keeps the done display."""
    try:
        waiting = c.execute("SELECT COUNT(*) FROM waitlist").fetchone()[0]
    except Exception:
        return
    if not waiting or GAME["phase"] != "done":
        return
    if GAME.get("mode") == "solo":
        return  # solo settle never seats the multiplayer waitlist
    _settle_rail_bets(c)
    GAME.update(phase="betting", dealer=[], seats=[], active_seat=0)
    _promote_waitlist(c)
    save_game(c)



# --------------------------------------------------------------------------
# v8: per-game access (anyone / invite-only), dealer runs Core + LND
# locally, and founding a Fedimint federation inside the game.
#
# Access: every game has a mode. "anyone" = open table. "invite" = only
# players who redeemed a dealer invite may seat / rail / tip / waitlist /
# chat; everyone else can still VIEW state and proof (transparency is
# never invite-only). The dealer switches mode for the NEXT round - a
# round in play is never disturbed.
#
# Dealer sovereignty: this game is run locally by a dealer who runs
# Bitcoin Core and LND. Best practice for players is the same: run your
# own node + LND and verify the block height against your own node.
# Real sats are gated on the dealer node check passing (own/local tip
# source + LND answering, directly or via the LNbits cashier).
#
# Fedi founding: the game coordinates founding a federation with exactly
# 4 trusted guardians (3-of-4 threshold). The game does NOT run
# consensus or DKG - each guardian runs fedimintd and the DKG ceremony
# happens in the guardian UIs. The founding transcript is SHA-256
# hash-chained into the proof.
# --------------------------------------------------------------------------

def access_mode(c):
    mode = kv_get(c, "access_mode", TABLE_ACCESS_MODE)
    return mode if mode in ("anyone", "invite") else "anyone"


def pending_access_mode(c):
    mode = kv_get(c, "access_mode_pending", "")
    return mode if mode in ("anyone", "invite") else None


def apply_pending_access(c):
    """A pending mode takes effect when the next round's seating opens:
    the done table, or betting with no seats taken yet."""
    pending = pending_access_mode(c)
    if not pending:
        return access_mode(c)
    if GAME["phase"] == "done" or \
            (GAME["phase"] == "betting" and not GAME["seats"]):
        kv_set(c, "access_mode", pending)
        kv_set(c, "access_mode_pending", "")
        return pending
    return access_mode(c)


def set_access_mode(c, mode):
    if mode not in ("anyone", "invite"):
        raise ValueError("access mode must be 'anyone' or 'invite'")
    if GAME["phase"] in ("player", "insurance") or \
            (GAME["phase"] == "betting" and GAME["seats"]):
        kv_set(c, "access_mode_pending", mode)
        return {"ok": True, "mode": access_mode(c), "pending_mode": mode,
                "note": "Mode switches for the next round; the round in "
                        "play is not disturbed."}
    kv_set(c, "access_mode", mode)
    kv_set(c, "access_mode_pending", "")
    return {"ok": True, "mode": mode, "pending_mode": None,
            "note": "Access mode is now " + mode + "."}


def has_invite_rights(c, player):
    if access_mode(c) == "anyone":
        return True
    row = c.execute(
        "SELECT 1 FROM invite_redemptions r JOIN invites i "
        "ON i.id = r.invite_id WHERE r.player=? AND i.revoked=0 LIMIT 1",
        (player,)).fetchone()
    return row is not None


def access_view(c, player=GUEST):
    mode = access_mode(c)
    return {
        "mode": mode,
        "pending_mode": pending_access_mode(c),
        "invite_required": mode == "invite",
        "invited": has_invite_rights(c, player),
        "note": ("Invite-only game: redeem a dealer invite to seat, "
                 "rail-bet, tip, waitlist or chat. State and proof stay "
                 "public to every viewer."
                 if mode == "invite" else
                 "Anyone game: no invite needed to play. The dealer can "
                 "switch the next round to invite-only."),
    }


def require_table_access(c, player, what="play"):
    if not has_invite_rights(c, player):
        raise ValueError(
            f"invite-only game: redeem a dealer invite to {what} "
            "(POST /api/invite/redeem). You can still view the table "
            "and the proof.")


def _invite_view(row):
    return {"id": row["id"], "label": row["label"],
            "max_uses": row["max_uses"], "uses": row["uses"],
            "expires_ts": row["expires_ts"],
            "expires_at": iso_ts(row["expires_ts"]),
            "revoked": bool(row["revoked"]),
            "created_at": iso_ts(row["created_ts"])}


def create_invite(c, label="", max_uses=1, expires_hours=168):
    label = _sanitize_text(label or "", 48, "invite label")
    if not isinstance(max_uses, int) or isinstance(max_uses, bool) or \
            not (1 <= max_uses <= 1000):
        raise ValueError("max_uses must be 1 to 1000")
    if expires_hours is None:
        expires_ts = None
    else:
        if not isinstance(expires_hours, (int, float)) or \
                isinstance(expires_hours, bool) or \
                not (0 < expires_hours <= 24 * 365):
            raise ValueError("expires_hours must be > 0 (or null for no expiry)")
        expires_ts = int(time.time()) + int(expires_hours * 3600)
    code = "21sats-" + secrets.token_urlsafe(18)
    cur = c.execute(
        "INSERT INTO invites (code_hash, label, max_uses, uses, "
        "expires_ts, revoked, created_ts) VALUES (?,?,?,0,?,0,?)",
        (sha256_hex(code), label, max_uses, expires_ts, int(time.time())))
    row = c.execute("SELECT * FROM invites WHERE id=?",
                    (cur.lastrowid,)).fetchone()
    return {"ok": True, "invite": _invite_view(row), "code": code,
            "note": "Shown once - only its SHA-256 hash is stored. "
                    "Send it to your player; they redeem it bound to "
                    "their guest token or npub."}


def list_invites(c):
    rows = c.execute("SELECT * FROM invites ORDER BY id DESC").fetchall()
    return {"invites": [_invite_view(r) for r in rows]}


def revoke_invite(c, invite_id):
    if not isinstance(invite_id, int) or isinstance(invite_id, bool):
        raise ValueError("invite id required")
    row = c.execute("SELECT * FROM invites WHERE id=?",
                    (invite_id,)).fetchone()
    if not row:
        raise ValueError("unknown invite")
    c.execute("UPDATE invites SET revoked=1 WHERE id=?", (invite_id,))
    cur = c.execute("DELETE FROM invite_redemptions WHERE invite_id=?",
                    (invite_id,))
    return {"ok": True, "invite": _invite_view(
        c.execute("SELECT * FROM invites WHERE id=?",
                  (invite_id,)).fetchone()),
        "rights_removed": cur.rowcount,
        "note": "Revoked: the code no longer redeems and rights granted "
                "by it are removed."}


def redeem_invite(c, code, player=GUEST):
    if not isinstance(code, str) or not code.strip():
        raise ValueError("invite code required")
    row = c.execute("SELECT * FROM invites WHERE code_hash=?",
                    (sha256_hex(code.strip()),)).fetchone()
    if not row or row["revoked"]:
        raise ValueError("invite code not recognized (or revoked)")
    if row["expires_ts"] is not None and row["expires_ts"] < int(time.time()):
        raise ValueError("invite code has expired")
    already = c.execute(
        "SELECT 1 FROM invite_redemptions WHERE player=? AND invite_id=?",
        (player, row["id"])).fetchone()
    if already:
        return {"ok": True, "invited": True, "already_redeemed": True,
                "access": access_view(c, player)}
    if row["uses"] >= row["max_uses"]:
        raise ValueError("invite code has no uses left")
    c.execute("UPDATE invites SET uses=uses+1 WHERE id=?", (row["id"],))
    c.execute("INSERT INTO invite_redemptions (player, invite_id, ts) "
              "VALUES (?,?,?)", (player, row["id"], int(time.time())))
    ensure_player(c, player)
    return {"ok": True, "invited": True, "already_redeemed": False,
            "access": access_view(c, player),
            "note": "Invite bound to your identity (guest token or npub) "
                    "for this table."}


# ---- dealer runs Bitcoin Core + LND locally -------------------------------
def _is_local_host(host):
    if not host:
        return False
    host = host.strip().lower().strip("[]")
    if host in ("localhost", "host.docker.internal") or \
            host.endswith(".local") or host.endswith(".internal"):
        return True
    try:
        ip = ipaddress.ip_address(host)
        return ip.is_loopback or ip.is_private or ip.is_link_local
    except ValueError:
        return False


def _is_local_url(url):
    if not url:
        return False
    try:
        return _is_local_host(urlparse(url).hostname or "")
    except Exception:
        return False


_LND_CACHE = {"at": 0.0, "key": None, "value": None}


def _lnd_direct_check():
    """Optional direct LND REST getinfo. Returns None when LND_REST_URL
    is not configured. The macaroon never leaves the server."""
    if not LND_REST_URL:
        return None
    key = (LND_REST_URL, bool(LND_MACAROON_HEX))
    now = time.time()
    if _LND_CACHE["key"] == key and now - _LND_CACHE["at"] < 15:
        return _LND_CACHE["value"]
    result = {"configured": True, "url_local": _is_local_url(LND_REST_URL),
              "reachable": False, "synced_to_chain": False,
              "synced_to_graph": False, "block_height": None,
              "alias": None, "version": None, "error": None}
    try:
        headers = {"Content-Type": "application/json"}
        if LND_MACAROON_HEX:
            headers["Grpc-Metadata-macaroon"] = LND_MACAROON_HEX
        req = urllib.request.Request(LND_REST_URL + "/v1/getinfo",
                                     headers=headers)
        # LND serves a self-signed cert on the dealer's own machine.
        ctx = ssl._create_unverified_context()
        with urllib.request.urlopen(req, timeout=5, context=ctx) as r:
            info = json.loads(r.read().decode() or "{}")
        result.update(reachable=True,
                      synced_to_chain=bool(info.get("synced_to_chain")),
                      synced_to_graph=bool(info.get("synced_to_graph")),
                      block_height=info.get("block_height"),
                      alias=info.get("alias"),
                      version=info.get("version"))
    except Exception as e:
        result["error"] = str(e)[:200]
    _LND_CACHE.update(at=now, key=key, value=result)
    return result


_NODE_CACHE = {"at": 0.0, "key": None, "value": None}


def dealer_node_check(cashier=None, detail=False):
    """Live checklist: dealer runs Bitcoin Core + LND locally.

    Core leg: block tip comes from a local/private source (the dealer's
    own mempool/Core) and a height is present. LND leg: direct LND REST
    getinfo synced when configured, else the LNbits cashier (which sits
    on the dealer's LND) configured and answering. Mock mode passes.
    """
    key = (BLOCK_TIP_URL, LND_REST_URL, MOCK_LNBITS, REQUIRE_DEALER_NODE,
           ALLOW_REAL_SATS,
           None if cashier is None else
           (cashier.get("configured"), cashier.get("real_table_locked")))
    now = time.time()
    if not detail and _NODE_CACHE["key"] == key and \
            now - _NODE_CACHE["at"] < 10:
        return _NODE_CACHE["value"]
    tip = fetch_block_tip()
    tip_local = _is_local_url(BLOCK_TIP_URL)
    core_pass = tip["height"] is not None and tip_local
    cashier = cashier if cashier is not None else cashier_status()
    direct = _lnd_direct_check()
    if MOCK_LNBITS:
        lnd_pass, lnd_via = True, "mock (tests only)"
    elif direct is not None:
        lnd_pass = bool(direct["reachable"] and direct["synced_to_chain"])
        lnd_via = "direct LND REST getinfo"
    else:
        lnd_pass = bool(cashier.get("configured") and
                        not cashier.get("real_table_locked"))
        lnd_via = "LNbits cashier on the dealer's LND"
    node_pass = bool(core_pass and lnd_pass)
    real_allowed = bool(ALLOW_REAL_SATS and
                        (MOCK_LNBITS or not REQUIRE_DEALER_NODE or node_pass))
    checks = [
        {"name": "Bitcoin Core (local tip source)",
         "pass": bool(core_pass),
         "detail": (f"tip height {tip['height']} from "
                    f"{'local/private' if tip_local else 'PUBLIC'} source "
                    f"{BLOCK_TIP_URL or '(disabled)'}"
                    if tip["height"] is not None else
                    "no block height from tip source - never fabricated")},
        {"name": "LND (dealer Lightning node)",
         "pass": bool(lnd_pass),
         "detail": f"via {lnd_via}" + (
             f", synced, height {direct['block_height']}"
             if direct and direct["reachable"] else
             (f", error: {direct['error']}"
              if direct and direct["error"] else ""))},
        {"name": "Real-sats gate",
         "pass": real_allowed,
         "detail": ("real sats enabled" if real_allowed else
                    "real sats locked until the dealer node check passes "
                    "(or REQUIRE_DEALER_NODE=0)")},
    ]
    result = {
        "dealer_runs_core_and_lnd_locally": node_pass,
        "attestation": ("Dealer runs Bitcoin Core + LND locally - "
                        "verified live." if node_pass else
                        "Dealer node check NOT passing - real sats stay "
                        "locked. Run Bitcoin Core + LND locally and point "
                        "BLOCK_TIP_URL at your own mempool/Core."),
        "core": {"pass": bool(core_pass), "tip_height": tip["height"],
                 "tip_hash": tip["hash"], "tip_source": tip["source"],
                 "tip_source_local": tip_local},
        "lnd": {"pass": bool(lnd_pass), "via": lnd_via,
                "direct_configured": direct is not None,
                "cashier_configured": bool(cashier.get("configured")),
                "cashier_answering": bool(
                    cashier.get("configured") and
                    not cashier.get("real_table_locked"))},
        "require_dealer_node": REQUIRE_DEALER_NODE,
        "real_sats_allowed": real_allowed,
        "checks": checks,
        "best_practice": [
            "Dealer: run Bitcoin Core + LND on the same local machine as "
            "this table; point BLOCK_TIP_URL at your own mempool/Core "
            "and set LND_REST_URL + LND_MACAROON_HEX for a direct check.",
            "Players: best practice is to do the same - run your own "
            "Bitcoin node and LND, and verify each game's block height "
            "against your own node before trusting the table.",
            "Nobody's keys ever reach the browser: cashier and macaroon "
            "stay server-side.",
        ],
    }
    if detail and direct is not None:
        result["lnd"]["direct"] = direct
    if not detail:
        _NODE_CACHE.update(at=now, key=key, value=result)
    return result


def require_real_sats():
    """Real-sats gate (bets, tips, deposits in). Withdrawals/exits are
    never gated - leaving with your sats always works."""
    if not ALLOW_REAL_SATS:
        raise ValueError("real-sats table is disabled by the operator "
                         "(ALLOW_REAL_SATS=0)")
    if MOCK_LNBITS:
        return
    check = dealer_node_check()
    if not check["real_sats_allowed"]:
        failing = [ch["name"] for ch in check["checks"] if not ch["pass"]]
        raise ValueError(
            "real-sats table is locked: dealer must run Bitcoin Core + "
            "LND locally (node check failing: " +
            ", ".join(failing or ["unknown"]) +
            "). See GET /api/dealer/node-check.")


# ---- start a fedi inside the game: 4 trusted guardians --------------------
FEDI_GUARDIANS = 4
FEDI_THRESHOLD = 3
FEDI_MODULES = ["lnv2", "mintv2", "walletv2", "meta"]


def npub_decode(npub):
    """NIP-19 npub -> hex pubkey, or None. Verifies the bech32 checksum."""
    if not isinstance(npub, str):
        return None
    s = npub.strip().lower()
    if not s.startswith("npub1") or len(s) < 10:
        return None
    hrp, _, data_part = s.rpartition("1")
    if hrp != "npub":
        return None
    try:
        data = [nostr_lib._BECH32.index(ch) for ch in data_part]
    except ValueError:
        return None
    values = [ord(ch) >> 5 for ch in hrp] + [0] + \
        [ord(ch) & 31 for ch in hrp] + data
    if nostr_lib._bech32_polymod(values) != 1:
        return None
    raw = nostr_lib._convertbits(data[:-6], 5, 8)
    # convertbits pads; a 32-byte pubkey is 52 5-bit groups = 260 bits,
    # so drop the 4 pad bits worth of trailing byte if present.
    raw = bytes(raw)
    if len(raw) == 33 and raw[-1] < 16:
        raw = raw[:32]
    if len(raw) != 32:
        return None
    pubkey = raw.hex()
    return pubkey if nostr_lib.npub_encode(pubkey) == s else None


def parse_pubkey_ref(ref):
    if not isinstance(ref, str):
        return None
    ref = ref.strip()
    if _is_pubkey(ref.lower()):
        return ref.lower()
    return npub_decode(ref)


def _fedi_event(c, session_id, actor, event_type, detail):
    prev_row = c.execute(
        "SELECT event_hash FROM fedi_events WHERE session_id=? "
        "ORDER BY id DESC LIMIT 1", (session_id,)).fetchone()
    prev = prev_row["event_hash"] if prev_row else GENESIS_HASH
    ts = int(time.time())
    body = {"session_id": session_id, "ts": ts, "actor": actor,
            "type": event_type, "detail": detail, "prev_hash": prev}
    digest = canonical_hash(body)
    c.execute("INSERT INTO fedi_events (session_id, ts, actor, type, "
              "detail, prev_hash, event_hash) VALUES (?,?,?,?,?,?,?)",
              (session_id, ts, actor, event_type,
               canonical_json(detail), prev, digest))
    c.execute("UPDATE fedi_sessions SET transcript_head=? WHERE id=?",
              (digest, session_id))
    return digest


def _latest_fedi(c):
    return c.execute("SELECT * FROM fedi_sessions ORDER BY id DESC "
                     "LIMIT 1").fetchone()


def _fedi_guardians(c, session_id):
    return c.execute("SELECT * FROM fedi_guardians WHERE session_id=? "
                     "ORDER BY slot ASC", (session_id,)).fetchall()


def _validate_endpoint(endpoint):
    if endpoint is None or endpoint == "":
        return ""
    if not isinstance(endpoint, str):
        raise ValueError("guardian endpoint must be host:port text")
    endpoint = endpoint.strip()
    m = re.fullmatch(r"([A-Za-z0-9._\-]+|\[[0-9A-Fa-f:]+\]):(\d{1,5})",
                     endpoint)
    if not m or not (1 <= int(m.group(2)) <= 65535):
        raise ValueError("guardian endpoint must be host:port "
                         "(e.g. guardian.example.com:8173)")
    return endpoint


def _fedi_compose_snippet(name, slot):
    gname = re.sub(r"[^a-z0-9\-]", "-", (name or f"guardian-{slot}").lower())
    return (
        "# fedimintd for guardian slot %d (%s) - run on YOUR machine,\n"
        "# next to your Bitcoin Core. Fill the RPC placeholders locally;\n"
        "# never share them. Verify the image tag for your Fedimint version.\n"
        "services:\n"
        "  fedimintd:\n"
        "    image: fedimint/fedimintd:latest\n"
        "    restart: unless-stopped\n"
        "    ports:\n"
        "      - \"8173:8173\"   # guardian p2p - peers connect here\n"
        "      - \"8174:8174\"   # guardian api\n"
        "      - \"8175:8175\"   # guardian UI - DKG ceremony happens here\n"
        "    environment:\n"
        "      FM_BIND_P2P: \"0.0.0.0:8173\"\n"
        "      FM_BIND_API: \"0.0.0.0:8174\"\n"
        "      FM_BIND_UI: \"0.0.0.0:8175\"\n"
        "      FM_BITCOIN_RPC_URL: \"http://host.docker.internal:8332\"\n"
        "      FM_BITCOIN_RPC_USER: \"<your-core-rpc-user>\"\n"
        "      FM_BITCOIN_RPC_PASS: \"<your-core-rpc-password>\"\n"
        "      FM_MODULES: \"lnv2,mintv2,walletv2,meta\"\n"
        "    volumes:\n"
        "      - fedimintd-data:/data\n"
        "volumes:\n"
        "  fedimintd-data:\n" % (slot, gname))


def fedi_view(c, player=GUEST):
    session = _latest_fedi(c)
    guidance = {
        "guardians_required": FEDI_GUARDIANS,
        "threshold": f"{FEDI_THRESHOLD}-of-{FEDI_GUARDIANS}",
        "modules": FEDI_MODULES,
        "honest_scope": ("The game coordinates founding and records a "
                         "hash-chained transcript. It does not run "
                         "consensus or DKG: each guardian runs fedimintd "
                         "next to their own Bitcoin Core, and the DKG "
                         "ceremony happens in the guardian UIs."),
        "checklist": [
            "4 trusted guardians accept their slots here (NIP-07 npub).",
            "Each guardian runs Bitcoin Core (synced) + fedimintd "
            "(compose snippet below) and opens their guardian UI.",
            "Guardians exchange connection codes in the guardian UIs and "
            "run the DKG ceremony (3-of-4) together.",
            "Every guardian backs up their federation config/keys "
            "offline before any real sats enter.",
            "Creator/dealer marks DKG complete here with the federation "
            "id + invite code; the game links the federation.",
            "Run a gatewayd joined to the federation and set "
            "FEDIMINT_GATEWAY_URL to enable the in-game Fedimint rail.",
        ],
    }
    if not session:
        return {"status": "none", "session": None, "guardians": [],
                "guardians_ready": 0, **guidance}
    guardians = []
    for g in _fedi_guardians(c, session["id"]):
        guardians.append({
            "slot": g["slot"],
            "name": g["name"] or g["invited_label"] or
                    (f"Guardian {g['slot']}" if g["slot"] else "Creator"),
            "player": _short_label(g["player"], c) if g["player"] else None,
            "npub": (nostr_lib.npub_encode(g["player"])
                     if g["player"] and _is_pubkey(g["player"]) else None),
            "invited_npub": (nostr_lib.npub_encode(g["invited_pubkey"])
                             if g["invited_pubkey"] else None),
            "invited_label": g["invited_label"],
            "you": g["player"] == player,
            "endpoint": g["endpoint"],
            "runs_core_lnd": bool(g["runs_core_lnd"]),
            "accepted": g["accepted_ts"] is not None,
            "ready": bool(g["ready"]),
            "compose_snippet": _fedi_compose_snippet(
                g["name"] or g["invited_label"], g["slot"]),
        })
    events = c.execute(
        "SELECT * FROM fedi_events WHERE session_id=? ORDER BY id DESC "
        "LIMIT 20", (session["id"],)).fetchall()
    ready = sum(1 for g in guardians if g["ready"])
    view = {
        "status": session["status"],
        "session": {
            "id": session["id"], "name": session["name"],
            "creator": _short_label(session["creator"], c),
            "created_at": iso_ts(session["created_ts"]),
            "completed_at": iso_ts(session["completed_ts"]),
            "federation_id": session["federation_id"],
            "invite_code": session["invite_code"],
            "transcript_head": session["transcript_head"] or GENESIS_HASH,
        },
        "guardians": guardians,
        "guardians_ready": ready,
        "transcript": [{
            "id": e["id"], "ts": e["ts"], "at": iso_ts(e["ts"]),
            "actor": e["actor"], "type": e["type"],
            "detail": json.loads(e["detail"]),
            "prev_hash": e["prev_hash"], "event_hash": e["event_hash"],
        } for e in events],
        **guidance,
    }
    if session["status"] == "complete":
        view["gateway_next_steps"] = [
            "Federation linked in-game: " + str(session["federation_id"]),
            "Run gatewayd joined to this federation (invite code above) "
            "next to LND, then set FEDIMINT_GATEWAY_URL + "
            "FEDIMINT_FEDERATION_ID and restart the table to enable the "
            "Fedimint deposit/withdraw rail.",
            "Test with a tiny amount first; ecash is a claim on the "
            "4 guardians (3-of-4).",
        ]
    return view


def _fedi_require_creator_or_dealer(session, player, dealer):
    if dealer or player == session["creator"]:
        return
    raise PermissionError("only the founding creator or the dealer can do that")


def fedi_start(c, name, player=GUEST, dealer=False, guardian_name="",
               endpoint="", runs_core_lnd=False):
    if not dealer and not _is_pubkey(player):
        raise ValueError("log in with Nostr (NIP-07) to found a federation "
                         "- the creator is guardian 0")
    name = _sanitize_text(name or "", 48, "federation name")
    if not name:
        raise ValueError("federation name required (1 to 48 characters)")
    existing = _latest_fedi(c)
    if existing and existing["status"] in ("founding", "ready"):
        raise ValueError("a federation founding is already in progress: "
                         + existing["name"])
    endpoint = _validate_endpoint(endpoint)
    guardian_name = _sanitize_text(guardian_name or "", 32, "guardian name")
    creator = player if _is_pubkey(player) else "dealer"
    cur = c.execute(
        "INSERT INTO fedi_sessions (name, creator, status, created_ts) "
        "VALUES (?,?, 'founding', ?)", (name, creator, int(time.time())))
    sid = cur.lastrowid
    for slot in range(FEDI_GUARDIANS):
        if slot == 0 and _is_pubkey(player):
            ready = bool(endpoint and runs_core_lnd)
            c.execute(
                "INSERT INTO fedi_guardians (session_id, slot, player, "
                "invited_pubkey, invited_label, name, endpoint, "
                "runs_core_lnd, ready, accepted_ts) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                (sid, slot, player, player, "creator", guardian_name,
                 endpoint, 1 if runs_core_lnd else 0, 1 if ready else 0,
                 int(time.time())))
        else:
            c.execute("INSERT INTO fedi_guardians (session_id, slot) "
                      "VALUES (?,?)", (sid, slot))
    _fedi_event(c, sid, _short_label(creator, c), "founding_started",
                {"name": name, "guardians": FEDI_GUARDIANS,
                 "threshold": f"{FEDI_THRESHOLD}-of-{FEDI_GUARDIANS}",
                 "modules": FEDI_MODULES})
    return {"ok": True, "fedi": fedi_view(c, player)}


def fedi_invite(c, ref="", label="", player=GUEST, dealer=False):
    session = _latest_fedi(c)
    if not session or session["status"] not in ("founding", "ready"):
        raise ValueError("no federation founding in progress - start one first")
    _fedi_require_creator_or_dealer(session, player, dealer)
    label = _sanitize_text(label or "", 32, "guardian label")
    pubkey = parse_pubkey_ref(ref) if ref else None
    if ref and not pubkey and not label:
        label = _sanitize_text(ref, 32, "guardian label")
    if not pubkey and not label:
        raise ValueError("invite a trusted player by npub or label")
    guardians = _fedi_guardians(c, session["id"])
    if pubkey and any(g["invited_pubkey"] == pubkey or g["player"] == pubkey
                      for g in guardians):
        raise ValueError("that player already holds a guardian slot")
    free = [g for g in guardians
            if not g["player"] and not g["invited_pubkey"]
            and not g["invited_label"]]
    if not free:
        raise ValueError(
            f"exactly {FEDI_GUARDIANS} guardians ({FEDI_THRESHOLD}-of-"
            f"{FEDI_GUARDIANS}) - all slots are taken, a 5th guardian "
            "cannot be added")
    slot = free[0]["slot"]
    c.execute("UPDATE fedi_guardians SET invited_pubkey=?, "
              "invited_label=? WHERE session_id=? AND slot=?",
              (pubkey, label, session["id"], slot))
    _fedi_event(c, session["id"], _short_label(player, c),
                "guardian_invited",
                {"slot": slot, "label": label,
                 "npub": nostr_lib.npub_encode(pubkey) if pubkey else None})
    return {"ok": True, "slot": slot, "fedi": fedi_view(c, player)}


def fedi_accept(c, player=GUEST, name="", endpoint="",
                runs_core_lnd=False, slot=None):
    if not _is_pubkey(player):
        raise ValueError("log in with Nostr (NIP-07) to accept a guardian "
                         "slot - your npub is your guardian identity")
    session = _latest_fedi(c)
    if not session or session["status"] not in ("founding", "ready"):
        raise ValueError("no federation founding in progress")
    endpoint = _validate_endpoint(endpoint)
    name = _sanitize_text(name or "", 32, "guardian name")
    guardians = _fedi_guardians(c, session["id"])
    mine = next((g for g in guardians if g["player"] == player), None)
    invited = next((g for g in guardians
                    if g["invited_pubkey"] == player), None)
    target = mine or invited
    if target is None:
        # Label-only slot can be claimed by the trusted player who shows
        # up with their npub; npub-invited slots are bound to that npub.
        claimable = [g for g in guardians
                     if not g["player"] and not g["invited_pubkey"]
                     and g["invited_label"]]
        if slot is not None:
            claimable = [g for g in claimable if g["slot"] == slot]
        if claimable:
            target = claimable[0]
        else:
            raise ValueError(
                "no guardian slot is invited to your npub - ask the "
                "creator to invite your exact npub")
    elif slot is not None and target["slot"] != slot:
        raise ValueError("that slot is not yours")
    ready = bool(endpoint and runs_core_lnd)
    c.execute(
        "UPDATE fedi_guardians SET player=?, name=?, endpoint=?, "
        "runs_core_lnd=?, ready=?, accepted_ts=? "
        "WHERE session_id=? AND slot=?",
        (player, name or target["name"], endpoint,
         1 if runs_core_lnd else 0, 1 if ready else 0, int(time.time()),
         session["id"], target["slot"]))
    _fedi_event(c, session["id"], _short_label(player, c),
                "guardian_ready" if ready else "guardian_accepted",
                {"slot": target["slot"], "name": name,
                 "endpoint": endpoint,
                 "runs_core_lnd": bool(runs_core_lnd), "ready": ready,
                 "npub": nostr_lib.npub_encode(player)})
    ready_count = sum(1 for g in _fedi_guardians(c, session["id"])
                      if g["ready"])
    if ready_count >= FEDI_GUARDIANS:
        c.execute("UPDATE fedi_sessions SET status='ready' WHERE id=?",
                  (session["id"],))
    return {"ok": True, "slot": target["slot"], "ready": ready,
            "guardians_ready": ready_count, "fedi": fedi_view(c, player),
            "note": ("You are ready. Run fedimintd next to your Bitcoin "
                     "Core and join the DKG in the guardian UI."
                     if ready else
                     "Accepted, not ready yet: add your guardian "
                     "endpoint (host:8173) and confirm you run Bitcoin "
                     "Core + LND / fedimintd.")}


def fedi_complete(c, federation_id, invite_code, player=GUEST,
                  dealer=False):
    session = _latest_fedi(c)
    if not session or session["status"] not in ("founding", "ready"):
        raise ValueError("no federation founding in progress")
    _fedi_require_creator_or_dealer(session, player, dealer)
    ready_count = sum(1 for g in _fedi_guardians(c, session["id"])
                      if g["ready"])
    if ready_count < FEDI_GUARDIANS:
        raise ValueError(
            f"DKG cannot complete: {ready_count}/{FEDI_GUARDIANS} "
            "guardians ready - all 4 trusted guardians must accept and "
            "confirm Core + fedimintd first")
    federation_id = _sanitize_text(federation_id or "", 128,
                                   "federation id")
    invite_code = (invite_code or "").strip()
    if len(federation_id) < 8:
        raise ValueError("federation id required (from the guardian UI "
                         "after DKG)")
    if not invite_code.startswith("fed1") or len(invite_code) < 20 or \
            not all(ch.isprintable() and ch not in "<>\"`" for ch in invite_code):
        raise ValueError("invite code must be the fed1... code from the "
                         "guardian UI after DKG")
    c.execute("UPDATE fedi_sessions SET status='complete', "
              "federation_id=?, invite_code=?, completed_ts=? WHERE id=?",
              (federation_id, invite_code, int(time.time()),
               session["id"]))
    _fedi_event(c, session["id"], _short_label(player, c), "dkg_complete",
                {"federation_id": federation_id,
                 "invite_code": invite_code,
                 "guardians_ready": ready_count})
    return {"ok": True, "fedi": fedi_view(c, player),
            "note": "Federation linked in-game. Next: run gatewayd "
                    "joined to it and set FEDIMINT_GATEWAY_URL to enable "
                    "the Fedimint rail."}


# --------------------------------------------------------------------------
# v9 LOBBY: hosted games registry - play via a website.
#
# Every table can run a registry and serve /lobby: all hosted games,
# public (anyone) and private (invite-only). Tables heartbeat-announce
# every 30s; entries expire after REGISTRY_TTL_SECONDS (120s) without a
# heartbeat. Private games are redacted in the lobby (name, locked,
# block, seat count - never player labels or balances). Announces may
# be signed with the table's Nostr key (kind-30078 event whose content
# is the canonical announce payload); a present-but-invalid signature
# is rejected. Decentralized by design: no central registry exists -
# point REGISTRY_URLS at any tables you trust, or run your own.
#
# The Genesis Table is seeded into every lobby by default and pinned
# first: the first table, on its dealer's own Core + LND + laptop,
# worldwide over Tor. Its live signed announce replaces the seed card.
# --------------------------------------------------------------------------
# v10 LOBBY-FIRST: the GUI starts with the list of games inside the
# lobby. Everything starts with NIP + Bitcoin: identity is NIP-07
# (guest fallback), money is sats over Lightning/Cashu/Fedimint, proof
# is SHA-256, and every game runs off the dealer's laptop / local
# setup (own Bitcoin Core + LND). The catalog is extensible: future
# games announce with their own game_id and appear here + in filters.
GAME_CATALOG = (
    {"id": "blackjack", "name": "21 Sats Lightning Blackjack",
     "status": "live", "path": "/blackjack",
     "tagline": "Play Solo vs Dealer instantly, or five seats "
                "multiplayer. Every game named after its block height.",
     "modes": ["solo", "multiplayer"],
     "solo_path": "/blackjack?solo=1",
     "rails": ["Lightning", "Cashu", "Fedimint"],
     "identity": "NIP-07", "proof": "SHA-256",
     "host": "dealer's laptop / local setup (Core + LND)"},
    {"id": "poker", "name": "21 Sats Poker", "status": "coming_soon",
     "path": None, "tagline": "Next game - coming soon.",
     "rails": ["Lightning", "Cashu", "Fedimint"],
     "identity": "NIP-07", "proof": "SHA-256",
     "host": "dealer's laptop / local setup (Core + LND)"},
    {"id": "roulette", "name": "21 Sats Roulette",
     "status": "coming_soon", "path": None,
     "tagline": "Next game - coming soon.",
     "rails": ["Lightning", "Cashu", "Fedimint"],
     "identity": "NIP-07", "proof": "SHA-256",
     "host": "dealer's laptop / local setup (Core + LND)"},
    {"id": "dice", "name": "21 Sats Dice", "status": "coming_soon",
     "path": None, "tagline": "Next game - coming soon.",
     "rails": ["Lightning", "Cashu", "Fedimint"],
     "identity": "NIP-07", "proof": "SHA-256",
     "host": "dealer's laptop / local setup (Core + LND)"},
)
CATALOG_GAME_IDS = tuple(g["id"] for g in GAME_CATALOG)


def games_catalog(c):
    """GET /api/games: extensible catalog with live hosted counts."""
    hosted = registry_games(c)["games"]
    games = []
    for entry in GAME_CATALOG:
        tables = [g for g in hosted
                  if g.get("game_id", "blackjack") == entry["id"]]
        games.append(dict(
            entry,
            playable=entry["status"] == "live",
            hosted_tables=len(tables),
            players_seated=sum(g["seats_taken"] for g in tables),
            seats_taken=sum(g["seats_taken"] for g in tables),
            seats_total=sum(g["seats_total"] for g in tables),
            open_seats=sum(g["seats_open"] for g in tables),
            public_tables=sum(1 for g in tables if not g["private"]),
            private_tables=sum(1 for g in tables if g["private"]),
        ))
    return {
        "version": VERSION,
        "api_version": VERSION,
        "brand": "HGX Arcade",
        "publisher": "HGX Engineering",
        "url_scheme": {"/": "games lobby (home)", "/lobby": "games lobby",
                       "/blackjack": "blackjack table",
                       "/api/games": "games catalog",
                       "/api/features": "feature-parity matrix"},
        "doctrine": ("Everything starts with NIP + Bitcoin: NIP-07 "
                     "identity, sats over Lightning, Bitcoin node + "
                     "Lightning games + Nostr, all games run off the "
                     "dealer's laptop / local setup."),
        "identity": "NIP-07 (guest fallback)",
        "denomination": "sats",
        "lobby_url": "/",
        "games": games,
    }


# v10 FEATURE PARITY: every feature rolled out in ALL settings.
# Settings axes: anyone/invite (invited), guest/NIP-07, play/real,
# local/world (funnel/onion), lobby/table. A feature is "yes" in a
# setting when it works there; honest gates are named, never hidden:
# real sats need the dealer node check + Lightning liquidity, invite
# mode needs a redeemed invite for play actions, fedi guardians and
# display names are NIP-07 by design (trusted npubs).
_FEATURE_ROWS = (
    # id, name, anyone, invite, guest, nip, play, real, surfaces, gate
    ("multiplayer", "Multiplayer 5 seats + Solo vs Dealer", 1, 1, 1, 1, 1, 1,
     "lobby+table", "solo deals instantly, own session; invite mode: "
     "redeemed invite to seat/deal solo"),
    ("side_bets", "Side bets (Perfect Pairs, 21+3)", 1, 1, 1, 1, 1, 1,
     "table", "with seat"),
    ("surrender", "Surrender / double / split", 1, 1, 1, 1, 1, 1,
     "table", "with seat"),
    ("rail", "Rail betting on players", 1, 1, 1, 1, 1, 1,
     "table", "invite mode: redeemed invite"),
    ("tips_wall", "Tips + Wall of Fame", 1, 1, 1, 1, 1, 1,
     "table", "invite mode: redeemed invite; display name NIP-07"),
    ("waitlist", "History-priority waitlist", 1, 1, 1, 1, 1, 1,
     "table", "invite mode: redeemed invite"),
    ("cashier_lightning", "Cashier: Lightning in/out", 1, 1, 1, 1, 1, 1,
     "table", "real: dealer node + channel liquidity; exits never gated"),
    ("cashu", "Cashu ecash in/out", 1, 1, 1, 1, 1, 1,
     "table", "real: mint + Lightning liquidity; exits never gated"),
    ("fedimint", "Fedimint ecash in/out", 1, 1, 1, 1, 1, 1,
     "table", "real: gatewayd joined to federation + liquidity"),
    ("flex_x_nostr", "Flex posts, X share, Nostr share", 1, 1, 1, 1, 1, 1,
     "table", "own settled hand; Nostr publish when relays set"),
    ("comments_standings", "Comments, likes, standings", 1, 1, 1, 1, 1, 1,
     "table", "open to viewers in every setting"),
    ("proof", "Proof chains + entropy + verify", 1, 1, 1, 1, 1, 1,
     "lobby+table", "public always, even private/invite/access-code"),
    ("anyone_invite", "Anyone / invite-only per game", 1, 1, 1, 1, 1, 1,
     "lobby+table", "dealer setting; redeem from lobby or table"),
    ("dealer_node_gate", "Dealer Core+LND node gate", 1, 1, 1, 1, 1, 1,
     "lobby+table", "real sats locked until PASS; play never locked"),
    ("fedi_founding", "Fedi founding (4 guardians)", 1, 1, 0, 1, 1, 1,
     "table", "guardians are trusted NIP-07 npubs by design"),
    ("lobby_registry", "Lobby / registry / catalog", 1, 1, 1, 1, 1, 1,
     "lobby", "private tables redacted, proof still public"),
    ("genesis", "Genesis Table pinned first", 1, 1, 1, 1, 1, 1,
     "lobby+table", "seeded in every lobby; join lands /blackjack"),
    ("identity", "Identity: guest + NIP-07 login", 1, 1, 1, 1, 1, 1,
     "lobby+table", "one session shared lobby<->table; guest migrates"),
)


def features_matrix(c):
    """GET /api/features: parity audit, live setting included."""
    node = dealer_node_check()
    features = []
    for (fid, name, anyone, invite, guest, nip, play, real,
         surfaces, gate) in _FEATURE_ROWS:
        features.append({
            "id": fid, "name": name,
            "settings": {
                "anyone": bool(anyone),
                "invite_invited": bool(invite),
                "guest": bool(guest), "nip07": bool(nip),
                "play_sats": bool(play), "real_sats": bool(real),
                "local": True, "world_funnel_onion": True,
            },
            "surfaces": surfaces, "honest_gate": gate,
        })
    return {
        "version": VERSION,
        "api_version": VERSION,
        "brand": "HGX Arcade",
        "publisher": "HGX Engineering",
        "doctrine": ("Every feature in ALL settings: anyone+invite "
                     "(invited), guest+NIP, play+real, local+world "
                     "(funnel/onion), lobby+table. Everything starts "
                     "with NIP + Bitcoin; all games run off the "
                     "dealer's laptop / local setup."),
        "current_setting": {
            "access_mode": access_mode(c),
            "dealer_node_pass": node["dealer_runs_core_and_lnd_locally"],
            "real_sats_allowed": node["real_sats_allowed"],
            "block_height": node["core"]["tip_height"],
            "nostr_relays": len(NOSTR_RELAYS),
            "genesis": is_genesis_self(),
        },
        "features": features,
        "registry": [{"id": i, "category": cat, "name": n, "where": w,
                      "status": "live"}
                     for i, cat, n, w in FEATURE_REGISTRY],
        "registry_count": len(FEATURE_REGISTRY),
        "honest_gates": [
            "Real sats: dealer Core+LND node check must PASS and "
            "Lightning liquidity must exist; play sats never locked; "
            "withdrawals/exits never gated.",
            "Invite-only: play actions (seat, rail, tip, waitlist, "
            "chat) need a redeemed invite - redeemable from the "
            "lobby or the table; viewing + proof always public.",
            "Fedi guardians + display names: NIP-07 npubs by design "
            "(trusted identities); guests use every other feature.",
            "World access (funnel/onion) serves the same server as "
            "local - identical features, no cloud copy.",
        ],
    }


class RegistryRateLimited(ValueError):
    pass


_REGISTRY_HITS = {}  # ip -> [timestamps]
_REGISTRY_ANNOUNCE_FIELDS = (
    "table_id", "game_id", "name", "url", "access", "game_name",
    "block_height",
    "seats_taken", "seats_total", "phase", "version",
    "dealer_node_pass", "real_sats", "table_npub", "genesis", "ts")


def is_genesis_self():
    return GENESIS_TABLE or TABLE_NAME.strip().lower() == \
        GENESIS_TABLE_NAME.strip().lower()


def table_id(c):
    tid = kv_get(c, "table_id", "")
    if not tid:
        tid = "genesis-table" if is_genesis_self() else \
            "tbl-" + secrets.token_hex(8)
        kv_set(c, "table_id", tid)
    return tid


def registry_listed(c):
    raw = kv_get(c, "registry_listed", "")
    if raw in ("0", "1"):
        return raw == "1"
    return LIST_IN_LOBBY


def registry_public_url(c):
    return (kv_get(c, "registry_public_url", "") or
            PUBLIC_TABLE_URL).rstrip("/")


def registry_view(c):
    return {
        "table_id": table_id(c),
        "listed": registry_listed(c),
        "lobby_url": "/",
        "table_path": "/blackjack",
        "games_url": "/api/games",
        "public_table_url": registry_public_url(c) or None,
        "announce_enabled": ANNOUNCE_TO_REGISTRY,
        "registry_urls": REGISTRY_URLS,
        "hide_private_url": REGISTRY_HIDE_PRIVATE_URL,
        "genesis": is_genesis_self(),
        "genesis_badge": "Genesis Table" if is_genesis_self() else None,
        "genesis_url": GENESIS_TABLE_URL,
        "note": ("Listed in the lobby of hosted games (/). Set a "
                 "public table URL (https or .onion) and "
                 "ANNOUNCE_TO_REGISTRY=1 to heartbeat to other "
                 "registries. The Genesis Table runs on its dealer's "
                 "own Bitcoin Core + LND + laptop, worldwide over Tor."),
    }


def set_registry_settings(c, listed=None, public_url=None):
    if listed is not None:
        if not isinstance(listed, bool):
            raise ValueError("listed must be true or false")
        kv_set(c, "registry_listed", "1" if listed else "0")
    if public_url is not None:
        if not isinstance(public_url, str):
            raise ValueError("public_url must be text")
        public_url = public_url.strip().rstrip("/")
        if public_url:
            public_url = validate_table_url(public_url)
        kv_set(c, "registry_public_url", public_url)
    return {"ok": True, "registry": registry_view(c)}


def validate_table_url(url):
    """http/https/.onion table URLs only. No credentials, no scripts."""
    if not isinstance(url, str) or not url.strip():
        raise ValueError("table url required")
    url = url.strip()
    if len(url) > 300 or any(ch.isspace() or ord(ch) < 32 for ch in url):
        raise ValueError("table url is not valid")
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("table url must be http, https or a .onion address")
    host = (parsed.hostname or "").lower()
    if not host or parsed.username or parsed.password:
        raise ValueError("table url must have a host and no credentials")
    if host.endswith(".onion"):
        label = host[:-6]
        if not re.fullmatch(r"[a-z2-7]{16}|[a-z2-7]{56}", label):
            raise ValueError("onion address is not a valid v2/v3 onion")
    elif not re.fullmatch(r"[a-z0-9.-]+", host) or ".." in host:
        raise ValueError("table url host is not valid")
    if parsed.fragment:
        raise ValueError("table url must not carry a fragment")
    return url.rstrip("/")


def _registry_int(body, field, lo, hi, default=None):
    value = body.get(field, default)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or \
            not (lo <= value <= hi):
        raise ValueError(f"{field} must be an integer {lo} to {hi}")
    return value


def _registry_bool(body, field):
    value = body.get(field, False)
    if isinstance(value, bool):
        return value
    if value in (0, 1):
        return bool(value)
    raise ValueError(f"{field} must be true or false")


def normalize_announce(body):
    if not isinstance(body, dict):
        raise ValueError("announce body must be an object")
    tid = body.get("table_id")
    if not isinstance(tid, str) or \
            not re.fullmatch(r"[A-Za-z0-9._-]{3,80}", tid.strip()):
        raise ValueError("table_id must be 3-80 chars of [A-Za-z0-9._-]")
    game_id = str(body.get("game_id") or "blackjack").strip().lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,31}", game_id):
        raise ValueError("game_id must be a slug like 'blackjack'")
    access = str(body.get("access") or "").strip().lower()
    access = {"public": "anyone", "private": "invite"}.get(access, access)
    if access not in ("anyone", "invite"):
        raise ValueError("access must be 'anyone' or 'invite'")
    phase = str(body.get("phase") or "betting").strip().lower()
    if phase not in ("betting", "insurance", "player", "done"):
        raise ValueError("phase must be betting, insurance, player or done")
    seats_total = _registry_int(body, "seats_total", 1, 20, MAX_SEATS)
    seats_taken = _registry_int(body, "seats_taken", 0, 20, 0)
    if seats_taken > seats_total:
        raise ValueError("seats_taken cannot exceed seats_total")
    npub = body.get("table_npub")
    if npub is not None:
        if not isinstance(npub, str) or npub_decode(npub.strip()) is None:
            raise ValueError("table_npub is not a valid npub")
        npub = npub.strip().lower()
    now = int(time.time())
    ts = _registry_int(body, "ts", 0, 4102444800, now)
    if abs(now - ts) > 900:
        ts = now  # server receive time governs expiry, never client ts
    return {
        "table_id": tid.strip(),
        "game_id": game_id,
        "name": _sanitize_text(body.get("name") or "21 Sats table", 64,
                               "table name") or "21 Sats table",
        "url": validate_table_url(body.get("url")),
        "access": access,
        "game_name": _sanitize_text(body.get("game_name") or "", 96,
                                    "game name"),
        "block_height": _registry_int(body, "block_height", 0, 10000000),
        "seats_taken": seats_taken,
        "seats_total": seats_total,
        "phase": phase,
        "version": _registry_int(body, "version", 1, 999, VERSION),
        "dealer_node_pass": _registry_bool(body, "dealer_node_pass"),
        "real_sats": _registry_bool(body, "real_sats"),
        "table_npub": npub,
        "genesis": _registry_bool(body, "genesis"),
        "ts": ts,
    }


def _verify_announce_signature(payload, signature):
    """Optional signed announce: Nostr kind-30078 event, content is the
    canonical payload. Returns True when verified; raises on forgery."""
    if signature is None:
        return False
    if not isinstance(signature, dict) or \
            signature.get("kind") != 30078 or \
            not nostr_lib.verify_event(signature):
        raise ValueError("announce signature is invalid")
    try:
        signed = json.loads(signature.get("content") or "")
    except Exception:
        raise ValueError("announce signature content is not the payload")
    unsigned = {k: v for k, v in payload.items() if k != "game_id"}
    if canonical_json(signed) not in (canonical_json(payload),
                                      canonical_json(unsigned)):
        raise ValueError("announce signature does not match payload")
    signer_npub = nostr_lib.npub_encode(signature["pubkey"])
    if payload["table_npub"] and payload["table_npub"] != signer_npub:
        raise ValueError("announce signer is not the table npub")
    payload["table_npub"] = signer_npub
    return True


def _registry_rate_check(ip):
    now = time.time()
    hits = [t for t in _REGISTRY_HITS.get(ip, []) if now - t < 60]
    if len(hits) >= REGISTRY_RATE_LIMIT:
        _REGISTRY_HITS[ip] = hits
        raise RegistryRateLimited(
            f"registry announce rate limit ({REGISTRY_RATE_LIMIT}/min) - "
            "heartbeat every 30s is plenty")
    hits.append(now)
    _REGISTRY_HITS[ip] = hits


def registry_announce(c, body, ip="unknown", _self=False):
    if not _self:
        _registry_rate_check(ip)
    payload = normalize_announce(body)
    verified = _verify_announce_signature(
        payload, body.get("signature") if isinstance(body, dict) else None)
    # Genesis is not self-declared by strangers: a remote claim counts
    # only for the canonical genesis URL with a verified table signature
    # (the seed entry covers it before the first announce anyway).
    if payload["genesis"] and not _self and not (
            verified and payload["url"] == GENESIS_TABLE_URL):
        payload["genesis"] = False
    now = int(time.time())
    c.execute(
        "INSERT INTO registry_games (table_id, name, url, access, "
        "game_name, block_height, seats_taken, seats_total, phase, "
        "version, dealer_node_pass, real_sats, table_npub, "
        "announced_ts, last_seen, expires_ts, signature_verified, "
        "genesis, game_id) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
        "ON CONFLICT(table_id) DO UPDATE SET name=excluded.name, "
        "url=excluded.url, access=excluded.access, "
        "game_name=excluded.game_name, "
        "block_height=excluded.block_height, "
        "seats_taken=excluded.seats_taken, "
        "seats_total=excluded.seats_total, phase=excluded.phase, "
        "version=excluded.version, "
        "dealer_node_pass=excluded.dealer_node_pass, "
        "real_sats=excluded.real_sats, "
        "table_npub=excluded.table_npub, "
        "announced_ts=excluded.announced_ts, "
        "last_seen=excluded.last_seen, expires_ts=excluded.expires_ts, "
        "signature_verified=excluded.signature_verified, "
        "genesis=excluded.genesis, game_id=excluded.game_id",
        (payload["table_id"], payload["name"], payload["url"],
         payload["access"], payload["game_name"], payload["block_height"],
         payload["seats_taken"], payload["seats_total"], payload["phase"],
         payload["version"], int(payload["dealer_node_pass"]),
         int(payload["real_sats"]), payload["table_npub"], payload["ts"],
         now, now + REGISTRY_TTL_SECONDS, int(verified),
         int(payload["genesis"]), payload["game_id"]))
    c.execute("DELETE FROM registry_games WHERE expires_ts < ?", (now,))
    return {"ok": True, "table_id": payload["table_id"],
            "game_id": payload["game_id"],
            "signature_verified": verified,
            "genesis": payload["genesis"],
            "expires_in": REGISTRY_TTL_SECONDS,
            "note": "Heartbeat again within "
                    f"{REGISTRY_TTL_SECONDS}s to stay in the lobby."}


def self_announce_payload(c, for_external=False):
    game = game_view()
    node = dealer_node_check()
    url = registry_public_url(c)
    if for_external:
        url = validate_table_url(url)  # raises when unset/invalid
    elif not url:
        url = "/"  # own lobby joins this very table
    genesis = is_genesis_self()
    return normalize_announce({
        "table_id": table_id(c),
        "game_id": "blackjack",
        "name": GENESIS_TABLE_NAME if genesis else TABLE_NAME,
        "url": url if url != "/" else "http://localhost",
        "access": access_mode(c),
        "game_name": game["name"],
        "block_height": game["block_height"],
        "seats_taken": len(GAME["seats"]),
        "seats_total": MAX_SEATS,
        "phase": GAME["phase"],
        "version": VERSION,
        "dealer_node_pass": node["dealer_runs_core_and_lnd_locally"],
        "real_sats": node["real_sats_allowed"],
        "table_npub": table_npub(),
        "genesis": genesis,
        "ts": int(time.time()),
    }) | ({"url": "/"} if url == "/" else {})


def sign_announce(payload):
    return nostr_lib.sign_event(
        table_secret(), 30078, canonical_json(payload),
        [["t", "21sats"], ["t", "registry"], ["d", payload["table_id"]]])


def _registry_card(row, now, is_self=False, seeded=False):
    genesis = bool(row.get("genesis"))
    private = row["access"] == "invite"
    card = {
        "table_id": row["table_id"],
        "game_id": row.get("game_id") or "blackjack",
        "name": row["name"],
        "access": row["access"],
        "private": private,
        "locked": private,
        "join_requires_invite": private,
        "block_height": row["block_height"],
        "seats_taken": row["seats_taken"],
        "seats_total": row["seats_total"],
        "seats_open": max(0, row["seats_total"] - row["seats_taken"]),
        "is_self": is_self,
        "genesis": genesis,
        "pinned": genesis,
        "badge": "Genesis Table" if genesis else None,
        "seeded": seeded,
        "last_seen": row.get("last_seen"),
        "last_seen_at": iso_ts(row.get("last_seen")),
        "expires_ts": row.get("expires_ts"),
    }
    if not (private and REGISTRY_HIDE_PRIVATE_URL):
        card["url"] = row["url"]
        # v10 lobby-first: the table lives at /blackjack (root is the
        # games lobby). Self, Genesis and v10+ tables join there;
        # older tables keep their root join URL.
        join = row["url"]
        if join == "/":
            join = "/blackjack"
        elif (is_self or genesis or (row.get("version") or 0) >= 10) \
                and not join.endswith(("/blackjack", "/table",
                                       "/index.html")):
            join = join.rstrip("/") + "/blackjack"
        card["join_url"] = join
    if not private:
        # Public games: full card. Private games stop here - no game
        # name, phase, version, npub, node or player data of any kind.
        card.update({
            "game_name": row["game_name"],
            "phase": row["phase"],
            "version": row["version"],
            "dealer_node_pass": bool(row["dealer_node_pass"]),
            "real_sats": bool(row["real_sats"]),
            "table_npub": row["table_npub"],
            "signature_verified": bool(row["signature_verified"]),
        })
    return card


def _genesis_seed_card():
    return _registry_card({
        "table_id": "genesis-table", "game_id": "blackjack",
        "name": GENESIS_TABLE_NAME,
        "url": GENESIS_TABLE_URL, "access": "anyone",
        "game_name": "Genesis Table - the first table, on its dealer's "
                     "own Core + LND + laptop",
        "block_height": None, "seats_taken": 0,
        "seats_total": MAX_SEATS, "phase": "betting",
        "version": VERSION, "dealer_node_pass": True,
        "real_sats": True, "table_npub": None,
        "signature_verified": False, "genesis": True,
        "last_seen": None, "expires_ts": None}, int(time.time()),
        seeded=True)


def registry_games(c):
    now = int(time.time())
    c.execute("DELETE FROM registry_games WHERE expires_ts < ?", (now,))
    own_id = table_id(c)
    listed = registry_listed(c)
    cards = []
    seen_genesis = False
    for row in c.execute("SELECT * FROM registry_games").fetchall():
        row = dict(row)
        if row["table_id"] == own_id:
            continue  # live self entry below replaces any stored copy
        if row["genesis"] or row["url"] == GENESIS_TABLE_URL:
            seen_genesis = True
        cards.append(_registry_card(row, now))
    if listed:
        payload = self_announce_payload(c)
        payload["signature_verified"] = True
        payload["last_seen"] = now
        payload["expires_ts"] = now + REGISTRY_TTL_SECONDS
        cards.append(_registry_card(payload, now, is_self=True))
        if payload["genesis"]:
            seen_genesis = True
    if REGISTRY_SEED_GENESIS and not seen_genesis and \
            not (is_genesis_self() and not listed):
        cards.append(_genesis_seed_card())
    cards.sort(key=lambda g: (
        not g["genesis"],          # Genesis Table pinned first
        not g["is_self"],          # then your own table
        g["access"] != "anyone",   # public before private
        g["seats_open"] == 0,      # open seats before full
        -g["seats_open"],
        -(g["last_seen"] or 0)))   # freshest heartbeat
    return {
        "version": VERSION,
        "games": cards,
        "stats": {
            "games_live": len(cards),
            "players_seated": sum(g["seats_taken"] for g in cards),
            "public": sum(1 for g in cards if not g["private"]),
            "private": sum(1 for g in cards if g["private"]),
            "open_seats": sum(g["seats_open"] for g in cards),
            "genesis_seeded": any(g["seeded"] for g in cards),
        },
        "registry": registry_view(c),
        "note": ("All hosted games, public and private. Private games "
                 "show name, lock, block and seat count only. Any table "
                 "can run a registry - this lobby is decentralized. "
                 "The Genesis Table is pinned first and seeded into "
                 "every lobby."),
    }


def _registry_endpoint(base):
    base = base.rstrip("/")
    if base.endswith("/api/registry/announce"):
        return base
    return base + "/api/registry/announce"


def announce_once():
    """One heartbeat: own registry + every REGISTRY_URLS registry.
    Failures are logged, never block the game."""
    with LOCK, db() as c:
        if not registry_listed(c):
            return {"listed": False}
        try:
            payload = self_announce_payload(c, for_external=True)
        except Exception as e:
            print(f"registry announce skipped: {e} (set PUBLIC_TABLE_URL "
                  "to your https/.onion table URL)", flush=True)
            return {"listed": True, "announced": False, "error": str(e)}
        body = dict(payload, signature=sign_announce(payload))
        registry_announce(c, body, ip="self", _self=True)
        c.commit()
    results = {}
    for base in REGISTRY_URLS:
        try:
            req = urllib.request.Request(
                _registry_endpoint(base),
                data=json.dumps(body).encode(), method="POST",
                headers={"Content-Type": "application/json",
                         "User-Agent": "21sats-blackjack/9"})
            with urllib.request.urlopen(req, timeout=10) as r:
                results[base] = r.status
        except Exception as e:
            results[base] = str(e)[:160]
            print(f"registry announce to {base} failed: {e}", flush=True)
    return {"listed": True, "announced": True, "registries": results}


def start_registry_heartbeat():
    if not ANNOUNCE_TO_REGISTRY:
        return None

    def _loop():
        while True:
            try:
                announce_once()
            except Exception as e:
                print(f"registry heartbeat failed: {e}", flush=True)
            time.sleep(30)

    thread = threading.Thread(target=_loop, daemon=True,
                              name="registry-heartbeat")
    thread.start()
    return thread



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
    require_real_sats()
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
    if GAME["phase"] in ("player", "insurance") and any(
            s["currency"] == "real" for s in GAME.get("seats", [])):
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
# Ecash rails: Cashu (bearer tokens) + Fedimint (gateway Lightning leg)
#
# Why: so the table is not centralized on LNbits account custody. Players
# can arrive with bearer Cashu ecash and leave with bearer Cashu ecash;
# the operator's LNbits cashier is only the Lightning bridge between the
# mint and the table ledger, never the player's account.
#
# Cashu honesty: ecash is a bearer claim on the mint that issued it. The
# table verifies proofs only by melting them at that mint (deposit) and
# issues fresh proofs from the configured mint (withdraw). Between deposit
# and withdraw the balance is a table-ledger claim on the operator, same
# as a Lightning deposit - ecash removes account custody at the edges, it
# does not make the game itself trustless.
#
# Fedimint honesty: the table talks to the operator's gatewayd, which must
# be joined to a federation. Ecash stays inside the federation; the table
# only sees the Lightning leg through the gateway. Trust = federation
# guardians + gateway operator, exactly as with any Fedimint gateway.
# --------------------------------------------------------------------------

def cashu_status():
    return {"enabled": bool(CASHU_MINT_URL or CASHU_MOCK),
            "mint_url": CASHU_MINT_URL or ("mock://cashu" if CASHU_MOCK else ""),
            "mock": CASHU_MOCK,
            "accept_mints": CASHU_ACCEPT_MINTS}


def fedimint_status():
    return {"enabled": bool(FEDIMINT_GATEWAY_URL or FEDIMINT_MOCK),
            "gateway_url": FEDIMINT_GATEWAY_URL or ("mock://fedimint" if FEDIMINT_MOCK else ""),
            "federation_id": FEDIMINT_FEDERATION_ID or None,
            "mock": FEDIMINT_MOCK,
            "note": "Fedimint ecash stays in the federation; the table sees only the Lightning leg via the operator gateway."}


# --- secp256k1 point helpers (compressed hex in/out) ------------------------
def _point_hex(point):
    return ("02" if point[1] % 2 == 0 else "03") + point[0].to_bytes(32, "big").hex()


def _point_from_hex(h):
    raw = bytes.fromhex(h)
    if len(raw) != 33 or raw[0] not in (2, 3):
        raise ValueError("invalid compressed point")
    x = int.from_bytes(raw[1:], "big")
    point = nostr_lib._lift_x(x)  # even-y lift
    if point is None:
        raise ValueError("point not on curve")
    if (point[1] % 2 == 0) != (raw[0] == 2):
        point = (point[0], nostr_lib.P - point[1])
    return point


def _neg(point):
    return None if point is None else (point[0], (-point[1]) % nostr_lib.P)


def cashu_hash_to_curve(secret_bytes):
    """Cashu NUT-00 hash_to_curve: domain separator + try-and-increment,
    little-endian counter, even-y lift."""
    counter = 0
    while True:
        digest = hashlib.sha256(
            b"Secp256k1_HashToCurve_Cashu_" + secret_bytes
            + counter.to_bytes(4, "little")).digest()
        point = nostr_lib._lift_x(int.from_bytes(digest, "big"))
        if point is not None:
            return point
        counter += 1


def cashu_blind(secret, blinding_factor=None):
    """Return (B_ hex, r). B_ = hash_to_curve(secret) + r*G."""
    r = blinding_factor or secrets.randbelow(nostr_lib.N - 1) + 1
    y = cashu_hash_to_curve(secret.encode())
    return _point_hex(nostr_lib._add(y, nostr_lib._mul(nostr_lib.G, r))), r


def cashu_unblind(c_blinded_hex, r, mint_pubkey_hex):
    """C = C_ - r*K, where K is the mint pubkey for that amount."""
    c_point = _point_from_hex(c_blinded_hex)
    rk = nostr_lib._mul(_point_from_hex(mint_pubkey_hex), r)
    return _point_hex(nostr_lib._add(c_point, _neg(rk)))


def cashu_split_amount(amount):
    """Split into powers of two, largest first."""
    out, bit = [], 1
    while amount:
        if amount & 1:
            out.append(bit)
        amount >>= 1
        bit <<= 1
    return sorted(out, reverse=True)


def cashu_keyset_id(pubkeys_by_amount):
    """NUT-02 v1 keyset id: 00 || first 8 bytes of sha256 of the sorted
    (by amount) concatenated compressed pubkeys."""
    concat = b"".join(bytes.fromhex(pubkeys_by_amount[a])
                       for a in sorted(pubkeys_by_amount, key=int))
    return "00" + hashlib.sha256(concat).hexdigest()[:16]


# --- token encode/decode (V3 cashuA out; V3 + V4 cashuB in) -----------------
def cashu_encode_token(mint, proofs, unit="sat", memo="21 Sats Blackjack"):
    payload = {"token": [{"mint": mint, "proofs": proofs}],
               "unit": unit, "memo": memo}
    raw = json.dumps(payload, separators=(",", ":")).encode()
    return "cashuA" + base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _cbor_decode(data, pos=0):
    """Minimal CBOR decoder for Cashu V4 tokens (maps, arrays, text,
    bytes, unsigned/negative ints)."""
    first = data[pos]
    major, info = first >> 5, first & 0x1F
    pos += 1
    if info < 24:
        value = info
    elif info == 24:
        value = data[pos]; pos += 1
    elif info == 25:
        value = int.from_bytes(data[pos:pos + 2], "big"); pos += 2
    elif info == 26:
        value = int.from_bytes(data[pos:pos + 4], "big"); pos += 4
    elif info == 27:
        value = int.from_bytes(data[pos:pos + 8], "big"); pos += 8
    else:
        raise ValueError("unsupported CBOR (indefinite length)")
    if major == 0:
        return value, pos
    if major == 1:
        return -1 - value, pos
    if major == 2:
        return data[pos:pos + value], pos + value
    if major == 3:
        return data[pos:pos + value].decode(), pos + value
    if major == 4:
        items = []
        for _ in range(value):
            item, pos = _cbor_decode(data, pos)
            items.append(item)
        return items, pos
    if major == 5:
        mapping = {}
        for _ in range(value):
            key, pos = _cbor_decode(data, pos)
            val, pos = _cbor_decode(data, pos)
            mapping[key] = val
        return mapping, pos
    raise ValueError("unsupported CBOR major type")


def cashu_parse_token(token):
    """Return {mint, unit, proofs:[{amount,id,secret,C}]} or raise."""
    token = (token or "").strip()
    if token.startswith("cashuA"):
        body = token[6:]
        body += "=" * (-len(body) % 4)
        try:
            payload = json.loads(base64.urlsafe_b64decode(body))
        except Exception:
            raise ValueError("cannot decode cashuA token")
        entries = payload.get("token") or []
        if len(entries) != 1:
            raise ValueError("token must contain exactly one mint entry")
        mint = entries[0].get("mint", "")
        proofs = entries[0].get("proofs") or []
        unit = payload.get("unit", "sat")
    elif token.startswith("cashuB"):
        body = token[6:]
        body += "=" * (-len(body) % 4)
        try:
            payload, _ = _cbor_decode(base64.urlsafe_b64decode(body))
            mint = payload["m"]
            unit = payload.get("u", "sat")
            proofs = []
            for group in payload["t"]:
                keyset_id = group["i"].hex() if isinstance(group["i"], bytes) else group["i"]
                for p in group["p"]:
                    c = p["c"].hex() if isinstance(p["c"], bytes) else p["c"]
                    proofs.append({"amount": p["a"], "id": keyset_id,
                                   "secret": p["s"], "C": c})
        except ValueError:
            raise
        except Exception:
            raise ValueError("cannot decode cashuB token")
    else:
        raise ValueError("paste a Cashu token (cashuA... or cashuB...)")
    if unit != "sat":
        raise ValueError(f"only sat-unit ecash is accepted (token unit: {unit})")
    if not mint or not proofs:
        raise ValueError("token has no mint or no proofs")
    clean = []
    for p in proofs:
        amount, pid, secret, c_hex = p.get("amount"), p.get("id"), p.get("secret"), p.get("C")
        if not isinstance(amount, int) or amount <= 0 or amount & (amount - 1):
            raise ValueError("proof amount is not a power of two")
        if not isinstance(secret, str) or not secret or len(secret) > 512:
            raise ValueError("proof secret invalid")
        _point_from_hex(c_hex)  # validates compressed point on curve
        clean.append({"amount": amount, "id": str(pid), "secret": secret, "C": c_hex})
    return {"mint": mint.rstrip("/"), "unit": unit, "proofs": clean}


# --- mint HTTP client --------------------------------------------------------
def _http_json(method, url, body=None, headers=None, timeout=20):
    req = urllib.request.Request(
        url, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")[:300]
        raise ValueError(f"{method} {url} failed ({e.code}): {detail}")
    except ValueError:
        raise
    except Exception as e:
        raise ValueError(f"unreachable: {url} ({e})")


class CashuMint:
    """Thin NUT-00/02/04/05 client for one mint (or the mock)."""

    def __init__(self, url):
        self.url = (url or "").rstrip("/")
        self._keysets = None

    def _call(self, method, path, body=None):
        if CASHU_MOCK and self.url in ("mock://cashu", CASHU_MINT_URL):
            return CASHU_MOCK_MINT.handle(method, path, body or {})
        return _http_json(method, self.url + path, body)

    def keysets(self):
        if self._keysets is None:
            listed = self._call("GET", "/v1/keysets").get("keysets", [])
            keys = {k["id"]: k for k in self._call("GET", "/v1/keys").get("keysets", [])}
            merged = []
            for meta in listed:
                entry = dict(meta)
                entry["keys"] = {int(a): pub for a, pub in
                                 keys.get(meta["id"], {}).get("keys", {}).items()}
                merged.append(entry)
            self._keysets = merged
        return self._keysets

    def active_keyset(self):
        candidates = [k for k in self.keysets()
                      if k.get("active", True) and k.get("unit", "sat") == "sat" and k["keys"]]
        if not candidates:
            raise ValueError("mint has no active sat keyset")
        return min(candidates, key=lambda k: k.get("input_fee_ppk", 0))

    def input_fee(self, proofs):
        fees = {k["id"]: k.get("input_fee_ppk", 0) for k in self.keysets()}
        ppk = sum(fees.get(p["id"], 0) for p in proofs)
        return -(-ppk // 1000)  # ceil to whole sats

    def melt_quote(self, bolt11):
        return self._call("POST", "/v1/melt/quote/bolt11",
                          {"request": bolt11, "unit": "sat"})

    def melt(self, quote, inputs, outputs):
        return self._call("POST", "/v1/melt/bolt11",
                          {"quote": quote, "inputs": inputs, "outputs": outputs})

    def melt_quote_state(self, quote):
        return self._call("GET", f"/v1/melt/quote/bolt11/{quote}")

    def mint_quote(self, amount):
        return self._call("POST", "/v1/mint/quote/bolt11",
                          {"amount": amount, "unit": "sat"})

    def mint_quote_state(self, quote):
        return self._call("GET", f"/v1/mint/quote/bolt11/{quote}")

    def mint(self, quote, outputs):
        return self._call("POST", "/v1/mint/bolt11",
                          {"quote": quote, "outputs": outputs})


class MockCashuMint:
    """In-process fake mint with REAL BDHKE signing, for tests only
    (CASHU_MOCK=1). Verifies proofs, tracks spent secrets, pays mock
    LNbits invoices on melt, issues change for blank outputs."""

    AMOUNTS = [1 << i for i in range(18)]  # 1 .. 131072
    INPUT_FEE_PPK = 100                     # 0.1 sat per proof, ceil'd
    FEE_RESERVE = 3
    ACTUAL_FEE = 1

    def __init__(self):
        self.secret_keys = {a: secrets.randbelow(nostr_lib.N - 1) + 1
                            for a in self.AMOUNTS}
        self.pubkeys = {a: _point_hex(nostr_lib._mul(nostr_lib.G, k))
                        for a, k in self.secret_keys.items()}
        self.keyset_id = cashu_keyset_id(self.pubkeys)
        self.spent = set()
        self.melt_quotes = {}
        self.mint_quotes = {}

    # -- wallet-side helper for tests: issue a fresh token directly
    def issue_token(self, amount, mint_url="mock://cashu"):
        proofs = []
        for denom in cashu_split_amount(amount):
            secret = secrets.token_hex(32)
            y = cashu_hash_to_curve(secret.encode())
            c = _point_hex(nostr_lib._mul(y, self.secret_keys[denom]))
            proofs.append({"amount": denom, "id": self.keyset_id,
                           "secret": secret, "C": c})
        return cashu_encode_token(mint_url, proofs)

    def _sign_blinded(self, outputs):
        signatures = []
        for out in outputs:
            amount = out["amount"]
            if amount == 0:
                continue
            b_point = _point_from_hex(out["B_"])
            signatures.append({
                "amount": amount, "id": self.keyset_id,
                "C_": _point_hex(nostr_lib._mul(b_point, self.secret_keys[amount])),
            })
        return signatures

    def _verify_and_spend(self, inputs):
        for p in inputs:
            if p["secret"] in self.spent:
                raise ValueError("proof already spent")
            y = cashu_hash_to_curve(p["secret"].encode())
            expected = _point_hex(nostr_lib._mul(y, self.secret_keys[p["amount"]]))
            if expected != p["C"]:
                raise ValueError("invalid proof signature")
        for p in inputs:
            self.spent.add(p["secret"])

    def handle(self, method, path, body):
        if path == "/v1/keysets":
            return {"keysets": [{"id": self.keyset_id, "unit": "sat",
                                 "active": True,
                                 "input_fee_ppk": self.INPUT_FEE_PPK}]}
        if path == "/v1/keys":
            return {"keysets": [{"id": self.keyset_id, "unit": "sat",
                                 "keys": {str(a): pub for a, pub in self.pubkeys.items()}}]}
        if path == "/v1/melt/quote/bolt11" and method == "POST":
            amount = _mock_invoice_amount(body["request"])
            quote = secrets.token_hex(16)
            self.melt_quotes[quote] = {"amount": amount, "bolt11": body["request"],
                                       "state": "UNPAID"}
            return {"quote": quote, "amount": amount,
                    "fee_reserve": self.FEE_RESERVE, "state": "UNPAID",
                    "expiry": int(time.time()) + 600}
        if path.startswith("/v1/melt/quote/bolt11/"):
            q = self.melt_quotes[path.rsplit("/", 1)[1]]
            return {"quote": path.rsplit("/", 1)[1], "amount": q["amount"],
                    "fee_reserve": self.FEE_RESERVE, "state": q["state"]}
        if path == "/v1/melt/bolt11" and method == "POST":
            q = self.melt_quotes[body["quote"]]
            inputs = body["inputs"]
            total = sum(p["amount"] for p in inputs)
            fee = -(-self.INPUT_FEE_PPK * len(inputs) // 1000)
            if total < q["amount"] + self.FEE_RESERVE + fee:
                raise ValueError("inputs do not cover amount + fee reserve + input fees")
            self._verify_and_spend(inputs)
            q["state"] = "PAID"
            _mock_mark_invoice_paid(q["bolt11"])
            change_total = total - fee - q["amount"] - self.ACTUAL_FEE
            change = []
            blanks = [o for o in body.get("outputs", []) if o.get("amount") == 0]
            for denom, blank in zip(cashu_split_amount(change_total), blanks):
                change.append({"amount": denom, "id": self.keyset_id,
                               "C_": _point_hex(nostr_lib._mul(
                                   _point_from_hex(blank["B_"]),
                                   self.secret_keys[denom]))})
            return {"state": "PAID", "payment_preimage": secrets.token_hex(32),
                    "change": change}
        if path == "/v1/mint/quote/bolt11" and method == "POST":
            amount = body["amount"]
            quote = secrets.token_hex(16)
            bolt11 = f"lnbc{amount}n1mockmint{quote[:16]}"
            self.mint_quotes[quote] = {"amount": amount, "bolt11": bolt11,
                                       "state": "UNPAID"}
            return {"quote": quote, "request": bolt11, "state": "UNPAID",
                    "expiry": int(time.time()) + 600}
        if path.startswith("/v1/mint/quote/bolt11/"):
            quote = path.rsplit("/", 1)[1]
            q = self.mint_quotes[quote]
            return {"quote": quote, "request": q["bolt11"], "state": q["state"]}
        if path == "/v1/mint/bolt11" and method == "POST":
            q = self.mint_quotes[body["quote"]]
            if q["state"] != "PAID":
                raise ValueError("mint quote not paid")
            if sum(o["amount"] for o in body["outputs"]) != q["amount"]:
                raise ValueError("outputs do not sum to quote amount")
            q["state"] = "ISSUED"
            return {"signatures": self._sign_blinded(body["outputs"])}
        raise ValueError(f"mock mint: unknown {method} {path}")


def _mock_invoice_amount(bolt11):
    try:
        return int(bolt11[4:].split("n1mock")[0])
    except Exception:
        raise ValueError("mock mint cannot decode invoice amount")


def _mock_mark_invoice_paid(bolt11):
    if MOCK is not None:
        for inv in MOCK.invoices.values():
            if inv.get("bolt11") == bolt11:
                inv["paid"] = True


CASHU_MOCK_MINT = MockCashuMint() if CASHU_MOCK else None


# --- cashier bridge helpers --------------------------------------------------
def cashier_create_invoice(amount, memo):
    if MOCK_LNBITS:
        inv = MOCK.create_invoice(amount, memo)
        MOCK.invoices[inv["payment_hash"]]["bolt11"] = inv["payment_request"]
        MOCK.invoices[inv["payment_hash"]]["paid"] = False
        return inv["payment_hash"], inv["payment_request"]
    cfg = cashier_config()
    if not cfg:
        raise ValueError("LNbits cashier is not configured - ecash rails need it as the Lightning bridge")
    inv = lnbits_request("POST", "/api/v1/payments", cfg["inkey"],
                         {"out": False, "amount": amount, "memo": memo, "expiry": 3600})
    return inv["payment_hash"], inv.get("payment_request") or inv["bolt11"]


def cashier_invoice_paid(payment_hash):
    if MOCK_LNBITS:
        return MOCK.check_payment(payment_hash)["paid"]
    cfg = cashier_config()
    result = lnbits_request("GET", f"/api/v1/payments/{payment_hash}", cfg["inkey"])
    return bool(result.get("paid"))


def cashier_pay_invoice(bolt11):
    if MOCK_LNBITS:
        result = MOCK.pay(bolt11)
        if CASHU_MOCK_MINT is not None:
            for q in CASHU_MOCK_MINT.mint_quotes.values():
                if q["bolt11"] == bolt11:
                    q["state"] = "PAID"
        return result
    cfg = cashier_config()
    if not cfg:
        raise ValueError("LNbits cashier is not configured - ecash rails need it as the Lightning bridge")
    return lnbits_request("POST", "/api/v1/payments", cfg["adminkey"],
                          {"out": True, "bolt11": bolt11})


def decode_invoice_amount(bolt11):
    if MOCK_LNBITS:
        return MOCK.decode(bolt11)["amount_msat"] // 1000
    cfg = cashier_config()
    if not cfg:
        raise ValueError("LNbits cashier is not configured - cannot decode invoice amount")
    decoded = lnbits_request("GET", f"/api/v1/payments/decode/{bolt11}", cfg["inkey"])
    return int(decoded.get("amount_msat") or decoded.get("amount") or 0) // 1000


# --- Cashu deposit / withdraw ------------------------------------------------
def _cashu_accepted_mints():
    accepted = {m.rstrip("/") for m in CASHU_ACCEPT_MINTS}
    if CASHU_MINT_URL:
        accepted.add(CASHU_MINT_URL)
    if CASHU_MOCK:
        accepted.add("mock://cashu")
    return accepted


def cashu_deposit(c, token, player=GUEST):
    if not (CASHU_MINT_URL or CASHU_MOCK):
        raise ValueError("Cashu rail is disabled (set CASHU_MINT_URL)")
    require_real_sats()
    parsed = cashu_parse_token(token)
    if parsed["mint"] not in _cashu_accepted_mints():
        raise ValueError(f"mint not accepted at this table: {parsed['mint']}")
    proofs = parsed["proofs"]
    total = sum(p["amount"] for p in proofs)
    if total < MIN_BET or total > MAX_DEPOSIT:
        raise ValueError(f"Cashu deposit must be {MIN_BET} to {MAX_DEPOSIT} sats")
    token_hash = hashlib.sha256(
        "|".join(sorted(p["secret"] for p in proofs)).encode()).hexdigest()
    existing = c.execute("SELECT * FROM cashu_deposits WHERE token_hash=?",
                         (token_hash,)).fetchone()
    if existing:
        raise ValueError("this token was already deposited (replay rejected)")
    if not MOCK_LNBITS and not cashier_config():
        raise ValueError("LNbits cashier is not configured - Cashu deposit melts to a cashier invoice")
    mint = CashuMint(parsed["mint"])
    input_fee = mint.input_fee(proofs)
    # Size the cashier invoice: quote once to learn the fee reserve, then
    # re-quote the exact amount so leftover/change stays minimal.
    _, probe_bolt11 = cashier_create_invoice(max(MIN_BET, total - input_fee),
                                             "21 Sats Blackjack Cashu deposit")
    reserve = int(mint.melt_quote(probe_bolt11).get("fee_reserve", 0))
    amount = total - input_fee - reserve
    if amount < MIN_BET:
        raise ValueError("token value does not cover mint input fees + Lightning fee reserve")
    payment_hash, bolt11 = cashier_create_invoice(
        amount, "21 Sats Blackjack Cashu deposit")
    quote = mint.melt_quote(bolt11)
    reserve = int(quote.get("fee_reserve", reserve))
    if total < amount + reserve + input_fee:
        amount = total - input_fee - reserve
        if amount < MIN_BET:
            raise ValueError("token value does not cover mint fees")
        payment_hash, bolt11 = cashier_create_invoice(
            amount, "21 Sats Blackjack Cashu deposit")
        quote = mint.melt_quote(bolt11)
    c.execute(
        "INSERT INTO cashu_deposits (token_hash, ts, mint, amount, credited_amount,"
        " status, player) VALUES (?,?,?,?,?, 'pending', ?)",
        (token_hash, int(time.time()), parsed["mint"], total, amount, player))
    c.commit()
    # Blank outputs (NUT-08) so unused fee reserve comes back as change.
    keyset = mint.active_keyset()
    blanks, blank_secrets = [], []
    for _ in range(10):
        secret = secrets.token_hex(32)
        b_hex, r = cashu_blind(secret)
        blanks.append({"amount": 0, "id": keyset["id"], "B_": b_hex})
        blank_secrets.append((secret, r))
    try:
        result = mint.melt(quote["quote"], proofs, blanks)
        if result.get("state") != "PAID":
            state = mint.melt_quote_state(quote["quote"])
            if state.get("state") != "PAID":
                raise ValueError(f"melt not paid (state {state.get('state')})")
            result = state
    except Exception as e:
        # Resolve ambiguity: only release the replay lock if the mint says
        # the quote was definitely not paid (proofs still spendable).
        try:
            state = mint.melt_quote_state(quote["quote"]).get("state")
        except Exception:
            state = "UNKNOWN"
        if state != "PAID":
            c.execute("DELETE FROM cashu_deposits WHERE token_hash=?", (token_hash,))
            c.commit()
            raise ValueError(f"Cashu melt failed, token not spent: {e}")
        result = {}
    if not cashier_invoice_paid(payment_hash):
        c.execute("UPDATE cashu_deposits SET status='melted_unsettled' WHERE token_hash=?",
                  (token_hash,))
        c.commit()
        raise ValueError("melt paid but cashier invoice not settled yet - operator to reconcile; token is spent, do not re-deposit")
    change_proofs = []
    for sig, (secret, r) in zip(result.get("change", []), blank_secrets):
        pub = keyset["keys"].get(int(sig["amount"]))
        if pub:
            change_proofs.append({
                "amount": int(sig["amount"]), "id": keyset["id"],
                "secret": secret,
                "C": cashu_unblind(sig["C_"], r, pub)})
    change_total = sum(p["amount"] for p in change_proofs)
    if change_proofs:
        # Server holds the change proofs (operator sweeps later); player is
        # credited their value now so no sats leak to fee reserve.
        c.execute("INSERT INTO cashu_change (ts, mint, amount, proofs_json, token_hash)"
                  " VALUES (?,?,?,?,?)",
                  (int(time.time()), parsed["mint"], change_total,
                   json.dumps(change_proofs), token_hash))
    credited = amount + change_total
    adjust(c, "real", credited, "Cashu deposit (melted)", token_hash[:16], player=player)
    c.execute("UPDATE cashu_deposits SET status='credited', credited_amount=?"
              " WHERE token_hash=?", (credited, token_hash))
    return {"status": "credited", "token_total": total, "input_fee": input_fee,
            "fee_reserve": reserve, "change": change_total, "credited": credited,
            "mint": parsed["mint"], "balances": balances(c, player)}


def cashu_withdraw(c, amount, player=GUEST):
    if not (CASHU_MINT_URL or CASHU_MOCK):
        raise ValueError("Cashu rail is disabled (set CASHU_MINT_URL)")
    if not ALLOW_REAL_SATS:
        raise ValueError("real-sats table is disabled by the operator (ALLOW_REAL_SATS=0)")
    if not isinstance(amount, int) or isinstance(amount, bool) \
            or amount < MIN_BET or amount > MAX_WITHDRAW:
        raise ValueError(f"Cashu withdrawal must be {MIN_BET} to {MAX_WITHDRAW} sats")
    if balances(c, player)["real"] < amount:
        raise ValueError("insufficient real-sats balance")
    if not MOCK_LNBITS and not cashier_config():
        raise ValueError("LNbits cashier is not configured - Cashu withdrawal pays the mint quote from it")
    mint_url = CASHU_MINT_URL or "mock://cashu"
    mint = CashuMint(mint_url)
    adjust(c, "real", -amount, "Cashu withdrawal escrow", player=player)
    c.execute("INSERT INTO cashu_withdrawals (ts, mint, amount, status, player)"
              " VALUES (?,?,?, 'pending', ?)",
              (int(time.time()), mint_url, amount, player))
    wid = c.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
    c.commit()
    try:
        quote = mint.mint_quote(amount)
        cashier_pay_invoice(quote["request"])
        state = quote.get("state")
        for _ in range(30):
            if state == "PAID":
                break
            time.sleep(0.5 if not CASHU_MOCK else 0)
            state = mint.mint_quote_state(quote["quote"]).get("state")
        if state != "PAID":
            raise ValueError(f"mint quote not paid (state {state})")
        keyset = mint.active_keyset()
        outputs, secrets_rs = [], []
        for denom in cashu_split_amount(amount):
            secret = secrets.token_hex(32)
            b_hex, r = cashu_blind(secret)
            outputs.append({"amount": denom, "id": keyset["id"], "B_": b_hex})
            secrets_rs.append((secret, r))
        result = mint.mint(quote["quote"], outputs)
        signatures = result.get("signatures", [])
        if len(signatures) != len(outputs):
            raise ValueError("mint returned wrong number of signatures")
        proofs = []
        for out, sig, (secret, r) in zip(outputs, signatures, secrets_rs):
            proofs.append({
                "amount": out["amount"], "id": keyset["id"], "secret": secret,
                "C": cashu_unblind(sig["C_"], r, keyset["keys"][out["amount"]])})
        token = cashu_encode_token(mint_url, proofs)
    except Exception as e:
        adjust(c, "real", amount, "Cashu withdrawal refund (minting failed)",
               player=player)
        c.execute("UPDATE cashu_withdrawals SET status='failed', detail=? WHERE id=?",
                  (str(e)[:300], wid))
        c.commit()
        raise ValueError(f"Cashu withdrawal failed and was refunded: {e}")
    c.execute("UPDATE cashu_withdrawals SET status='issued', token=? WHERE id=?",
              (token, wid))
    return {"status": "issued", "withdrawal_id": wid, "amount": amount,
            "token": token, "mint": mint_url,
            "note": "Bearer ecash - whoever holds this token holds the sats. Save it now; re-fetch via GET /api/cashu/withdraw/<id>.",
            "balances": balances(c, player)}


def cashu_withdrawal(c, wid, player=GUEST):
    row = c.execute("SELECT * FROM cashu_withdrawals WHERE id=?", (wid,)).fetchone()
    if not row or row["player"] != player:
        raise ValueError("unknown Cashu withdrawal")
    return {"withdrawal_id": row["id"], "status": row["status"],
            "amount": row["amount"], "mint": row["mint"], "token": row["token"]}


# --- Fedimint gateway rail ---------------------------------------------------
class MockFedimintGateway:
    """Test double for gatewayd lnv2 (FEDIMINT_MOCK=1). Invoices auto-pay;
    a bolt11 containing 'fail' makes pay() raise, for refund tests."""

    def __init__(self):
        self.invoices = {}

    def handle(self, method, path, body):
        if method == "POST" and path == FEDIMINT_INVOICE_PATH:
            amount = int(body["amount_msat"]) // 1000
            payment_hash = secrets.token_hex(32)
            bolt11 = f"lnbc{amount}n1mockfed{ payment_hash[:16]}"
            self.invoices[payment_hash] = {"amount": amount, "paid": True,
                                           "bolt11": bolt11}
            return {"invoice": bolt11, "payment_hash": payment_hash}
        if method == "GET" and "/invoice" in path:
            payment_hash = path.rsplit("/", 1)[1]
            inv = self.invoices.get(payment_hash)
            if not inv:
                raise ValueError("unknown gateway invoice")
            return {"paid": inv["paid"], "amount_msat": inv["amount"] * 1000,
                    "payment_hash": payment_hash}
        if method == "POST" and path == FEDIMINT_PAY_PATH:
            bolt11 = body.get("bolt11") or body.get("invoice") or ""
            if "fail" in bolt11:
                raise ValueError("gateway payment failed (mock)")
            return {"payment_hash": secrets.token_hex(32), "status": "success"}
        raise ValueError(f"mock gateway: unknown {method} {path}")


FEDIMINT_MOCK_GATEWAY = MockFedimintGateway() if FEDIMINT_MOCK else None


def fedimint_call(method, path, body=None):
    if FEDIMINT_MOCK:
        return FEDIMINT_MOCK_GATEWAY.handle(method, path, body or {})
    headers = {}
    if FEDIMINT_GATEWAY_TOKEN:
        headers["Authorization"] = f"Bearer {FEDIMINT_GATEWAY_TOKEN}"
    return _http_json(method, FEDIMINT_GATEWAY_URL + path, body, headers)


def fedimint_deposit_create(c, amount, player=GUEST):
    if not (FEDIMINT_GATEWAY_URL or FEDIMINT_MOCK):
        raise ValueError("Fedimint rail is disabled (set FEDIMINT_GATEWAY_URL)")
    require_real_sats()
    if not isinstance(amount, int) or isinstance(amount, bool) \
            or amount < MIN_BET or amount > MAX_DEPOSIT:
        raise ValueError(f"Fedimint deposit must be {MIN_BET} to {MAX_DEPOSIT} sats")
    result = fedimint_call("POST", FEDIMINT_INVOICE_PATH, {
        "amount_msat": amount * 1000,
        "description": "21 Sats Blackjack Fedimint deposit",
    })
    bolt11 = result.get("invoice") or result.get("bolt11") or result.get("request")
    payment_hash = result.get("payment_hash") or result.get("hash") or ""
    if not bolt11:
        raise ValueError("gateway did not return an invoice")
    c.execute("INSERT INTO fedimint_deposits (ts, amount, bolt11, payment_hash,"
              " status, player) VALUES (?,?,?,?, 'pending', ?)",
              (int(time.time()), amount, bolt11, payment_hash, player))
    dep_id = c.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
    return {"deposit_id": dep_id, "bolt11": bolt11, "amount": amount,
            "federation_id": FEDIMINT_FEDERATION_ID or None,
            "note": "Pay this invoice from your Fedimint wallet (gateway Lightning leg). Credits when the gateway reports paid."}


def fedimint_deposit_check(c, dep_id, player=GUEST):
    row = c.execute("SELECT * FROM fedimint_deposits WHERE id=?", (dep_id,)).fetchone()
    if not row or row["player"] != player:
        raise ValueError("unknown Fedimint deposit")
    if row["status"] == "credited":
        return {"status": "paid", "credited": True, "amount": row["amount"],
                "balances": balances(c, player)}
    status_path = FEDIMINT_INVOICE_STATUS_PATH.format(
        id=row["payment_hash"] or row["id"], payment_hash=row["payment_hash"])
    result = fedimint_call("GET", status_path)
    paid = bool(result.get("paid")) or result.get("state") in ("PAID", "paid", "settled")
    if paid:
        adjust(c, "real", row["amount"], "Fedimint deposit (gateway)",
               row["payment_hash"][:16], player=row["player"])
        c.execute("UPDATE fedimint_deposits SET status='credited' WHERE id=?",
                  (dep_id,))
        return {"status": "paid", "credited": True, "amount": row["amount"],
                "balances": balances(c, player)}
    return {"status": "pending", "credited": False, "amount": row["amount"],
            "balances": balances(c, player)}


def fedimint_withdraw(c, bolt11, player=GUEST):
    if not (FEDIMINT_GATEWAY_URL or FEDIMINT_MOCK):
        raise ValueError("Fedimint rail is disabled (set FEDIMINT_GATEWAY_URL)")
    bolt11 = (bolt11 or "").strip().lower()
    if not bolt11.startswith("lnbc"):
        raise ValueError("paste a mainnet Lightning invoice (lnbc...) - generate it in your Fedimint wallet")
    amount = decode_invoice_amount(bolt11)
    if amount < MIN_BET or amount > MAX_WITHDRAW:
        raise ValueError(f"withdrawal invoice must be {MIN_BET} to {MAX_WITHDRAW} sats")
    if balances(c, player)["real"] < amount:
        raise ValueError("insufficient real-sats balance")
    adjust(c, "real", -amount, "Fedimint withdrawal escrow", player=player)
    c.execute("INSERT INTO fedimint_withdrawals (ts, amount, bolt11, status, player)"
              " VALUES (?,?,?, 'pending', ?)",
              (int(time.time()), amount, bolt11, player))
    wid = c.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
    c.commit()
    try:
        result = fedimint_call("POST", FEDIMINT_PAY_PATH,
                               {"bolt11": bolt11, "invoice": bolt11})
    except Exception as e:
        adjust(c, "real", amount, "Fedimint withdrawal refund (gateway failed)",
               player=player)
        c.execute("UPDATE fedimint_withdrawals SET status='failed', detail=? WHERE id=?",
                  (str(e)[:300], wid))
        c.commit()
        raise ValueError(f"Fedimint withdrawal failed and was refunded: {e}")
    c.execute("UPDATE fedimint_withdrawals SET status='paid', detail=? WHERE id=?",
              (str(result.get("payment_hash", ""))[:120], wid))
    return {"status": "paid", "withdrawal_id": wid, "amount": amount,
            "balances": balances(c, player)}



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


def publish_result(net, total_bet, player=GUEST, currency="play", message=""):
    if not NOSTR_PUBLISH:
        return
    who = "a guest" if not _is_pubkey(player) else nostr_lib.npub_encode(player)[:20] + "..."
    outcome = f"won {net} sats" if net > 0 else (f"lost {-net} sats" if net < 0 else "pushed")
    content = (
        f"21 Sats Blackjack {GAME.get('round_name') or ''}: {who} "
        f"{outcome} on a {total_bet}-sat {currency}-sats hand. {message}\n"
        f"Shoe commitment: {SHOE.commit}\n"
        f"Deck commitment: {SHOE.deck_commitment}\n"
        "#21sats #blackjack #lightning #nostr #proof"
    )
    tags = [["t", "21sats"], ["t", "blackjack"], ["t", "lightning"]]
    if _is_pubkey(player):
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


def publish_round_proof(c):
    """Anchor the round's proof on Nostr: game name (block height),
    commitments and both chain heads, once per settled round."""
    if not NOSTR_PUBLISH:
        return False
    if GAME.get("proof_published_round") == GAME.get("round_id"):
        return False
    GAME["proof_published_round"] = GAME.get("round_id", 0)
    hands = _chain_head(c, "hands", "hand_hash")
    payments = _chain_head(c, "ledger", "entry_hash")
    content = (
        f"21 Sats Blackjack proof - {GAME.get('round_name')} "
        f"({GAME.get('round_slug')})\n"
        f"Started {iso_ts(GAME.get('started_ts'))} at block "
        f"{GAME.get('block_height')} {GAME.get('block_hash') or ''}\n"
        f"Shoe {SHOE.shoe_id} commitment {SHOE.commit}\n"
        f"Deck commitment {SHOE.deck_commitment}\n"
        f"Entropy: {len(SHOE.client_seeds)} client seed(s) + block\n"
        f"Hand chain head {hands['head']} ({hands['count']} hands)\n"
        f"Payment chain head {payments['head']} "
        f"({payments['count']} entries)\n"
        "Verify: /api/proof/verify-chain - open source, Bitcoin only.\n"
        "#21sats #blackjack #bitcoin #lightning #nostr #proof")
    tags = [["t", "21sats"], ["t", "blackjack"], ["t", "proof"]]
    event = nostr_lib.sign_event(table_secret(), 1, content, tags)

    def _publish():
        for relay in NOSTR_RELAYS:
            try:
                result = nostr_lib.publish_to_relay(relay, event)
                print(f"nostr proof publish {relay}: {result[:120]}",
                      flush=True)
            except Exception as e:
                print(f"nostr proof publish {relay} failed: {e}", flush=True)

    threading.Thread(target=_publish, daemon=True).start()
    return True


def current_player(handler, c):
    token = handler.headers.get("X-Session-Token", "")
    if token:
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        row = c.execute(
            "SELECT pubkey FROM sessions WHERE token_hash=? AND expires>?",
            (token_hash, int(time.time())),
        ).fetchone()
        if row:
            return row["pubkey"]
    guest_player = _guest_player_for_token(
        c, handler.headers.get("X-Guest-Token", ""))
    return guest_player or GUEST


def nostr_challenge(c):
    challenge = secrets.token_hex(16)
    kv_set(c, f"challenge:{challenge}", str(int(time.time()) + 300))
    return {
        "challenge": challenge,
        "kind": 22242,
        "instructions": "Sign a kind-22242 event with this challenge as content (NIP-07), then POST it to /api/nostr/login",
    }


def nostr_login(c, event, guest_token=None):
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
    migrated = migrate_guest_to_nostr(c, guest_token, pubkey)
    return {
        "session_token": token,
        "pubkey": pubkey,
        "npub": nostr_lib.npub_encode(pubkey),
        "balances": balances(c, pubkey),
        "migrated_guest": migrated,
        "display_name": _display_name(c, pubkey),
    }


# --------------------------------------------------------------------------
# HTTP layer
# --------------------------------------------------------------------------
def dealer_ok(handler):
    """Dealer authorization: DEALER_TOKEN header when configured;
    otherwise localhost only."""
    if DEALER_TOKEN:
        supplied = handler.headers.get("X-Dealer-Token", "")
        return hmac.compare_digest(supplied, DEALER_TOKEN)
    ip = handler.client_address[0] if handler.client_address else ""
    return ip in ("127.0.0.1", "::1")


def require_dealer(handler):
    if not dealer_ok(handler):
        raise PermissionError(
            "dealer authorization required (X-Dealer-Token header; "
            "set DEALER_TOKEN on the server, or call from localhost)")


def access_ok(handler):
    if not TABLE_ACCESS_CODE:
        return True
    supplied = handler.headers.get("X-Table-Code", "")
    return hmac.compare_digest(supplied, TABLE_ACCESS_CODE)



# ---- v10 platform: 100-feature registry + arcade tools -------------------
# HGX Arcade (games division of HGX Engineering) platform layer:
# lobby-first catalog, feature parity in ALL settings, and the
# 100-feature registry. Every registry entry is implemented below or
# in the client layer of lobby.html/index.html; docs/FEATURES-100.md
# enumerates where to find each one, docs/TESTING.md records the runs.
# Every registry entry is live and implemented (server API and/or client
# UI); docs/FEATURES-100.md enumerates where to find each one.
_START_TS = int(time.time())
_REQUEST_COUNT = [0]
_SPECTATORS = {}  # ip -> last /api/state ts
_AUDIT_ACTOR = "dealer"


def spectator_touch(ip):
    now = time.time()
    _SPECTATORS[ip] = now
    for key in [k for k, v in _SPECTATORS.items() if now - v > 90]:
        del _SPECTATORS[key]


def spectator_count():
    now = time.time()
    return sum(1 for v in _SPECTATORS.values() if now - v <= 90)


def audit(c, action, detail=""):
    """Dealer audit log + structured feature-event log line."""
    if os.environ.get("STRUCTURED_LOG") == "1" or sys.stdout.isatty():
        print(json.dumps({"ts": int(time.time()),
                          "event": "dealer_action",
                          "action": action}), flush=True)
    try:
        c.execute("INSERT INTO audit_log (ts, actor, action, detail) "
                  "VALUES (?,?,?,?)",
                  (int(time.time()), _AUDIT_ACTOR, action, str(detail)[:200]))
    except Exception:
        pass


def audit_log(c, limit=100):
    rows = c.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?",
                     (max(1, min(500, int(limit))),)).fetchall()
    return {"audit": [{"id": r["id"], "ts": r["ts"], "actor": r["actor"],
                       "action": r["action"], "detail": r["detail"]}
                      for r in rows]}


# Basic strategy (dealer stands all 17s, double any two, split to 4,
# DAS, surrender vs 9/10/A on hard 16, 15 vs 10).
_DEALER_BUST = {2: 0.354, 3: 0.374, 4: 0.394, 5: 0.416, 6: 0.423,
                7: 0.262, 8: 0.245, 9: 0.233, 10: 0.230, 11: 0.167}


def _rank_value(rank):
    rank = str(rank).upper()
    if rank == "A":
        return 11
    if rank in ("K", "Q", "J", "10", "T"):
        return 10
    return int(rank)


def strategy_hint(cards, dealer_up):
    """cards: list of ranks like ['A','7']; dealer_up: rank."""
    vals = [_rank_value(r) for r in cards]
    up = _rank_value(dealer_up)
    total = sum(vals)
    aces = vals.count(11)
    soft = aces > 0
    while total > 21 and aces:
        total -= 10
        aces -= 1
        soft = aces > 0
    pair = len(vals) == 2 and vals[0] == vals[1]
    action, why = "stand", ""
    if total >= 21:
        action, why = "stand", "21 or bust - nothing to decide"
    elif pair:
        v = vals[0]
        if v in (11, 8):
            action, why = "split", "always split aces and 8s"
        elif v == 10 or v == 5:
            action, why = ("stand", "never split 10s") if v == 10 else \
                ("double", "5s play as hard 10 - double")
        elif v == 4:
            action, why = ("split", "split 4s vs 5-6") if up in (5, 6) \
                else ("hit", "hit 4s vs other upcards")
        elif v in (2, 3, 7):
            action, why = ("split", "split small pairs vs 2-7") if up <= 7 \
                else ("hit", "hit vs strong upcard")
        elif v == 6:
            action, why = ("split", "split 6s vs 2-6") if up <= 6 \
                else ("hit", "hit 6s vs 7+")
        elif v == 9:
            action, why = ("stand", "stand 9s vs 7,10,A") if up in (7, 10, 11) \
                else ("split", "split 9s vs 2-6,8,9")
    elif soft:
        if total >= 19:
            action, why = "stand", "soft 19+ stands"
        elif total == 18:
            if up in (3, 4, 5, 6):
                action, why = "double", "soft 18 doubles vs 3-6"
            elif up in (2, 7, 8):
                action, why = "stand", "soft 18 stands vs 2,7,8"
            else:
                action, why = "hit", "soft 18 hits vs 9,10,A"
        elif total == 17:
            action, why = ("double", "soft 17 doubles vs 3-6") \
                if up in (3, 4, 5, 6) else ("hit", "soft 17 hits")
        else:
            action, why = ("double", "soft 13-16 doubles vs 5-6") \
                if up in (5, 6) else ("hit", "soft 13-16 hits")
    else:
        if total >= 17:
            action, why = "stand", "hard 17+ stands"
        elif total == 16 and up >= 9 and len(vals) == 2:
            action, why = "surrender", "surrender hard 16 vs 9,10,A"
        elif total == 15 and up == 10 and len(vals) == 2:
            action, why = "surrender", "surrender hard 15 vs 10"
        elif total >= 13:
            action, why = ("stand", "stand 13-16 vs 2-6") if up <= 6 \
                else ("hit", "hit 13-16 vs 7+")
        elif total == 12:
            action, why = ("stand", "stand 12 vs 4-6") if up in (4, 5, 6) \
                else ("hit", "hit 12 vs 2,3,7+")
        elif total == 11:
            action, why = ("double", "double 11 vs everything but ace") \
                if up != 11 else ("hit", "hit 11 vs ace (S17)")
        elif total == 10:
            action, why = ("double", "double 10 vs 2-9") if up <= 9 \
                else ("hit", "hit 10 vs 10,A")
        elif total == 9:
            action, why = ("double", "double 9 vs 3-6") if up in (3, 4, 5, 6) \
                else ("hit", "hit 9")
        else:
            action, why = "hit", "hard 8 or less always hits"
    p_ten = 16 / 52
    return {"cards": [str(r).upper() for r in cards], "dealer_up": up,
            "total": total, "soft": soft, "pair": pair,
            "action": action, "why": why,
            "dealer_bust_probability": _DEALER_BUST.get(up),
            "insurance_ev_per_sat": round(3 * p_ten - 1, 4),
            "insurance_note": "insurance pays 2:1; break-even needs "
                              "P(ten in hole) > 1/3, fresh shoe is "
                              "16/52 = 0.308 - negative EV",
            "hand_strength": round(min(1.0, max(0.0,
                (total - 4) / 17.0)), 3)}


def achievements(c, player=GUEST):
    rows = c.execute("SELECT net, detail FROM hands WHERE player=? "
                     "ORDER BY id ASC", (player,)).fetchall()
    hands = len(rows)
    blackjacks = 0
    best_streak = streak = 0
    biggest = 0
    for r in rows:
        biggest = max(biggest, r["net"])
        streak = streak + 1 if r["net"] > 0 else 0
        best_streak = max(best_streak, streak)
        try:
            detail = json.loads(r["detail"] or "{}")
            blackjacks += sum(1 for h in detail.get("hands", [])
                              if h.get("result") == "BLACKJACK")
        except Exception:
            pass
    tips = c.execute("SELECT COUNT(*) FROM tips WHERE from_player=?",
                     (player,)).fetchone()[0]
    rail_wins = c.execute(
        "SELECT COUNT(*) FROM rail_bets WHERE bettor=? AND status='won'",
        (player,)).fetchone()[0]
    flexes = c.execute("SELECT COUNT(*) FROM posts WHERE player=?",
                       (player,)).fetchone()[0]
    chats = sum(1 for m in get_chat(c)
                if m.get("name") == _short_label(player, c))
    defs = [
        ("first_hand", "First hand", "Play your first hand", hands >= 1),
        ("first_blackjack", "First blackjack", "Hit a natural 21",
         blackjacks >= 1),
        ("blackjack_5", "Five naturals", "5 blackjacks", blackjacks >= 5),
        ("hands_21", "21 hands", "Play 21 hands", hands >= 21),
        ("hands_100", "Century", "Play 100 hands", hands >= 100),
        ("streak_3", "Hot streak", "Win 3 in a row", best_streak >= 3),
        ("streak_5", "On fire", "Win 5 in a row", best_streak >= 5),
        ("big_win", "Big win", "Net +1,000 sats in one hand",
         biggest >= 1000),
        ("tipper", "Tipper", "Tip a player", tips >= 1),
        ("rail_winner", "Rail sharp", "Win a rail bet", rail_wins >= 1),
        ("flexer", "Flexer", "Post a flex", flexes >= 1),
        ("chatter", "Table talk", "Send a chat message", chats >= 1),
    ]
    return {"player": _short_label(player, c),
            "stats": {"hands": hands, "blackjacks": blackjacks,
                      "best_streak": best_streak, "biggest_win": biggest,
                      "tips_sent": tips, "rail_wins": rail_wins,
                      "flexes": flexes},
            "achievements": [{"id": i, "name": n, "description": d,
                              "unlocked": bool(u)}
                             for i, n, d, u in defs],
            "unlocked": sum(1 for *_, u in defs if u),
            "total": len(defs)}


def elo_ratings(c, currency="play"):
    """Sequential ELO vs the house baseline (1500), K=16, win=1 push=0.5."""
    rows = c.execute("SELECT player, net FROM hands WHERE currency=? "
                     "ORDER BY id ASC", (currency,)).fetchall()
    ratings, games = {}, {}
    for r in rows:
        rating = ratings.get(r["player"], 1500.0)
        score = 1.0 if r["net"] > 0 else (0.5 if r["net"] == 0 else 0.0)
        expected = 1 / (1 + 10 ** ((1500 - rating) / 400))
        ratings[r["player"]] = rating + 16 * (score - expected)
        games[r["player"]] = games.get(r["player"], 0) + 1
    out = []
    for player, rating in ratings.items():
        title = ("Grandmaster of the felt" if rating >= 1600 else
                 "Sharp" if rating >= 1550 else
                 "Regular" if rating >= 1500 else
                 "Grinder" if rating >= 1450 else "Learning the felt")
        out.append({"player": _short_label(player, c),
                    "elo": round(rating), "hands": games[player],
                    "title": title})
    out.sort(key=lambda x: -x["elo"])
    return {"currency": currency, "baseline": 1500, "k": 16,
            "ratings": out[:50]}


def daily_challenge(c, player=GUEST):
    tip = fetch_block_tip()
    height = tip.get("height") or (int(time.time()) // 86400)
    kinds = [
        ("win_hands", "Win 3 hands", 3),
        ("blackjack", "Hit a blackjack", 1),
        ("play_hands", "Play 5 hands", 5),
        ("net_positive", "Finish a hand net +210 sats", 210),
        ("tip", "Tip a player at the table", 1),
    ]
    kind, label, target = kinds[height % len(kinds)]
    since = int(time.time()) - 86400
    rows = c.execute("SELECT net, detail FROM hands WHERE player=? "
                     "AND ts>=?", (player, since)).fetchall()
    if kind == "win_hands":
        progress = sum(1 for r in rows if r["net"] > 0)
    elif kind == "play_hands":
        progress = len(rows)
    elif kind == "net_positive":
        progress = max([r["net"] for r in rows], default=0)
    elif kind == "blackjack":
        progress = 0
        for r in rows:
            try:
                detail = json.loads(r["detail"] or "{}")
                progress += sum(1 for h in detail.get("hands", [])
                                if h.get("result") == "BLACKJACK")
            except Exception:
                pass
    else:
        progress = c.execute(
            "SELECT COUNT(*) FROM tips WHERE from_player=? AND ts>=?",
            (player, since)).fetchone()[0]
    return {"block_height": tip.get("height"), "seed": height,
            "kind": kind, "label": label, "target": target,
            "progress": progress, "complete": progress >= target,
            "note": "deterministic from block height - every table on "
                    "the same block runs the same challenge"}


def tournament_view(c):
    raw = kv_get(c, "tournament", "")
    if not raw:
        return {"active": False}
    try:
        spec = json.loads(raw)
    except Exception:
        return {"active": False}
    ends = spec["start"] + spec["duration_s"]
    return {"active": time.time() < ends, "name": spec.get("name", ""),
            "start": spec["start"], "ends": ends,
            "seconds_left": max(0, int(ends - time.time()))}


def tournament_standings(c, currency="play", player=GUEST):
    view = tournament_view(c)
    if not view.get("start"):
        return {"tournament": view, "standings": []}
    rows = c.execute(
        "SELECT player, COUNT(*) hands, SUM(net) net, "
        "SUM(CASE WHEN net>0 THEN 1 ELSE 0 END) wins FROM hands "
        "WHERE currency=? AND ts>=? AND ts<=? GROUP BY player "
        "ORDER BY net DESC", (currency, view["start"], view["ends"])
    ).fetchall()
    return {"tournament": view, "currency": currency,
            "standings": [{"player": _short_label(r["player"], c),
                           "hands": r["hands"], "net": r["net"],
                           "wins": r["wins"]} for r in rows]}


_FEE_CACHE = {"at": 0, "value": None}


def fee_estimate():
    """Sat/vB from the dealer's own mempool when configured; honest
    None otherwise - never fabricated."""
    if time.time() - _FEE_CACHE["at"] < 60 and _FEE_CACHE["value"]:
        return _FEE_CACHE["value"]
    result = {"available": False, "source": BLOCK_TIP_URL or "not configured",
              "fastest_sat_vb": None, "half_hour_sat_vb": None,
              "hour_sat_vb": None}
    if BLOCK_TIP_URL:
        try:
            req = urllib.request.Request(
                BLOCK_TIP_URL + "/v1/fees/recommended",
                headers={"User-Agent": "21sats-arcade/10"})
            with urllib.request.urlopen(req, timeout=3) as resp:
                data = json.loads(resp.read().decode())
            result.update({"available": True,
                           "fastest_sat_vb": data.get("fastestFee"),
                           "half_hour_sat_vb": data.get("halfHourFee"),
                           "hour_sat_vb": data.get("hourFee")})
        except Exception:
            pass
    _FEE_CACHE.update({"at": time.time(), "value": result})
    return result


def metrics(c):
    def count(sql):
        try:
            return c.execute(sql).fetchone()[0]
        except Exception:
            return 0
    return {"version": VERSION, "api_version": API_VERSION,
            "uptime_s": int(time.time()) - _START_TS,
            "requests": _REQUEST_COUNT[0],
            "spectators": spectator_count(),
            "hands": count("SELECT COUNT(*) FROM hands"),
            "payments": count("SELECT COUNT(*) FROM ledger"),
            "posts": count("SELECT COUNT(*) FROM posts"),
            "tips": count("SELECT COUNT(*) FROM tips"),
            "rail_bets": count("SELECT COUNT(*) FROM rail_bets"),
            "registry_tables": count("SELECT COUNT(*) FROM registry_games"),
            "block_height": fetch_block_tip().get("height")}


CHANGELOG = [
    {"version": 10, "name": "HGX Arcade platform",
     "notes": "lobby-first games home, catalog, feature parity, "
              "100-feature registry"},
    {"version": 9, "name": "World lobby + Genesis Table",
     "notes": "hosted games registry, signed announce, funnel + onion"},
    {"version": 8, "name": "Anyone/invite + dealer node gate",
     "notes": "per-game access, invites, Core+LND attestation, fedi "
              "founding wizard"},
    {"version": 7, "name": "Proof",
     "notes": "SHA-256 deck/hand/payment chains, multi-party entropy, "
              "block-named rounds"},
    {"version": 6, "name": "Tips + Wall of Fame",
     "notes": "guest tips, history waitlist, guest-to-NIP migration"},
    {"version": 5, "name": "Rail betting",
     "notes": "guests bet on seated players"},
    {"version": 4, "name": "Flex + standings",
     "notes": "X/Nostr flex posts, comments, standings"},
    {"version": 3, "name": "Multiplayer + Cashu/Fedimint",
     "notes": "5 seats, side bets, ecash rails"},
    {"version": 2, "name": "Server table + Nostr + Lightning",
     "notes": "server-authoritative table, LNbits cashier, NIP-07"},
    {"version": 1, "name": "Offline play-sats table",
     "notes": "single-file provably-fair blackjack"},
]

I18N_EN = {
    "lobby.title": "HGX Arcade", "lobby.identity": "Connect identity",
    "lobby.node": "Your Bitcoin node", "lobby.games": "Games",
    "lobby.tables": "Hosted tables", "table.play": "Play",
    "table.bet": "Place bet", "table.deal": "Deal",
    "table.hit": "Hit", "table.stand": "Stand",
    "common.sats": "sats", "common.play_sats": "play sats",
    "common.real_sats": "real sats",
}

PLUGIN_MANIFEST_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "HGX Arcade game plugin manifest",
    "type": "object",
    "required": ["id", "name", "version", "path", "identity", "rails",
                 "proof"],
    "properties": {
        "id": {"type": "string", "pattern": "^[a-z0-9][a-z0-9_-]{1,31}$"},
        "name": {"type": "string"},
        "version": {"type": "integer", "minimum": 1},
        "path": {"type": "string", "pattern": "^/[a-z0-9_-]+$"},
        "identity": {"const": "NIP-07"},
        "rails": {"type": "array",
                  "items": {"enum": ["Lightning", "Cashu", "Fedimint"]}},
        "proof": {"const": "SHA-256"},
        "host": {"const": "dealer laptop / local setup"},
    },
}

# (id, category, name, where) - all live.
FEATURE_REGISTRY = [
    ("lobby_search", "lobby", "Table search", "lobby toolbar"),
    ("lobby_sort", "lobby", "Sort tables (seats/freshest/name)", "lobby toolbar"),
    ("lobby_filter_access", "lobby", "Filter public/private/open seats", "lobby toolbar"),
    ("lobby_filter_game", "lobby", "Filter by game (catalog-driven)", "lobby toolbar"),
    ("lobby_favorites", "lobby", "Favorite tables (star, persisted)", "lobby cards"),
    ("lobby_recently_played", "lobby", "Recently played tables", "lobby"),
    ("lobby_ping", "lobby", "Table ping / latency check", "lobby cards"),
    ("lobby_uptime", "lobby", "Table uptime badge", "lobby node strip"),
    ("lobby_sparkline", "lobby", "Player-count sparkline", "lobby stats"),
    ("copy_join_link", "lobby", "Copy join link", "lobby cards"),
    ("copy_invite", "lobby", "Copy invite code", "dealer panel"),
    ("qr_join", "lobby", "QR code for table join URL", "lobby + /api/qr.svg"),
    ("qr_onion", "lobby", "QR code for onion address", "lobby Genesis panel"),
    ("qr_invoice", "table", "QR code for Lightning invoice", "cashier"),
    ("sats_formatting", "lobby", "Sats formatting (sats / k sats / BTC)", "lobby + table toggle"),
    ("theme_picker", "lobby", "Theme picker orange/blue/green", "lobby + table"),
    ("density_toggle", "lobby", "Compact/comfortable density", "lobby + table"),
    ("reduced_motion", "lobby", "Reduced-motion toggle", "lobby + table"),
    ("sound_toggle", "table", "Sound toggle with synth sounds", "table"),
    ("keyboard_shortcuts", "table", "Keyboard shortcuts", "lobby + table"),
    ("help_overlay", "lobby", "Help overlay (?)", "lobby + table"),
    ("changelog_viewer", "lobby", "Changelog viewer", "lobby + /api/changelog"),
    ("version_badge", "lobby", "Version badge", "lobby + table header"),
    ("node_health_widgets", "lobby", "Node health widgets", "lobby step 2"),
    ("block_countdown", "lobby", "Next-block countdown estimate", "lobby node strip"),
    ("fee_estimate", "lobby", "Fee estimate from own mempool (honest n/a)", "/api/fees + lobby"),
    ("mempool_link", "lobby", "Mempool explorer link", "lobby node strip"),
    ("relay_status", "lobby", "Nostr relay status", "lobby step 2"),
    ("identicon", "lobby", "npub identicon avatar", "lobby identity"),
    ("profile_card", "lobby", "Player profile card", "lobby identity + table"),
    ("follow_players", "lobby", "Follow players (local list)", "lobby + standings"),
    ("mute_chat", "table", "Block/mute chat players (local)", "table chat"),
    ("chat_emotes", "table", "Chat emotes", "table chat"),
    ("chat_commands", "table", "Chat commands /tip /stats /help", "table chat"),
    ("announcements_banner", "lobby", "Dealer announcement / MOTD banner", "lobby + table"),
    ("maintenance_mode", "platform", "Maintenance mode (view/proof/withdraw stay open)", "dealer panel"),
    ("strategy_hint", "table", "Basic-strategy hint engine", "table tools + /api/strategy"),
    ("odds_calculator", "table", "Odds calculator", "table tools"),
    ("history_export", "table", "Hand history export CSV/JSON", "/api/export/history"),
    ("hand_replay", "table", "Replay last hand", "table tools"),
    ("insurance_ev", "table", "Insurance EV calculator", "/api/strategy + table"),
    ("count_tracker", "table", "Hi-Lo count tracker display", "table tools"),
    ("pnl_graph", "table", "Session P&L graph (SVG)", "table tools"),
    ("bankroll_alerts", "table", "Bankroll goal / stop-loss alerts", "table tools"),
    ("auto_rebet_config", "table", "Auto-rebet configuration", "table tools"),
    ("chip_presets", "table", "Chip presets", "table betting"),
    ("bet_ladder", "table", "Bet ladder (double/halve)", "table betting"),
    ("quick_actions", "table", "Quick double/split shortcuts", "table keys D/P"),
    ("hand_strength", "table", "Hand strength meter", "table tools"),
    ("dealer_bust_prob", "table", "Dealer bust probability", "/api/strategy + table"),
    ("side_bet_odds", "table", "Side-bet odds panel", "table tools"),
    ("achievements", "table", "Achievements/badges engine", "/api/achievements + table"),
    ("daily_challenge", "table", "Daily block-seeded challenge", "/api/challenge + table"),
    ("tournament_mode", "table", "Tournament mode (timed leaderboard)", "/api/tournament + dealer"),
    ("private_notes", "table", "Private per-player notes (local)", "table tools"),
    ("spectator_count", "table", "Spectator count", "table header + state"),
    ("seat_timer", "table", "Seat reservation timer display", "table"),
    ("turn_timer", "table", "Turn timer display", "table"),
    ("afk_config", "table", "AFK kick configuration (dealer)", "dealer panel"),
    ("rake_free_badge", "table", "Rake-free badge", "table header"),
    ("fairness_verifier", "table", "In-page fairness verifier", "proof tab"),
    ("entropy_ui", "table", "Entropy contribution UI", "proof tab"),
    ("proof_bundle", "table", "Proof bundle download", "proof tab"),
    ("payment_export", "table", "Payment history export", "/api/export/payments"),
    ("deposit_presets", "table", "Deposit presets", "cashier"),
    ("withdraw_address_book", "table", "Withdraw address book (local)", "cashier"),
    ("tip_presets", "table", "Tip presets", "tips tab"),
    ("tip_leaderboard_weekly", "table", "Weekly tip leaderboard", "wall of fame"),
    ("flex_templates", "table", "Flex post templates", "social tab"),
    ("share_card_themes", "table", "Share card themes", "/api/flex/<id>/card.svg?theme="),
    ("comment_reactions", "table", "Comment/post reactions beyond like", "/api/posts/<id>/react"),
    ("pinned_flex", "table", "Pinned flex (dealer)", "/api/dealer/pin"),
    ("player_titles", "table", "Player titles from standings/ELO", "/api/elo + standings"),
    ("season_standings", "table", "Season standings (90 days)", "/api/standings?window=season"),
    ("elo_rating", "table", "ELO rating", "/api/elo + table"),
    ("win_rate_badges", "table", "Win-rate badges", "standings"),
    ("feature_registry", "platform", "Feature registry (100 live entries)", "/api/features"),
    ("plugin_manifest", "platform", "Game plugin manifest schema", "/api/plugins/schema"),
    ("game_sdk_doc", "platform", "Game SDK documentation", "docs/SDK.md"),
    ("health_dashboard", "platform", "Health dashboard page", "/status"),
    ("metrics_endpoint", "platform", "Metrics endpoint", "/api/metrics"),
    ("audit_log", "platform", "Dealer audit log", "/api/dealer/audit"),
    ("backup_export", "platform", "Database backup export (dealer)", "/api/dealer/backup"),
    ("config_export", "platform", "Config export, secrets redacted (dealer)", "/api/dealer/config"),
    ("i18n_strings", "platform", "i18n strings file/endpoint", "/api/i18n/en"),
    ("accessibility", "platform", "Accessibility: ARIA, contrast, font size", "lobby + table"),
    ("pwa_manifest", "platform", "PWA manifest + installable", "/manifest.webmanifest"),
    ("offline_play", "platform", "Offline play page + service worker", "/offline + /sw.js"),
    ("favicon", "platform", "SVG favicon", "/favicon.svg"),
    ("opengraph_meta", "platform", "OpenGraph/Twitter meta", "lobby + table head"),
    ("sitemap_robots", "platform", "Sitemap + robots.txt", "/sitemap.xml /robots.txt"),
    ("security_headers", "platform", "Security headers (CSP/nosniff/frame)", "every response"),
    ("rate_limit_headers", "platform", "Rate-limit headers", "API responses"),
    ("request_ids", "platform", "Request IDs", "X-Request-Id header"),
    ("structured_logs", "platform", "Structured JSON request logs", "server log"),
    ("games_catalog", "platform", "Games catalog API (catalog-driven lobby)", "/api/games"),
    ("feature_parity_matrix", "platform", "Feature parity matrix, all settings", "/api/features"),
    ("qr_encoder", "platform", "Stdlib QR encoder (byte mode, ECC M)", "server/qr.py"),
    ("platform_doc", "platform", "Platform spec: add a future game", "docs/PLATFORM.md"),
    ("health_badge", "platform", "Embeddable health badge (block height SVG)", "/badge.svg"),
]
assert len(FEATURE_REGISTRY) == 100, len(FEATURE_REGISTRY)
assert len({f[0] for f in FEATURE_REGISTRY}) == 100


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Structured JSON request log (feature: structured_logs).
        # On when STRUCTURED_LOG=1 or stdout is a terminal; quiet when
        # piped (tests/CI) so a full pipe can never stall the table.
        if os.environ.get("STRUCTURED_LOG") == "1" or \
                sys.stdout.isatty():
            print(json.dumps({"ts": int(time.time()),
                              "ip": self.address_string(),
                              "msg": fmt % args}), flush=True)

    def send_response(self, code, message=None):
        _REQUEST_COUNT[0] += 1
        self._request_id = secrets.token_hex(8)
        self._status = code
        super().send_response(code, message)

    def end_headers(self):
        # Security + request-id + rate-limit headers on every response.
        self.send_header("X-Request-Id", getattr(self, "_request_id", "-"))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; img-src 'self' data:; "
                         "style-src 'self' 'unsafe-inline'; "
                         "script-src 'self' 'unsafe-inline'; "
                         "connect-src 'self' ws: wss:")
        self.send_header("X-RateLimit-Limit", "600")
        self.send_header("X-RateLimit-Window", "60")
        super().end_headers()

    def send_bytes(self, body, content_type, status=200, filename=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        if filename:
            self.send_header("Content-Disposition",
                             f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, obj, status=200):
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > 262144:
            raise ValueError("request too large")
        raw = self.rfile.read(length) if length else b"{}"
        return json.loads(raw.decode() or "{}")

    def do_GET(self):
        path = urlparse(self.path).path
        # Proof is public to table, dealer, players, guests and viewers -
        # no login, no access code.
        if path.startswith("/api/") and path != "/api/health" and \
                not path.startswith("/api/proof") and \
                path not in ("/api/fedi", "/api/dealer/node-check",
                             "/api/registry/games", "/api/games",
                             "/api/features", "/api/strategy",
                             "/api/changelog", "/api/metrics",
                             "/api/fees", "/api/elo", "/api/qr.svg",
                             "/api/i18n/en", "/api/plugins/schema",
                             "/api/tournament") and \
                not access_ok(self):
            return self.send_json({"error": "table access code required", "code_required": True}, 401)
        try:
            with LOCK:
                if path in ("/", "/lobby", "/lobby.html"):
                    body = STATIC_LOBBY.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                elif path == "/api/registry/games":
                    with db() as c:
                        result = registry_games(c)
                        c.commit()
                    self.send_json(result)
                elif path == "/api/features":
                    with db() as c:
                        result = features_matrix(c)
                        c.commit()
                    self.send_json(result)
                elif path == "/api/games":
                    with db() as c:
                        result = games_catalog(c)
                        c.commit()
                    self.send_json(result)
                elif path in ("/blackjack", "/table", "/index.html"):
                    body = STATIC_INDEX.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)

                elif path == "/api/strategy":
                    q = parse_qs(urlparse(self.path).query)
                    cards = q.get("cards", [""])[0].split(",")
                    self.send_json(strategy_hint(
                        [x for x in cards if x],
                        q.get("dealer", ["10"])[0]))
                elif path == "/api/achievements":
                    with db() as c:
                        self.send_json(achievements(
                            c, current_player(self, c)))
                elif path == "/api/elo":
                    q = parse_qs(urlparse(self.path).query)
                    with db() as c:
                        self.send_json(elo_ratings(
                            c, q.get("currency", ["play"])[0]))
                elif path == "/api/challenge":
                    with db() as c:
                        self.send_json(daily_challenge(
                            c, current_player(self, c)))
                elif path == "/api/tournament":
                    q = parse_qs(urlparse(self.path).query)
                    with db() as c:
                        self.send_json(tournament_standings(
                            c, q.get("currency", ["play"])[0],
                            current_player(self, c)))
                elif path == "/api/metrics":
                    with db() as c:
                        self.send_json(metrics(c))
                elif path == "/api/fees":
                    self.send_json(fee_estimate())
                elif path == "/api/changelog":
                    self.send_json({"changelog": CHANGELOG})
                elif path == "/api/i18n/en":
                    self.send_json({"locale": "en", "strings": I18N_EN})
                elif path == "/api/plugins/schema":
                    self.send_json(PLUGIN_MANIFEST_SCHEMA)
                elif path == "/api/qr.svg":
                    q = parse_qs(urlparse(self.path).query)
                    text = q.get("text", [""])[0][:213]
                    if not text:
                        raise ValueError("text required")
                    self.send_bytes(qr_lib.qr_svg(text).encode(),
                                    "image/svg+xml")
                elif path == "/badge.svg":
                    tip = fetch_block_tip()
                    label = f"HGX Arcade v{VERSION} block {tip.get('height') or 'n/a'}"
                    self.send_bytes(
                        ('<svg xmlns="http://www.w3.org/2000/svg" width="260" '
                         'height="28"><rect width="260" height="28" rx="6" '
                         'fill="#0a0a0c"/><text x="130" y="19" '
                         'text-anchor="middle" font-family="monospace" '
                         f'font-size="13" fill="#f7931a">{label}</text>'
                         '</svg>').encode(), "image/svg+xml")
                elif path == "/favicon.svg":
                    self.send_bytes(
                        b'<svg xmlns="http://www.w3.org/2000/svg" '
                        b'viewBox="0 0 64 64"><rect width="64" height="64" '
                        b'rx="12" fill="#0a0a0c"/><text x="32" y="46" '
                        b'font-size="40" text-anchor="middle" '
                        b'fill="#f7931a" font-family="Arial">&#8383;'
                        b'</text></svg>', "image/svg+xml")
                elif path == "/manifest.webmanifest":
                    self.send_json({
                        "name": "HGX Arcade", "short_name": "HGX Arcade",
                        "start_url": "/", "display": "standalone",
                        "background_color": "#070708",
                        "theme_color": "#f7931a",
                        "icons": [{"src": "/favicon.svg",
                                   "sizes": "any",
                                   "type": "image/svg+xml"}]})
                elif path == "/sw.js":
                    self.send_bytes(
                        b"const C='hgx-arcade-v10';"
                        b"self.addEventListener('install',e=>{"
                        b"e.waitUntil(caches.open(C).then(c=>c.addAll("
                        b"['/','/blackjack','/offline','/favicon.svg'])))});"
                        b"self.addEventListener('fetch',e=>{"
                        b"if(e.request.method!=='GET')return;"
                        b"e.respondWith(fetch(e.request).catch(()=>"
                        b"caches.match(e.request)))})",
                        "text/javascript")
                elif path == "/offline":
                    offline = STATIC_INDEX.parent / "play-offline.html"
                    if not offline.exists():
                        offline = STATIC_INDEX.parent / "index-v1-play.html"
                    self.send_bytes(offline.read_bytes(),
                                    "text/html; charset=utf-8")
                elif path == "/robots.txt":
                    self.send_bytes(b"User-agent: *\nAllow: /\n"
                                    b"Disallow: /api/\n", "text/plain")
                elif path == "/sitemap.xml":
                    base = PUBLIC_TABLE_URL or ""
                    urls = "".join(
                        f"<url><loc>{base}{u}</loc></url>"
                        for u in ("/", "/lobby", "/blackjack", "/status"))
                    self.send_bytes(
                        ('<?xml version="1.0" encoding="UTF-8"?>'
                         '<urlset xmlns="http://www.sitemaps.org/'
                         f'schemas/sitemap/0.9">{urls}</urlset>').encode(),
                        "application/xml")
                elif path == "/status":
                    with db() as c:
                        m = metrics(c)
                        state = public_state(c)
                    rows = "".join(
                        f"<tr><td>{k}</td><td>{v}</td></tr>"
                        for k, v in m.items())
                    self.send_bytes(
                        ("<!DOCTYPE html><html><head><title>HGX Arcade "
                         "status</title></head><body style='background:"
                         "#070708;color:#f5f1e8;font-family:monospace'>"
                         "<h1>HGX Arcade \u00b7 status</h1>"
                         f"<p>game {state['game']['name']} \u00b7 phase "
                         f"{state['phase']} \u00b7 dealer node "
                         f"{state['dealer_node']['dealer_runs_core_and_lnd_locally']}"
                         f"</p><table>{rows}</table>"
                         "<p><a href='/'>games lobby</a> \u00b7 "
                         "<a href='/blackjack'>blackjack</a></p>"
                         "</body></html>").encode(),
                        "text/html; charset=utf-8")
                elif path in ("/api/export/history",
                              "/api/export/payments"):
                    q = parse_qs(urlparse(self.path).query)
                    fmt = q.get("format", ["json"])[0]
                    with db() as c:
                        player = current_player(self, c)
                        if path.endswith("history"):
                            rows = c.execute(
                                "SELECT id, ts, currency, bet, net, "
                                "round_name FROM hands WHERE player=? "
                                "ORDER BY id", (player,)).fetchall()
                            records = [dict(r) for r in rows]
                        else:
                            rows = c.execute(
                                "SELECT id, ts, currency, delta, reason, "
                                "balance_after, round_name FROM ledger WHERE player=? "
                                "ORDER BY id", (player,)).fetchall()
                            records = [dict(r) for r in rows]
                    if fmt == "csv":
                        cols = list(records[0].keys()) if records else \
                            ["id", "ts"]
                        lines = [",".join(cols)] + [
                            ",".join(str(r.get(col, "")) for col in cols)
                            for r in records]
                        self.send_bytes(("\n".join(lines) + "\n").encode(),
                                        "text/csv",
                                        filename="21sats-export.csv")
                    else:
                        self.send_json({"records": records})
                elif path == "/api/dealer/audit":
                    require_dealer(self)
                    with db() as c:
                        self.send_json(audit_log(c))
                elif path == "/api/dealer/config":
                    require_dealer(self)
                    self.send_json({"config": {
                        "version": VERSION, "table_name": TABLE_NAME,
                        "access_mode": access_mode(db()),
                        "public_table_url": PUBLIC_TABLE_URL,
                        "genesis": GENESIS_TABLE,
                        "nostr_relays": len(NOSTR_RELAYS),
                        "cashu_configured": bool(CASHU_MINT_URL),
                        "fedimint_configured": bool(FEDIMINT_GATEWAY_URL),
                        "secrets": "redacted - never exported"}})
                elif path == "/api/dealer/backup":
                    require_dealer(self)
                    import sqlite3 as _sq
                    import tempfile as _tf
                    with db() as c:
                        audit(c, "backup_export")
                        c.commit()
                    fd, tmp = _tf.mkstemp(suffix=".sqlite3")
                    os.close(fd)
                    src = _sq.connect(str(DATA_DIR / "blackjack.db"))
                    dst = _sq.connect(tmp)
                    src.backup(dst)
                    dst.close(); src.close()
                    body = Path(tmp).read_bytes()
                    os.unlink(tmp)
                    self.send_bytes(body, "application/octet-stream",
                                    filename="21sats-backup.sqlite3")
                elif path == "/api/proof":
                    with db() as c:
                        self.send_json(proof_summary(c, recent=10))
                elif path == "/api/proof/hands":
                    q = parse_qs(urlparse(self.path).query)
                    with db() as c:
                        self.send_json(proof_hands(
                            c, q.get("limit", ["50"])[0]))
                elif path == "/api/proof/payments":
                    q = parse_qs(urlparse(self.path).query)
                    with db() as c:
                        self.send_json(proof_payments(
                            c, q.get("limit", ["50"])[0]))
                elif path == "/api/proof/verify-chain":
                    with db() as c:
                        self.send_json(verify_chains(c))
                elif path == "/api/health":
                    with db() as c:
                        state = public_state(c)
                    self.send_json({
                        "ok": True, "service": "21-sats-blackjack",
                        "version": VERSION,
                        "game": state["game"],
                        "proof_chains": state["proof"]["chains"],
                        "private_table": True,
                        "access_code_required": bool(TABLE_ACCESS_CODE),
                        "mock_lnbits": MOCK_LNBITS,
                        "cashier_configured": state["cashier"]["configured"],
                        "cashu": state["cashu"],
                        "fedimint": state["fedimint"],
                        "nostr_relays": len(NOSTR_RELAYS),
                        "table_npub": table_npub(),
                        "access": state["access"],
                        "dealer_node": {
                            "pass": state["dealer_node"][
                                "dealer_runs_core_and_lnd_locally"],
                            "real_sats_allowed": state["dealer_node"][
                                "real_sats_allowed"]},
                        "fedi": {"status": state["fedi"]["status"],
                                 "guardians_ready": state["fedi"][
                                     "guardians_ready"]},
                        "registry": state["registry"],
                        "api_version": VERSION,
                        "brand": "HGX Arcade",
                        "publisher": "HGX Engineering",
                        "lobby_url": "/",
                        "table_url": "/blackjack",
                        "games_url": "/api/games",
                        "phase": state["phase"],
                        "uptime_s": int(time.time()) - _START_TS,
                        "spectators": spectator_count(),
                        "announcement": state["announcement"],
                        "transparency": state["transparency"],
                    })
                elif path == "/api/dealer/node-check":
                    self.send_json(dealer_node_check(
                        detail=dealer_ok(self)))
                elif path == "/api/dealer/invites":
                    require_dealer(self)
                    with db() as c:
                        self.send_json(list_invites(c))
                elif path == "/api/dealer/registry":
                    require_dealer(self)
                    with db() as c:
                        self.send_json({"ok": True,
                                        "registry": registry_view(c)})
                elif path == "/api/fedi":
                    with db() as c:
                        self.send_json(fedi_view(
                            c, current_player(self, c)))
                elif path == "/api/chat":
                    with db() as c:
                        self.send_json({"chat": get_chat(c)})
                elif path == "/api/rail/history":
                    with db() as c:
                        self.send_json(rail_history(c, current_player(self, c)))
                elif path == "/api/wall":
                    with db() as c:
                        self.send_json(wall_of_fame(c, current_player(self, c)))
                elif path == "/api/waitlist":
                    with db() as c:
                        self.send_json(waitlist_view(c, current_player(self, c)))
                elif path == "/api/leaderboard":
                    with db() as c:
                        self.send_json(leaderboard(c))
                elif path == "/api/standings":
                    q = parse_qs(urlparse(self.path).query)
                    with db() as c:
                        self.send_json(standings(
                            c, q.get("window", ["all"])[0],
                            q.get("currency", ["play"])[0],
                            current_player(self, c)))
                elif path == "/api/posts":
                    q = parse_qs(urlparse(self.path).query)
                    with db() as c:
                        self.send_json(list_posts(
                            c, current_player(self, c),
                            q.get("limit", ["50"])[0]))
                elif path.startswith("/api/flex/") and path.endswith("/card.svg"):
                    post_id = int(path.split("/")[3])
                    with db() as c:
                        theme = parse_qs(urlparse(self.path).query).get(
                            "theme", ["ice"])[0]
                        svg = flex_card_svg(c, post_id, theme).encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "image/svg+xml; charset=utf-8")
                    self.send_header("Content-Length", str(len(svg)))
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.send_header("Content-Security-Policy", "default-src 'none'; sandbox")
                    self.end_headers()
                    self.wfile.write(svg)
                elif path.startswith("/api/posts/") and path.endswith("/comments"):
                    post_id = int(path.split("/")[3])
                    with db() as c:
                        self.send_json(list_comments(c, post_id, current_player(self, c)))
                elif path == "/api/state":
                    spectator_touch(self.client_address[0])
                    with db() as c:
                        self.send_json(public_state(c, current_player(self, c)))
                elif path == "/api/nostr/challenge":
                    with db() as c:
                        result = nostr_challenge(c)
                        c.commit()
                    self.send_json(result)
                elif path.startswith("/api/cashu/withdraw/"):
                    with db() as c:
                        self.send_json(cashu_withdrawal(
                            c, int(path.rsplit("/", 1)[1]), current_player(self, c)))
                elif path.startswith("/api/fedimint/deposit/"):
                    with db() as c:
                        self.send_json(fedimint_deposit_check(
                            c, int(path.rsplit("/", 1)[1]), current_player(self, c)))
                        c.commit()
                elif path.startswith("/api/deposit/"):
                    with db() as c:
                        self.send_json(check_deposit(c, path.rsplit("/", 1)[1],
                                                     current_player(self, c)))
                        c.commit()
                elif path == "/api/history":
                    with db() as c:
                        player = current_player(self, c)
                        ledger = [dict(r) for r in c.execute(
                            "SELECT ts, currency, delta, balance_after, reason, entry_hash, block_height, round_name FROM ledger WHERE player=? ORDER BY id DESC LIMIT 50", (player,))]
                        hands = [dict(r) for r in c.execute(
                            "SELECT ts, currency, bet, net, hand_hash, block_height, round_name FROM hands WHERE player=? ORDER BY id DESC LIMIT 50", (player,))]
                    self.send_json({"ledger": ledger, "hands": hands})
                else:
                    self.send_json({"error": "not found"}, 404)
        except PermissionError as e:
            self.send_json({"error": str(e)}, 403)
        except ValueError as e:
            self.send_json({"error": str(e)}, 400)
        except Exception as e:
            self.send_json({"error": f"server error: {e}"}, 500)

    def do_POST(self):
        path = urlparse(self.path).path
        if path not in ("/api/proof/verify", "/api/registry/announce") \
                and not access_ok(self):
            return self.send_json({"error": "table access code required", "code_required": True}, 401)
        try:
            body = self.read_json()
            with LOCK, db() as c:
                player = current_player(self, c)
                if path == "/api/proof/verify":
                    server_seed = body.get("server_seed") or ""
                    shoe_id = body.get("shoe_id") or ""
                    if not server_seed or not shoe_id:
                        raise ValueError("verify needs server_seed and "
                                         "shoe_id (revealed at reshuffle)")
                    result = verify_deck_proof(
                        server_seed, body.get("client_seeds") or [],
                        body.get("block", "unavailable"), shoe_id,
                        client_seed_hashes=body.get("client_seed_hashes"))
                    expected = body.get("expected_deck_commitment") or \
                        body.get("deck_commitment")
                    if expected:
                        result["expected_deck_commitment"] = expected
                        result["matches"] = \
                            result["deck_commitment"] == expected
                    if body.get("expected_commitment"):
                        result["commitment_matches"] = \
                            result["commitment"] == \
                            body["expected_commitment"]
                elif path == "/api/registry/announce":
                    result = registry_announce(
                        c, body, ip=self.client_address[0]
                        if self.client_address else "unknown")
                elif path == "/api/dealer/registry":
                    require_dealer(self)
                    result = set_registry_settings(
                        c, listed=body.get("listed"),
                        public_url=body.get("public_url"))
                elif path == "/api/dealer/access":
                    require_dealer(self)
                    result = set_access_mode(c, body.get("mode"))
                    audit(c, "access_mode", body.get("mode"))
                    result["access"] = access_view(c, player)
                elif path == "/api/dealer/invites":
                    require_dealer(self)
                    result = create_invite(
                        c, body.get("label", ""),
                        body.get("max_uses", 1),
                        body.get("expires_hours", 168))
                elif path == "/api/dealer/invites/revoke":
                    require_dealer(self)
                    result = revoke_invite(c, body.get("id"))
                elif path == "/api/dealer/announce":
                    require_dealer(self)
                    if "motd" in body:
                        kv_set(c, "motd", str(body.get("motd") or "")[:280])
                    if "maintenance" in body:
                        kv_set(c, "maintenance",
                               "1" if body.get("maintenance") else "0")
                    if "afk_seconds" in body:
                        kv_set(c, "afk_seconds", str(max(0, min(
                            3600, int(body.get("afk_seconds") or 0)))))
                    if body.get("tournament_minutes"):
                        kv_set(c, "tournament", json.dumps({
                            "name": str(body.get("tournament_name")
                                        or "Arcade tournament")[:80],
                            "start": int(time.time()),
                            "duration_s": int(body["tournament_minutes"])
                            * 60}))
                    audit(c, "announce", json.dumps(body)[:180])
                    result = {"ok": True,
                              "motd": kv_get(c, "motd", ""),
                              "maintenance": kv_get(c, "maintenance", "0")
                              == "1",
                              "afk_seconds": int(kv_get(c, "afk_seconds",
                                                        "0") or 0),
                              "tournament": tournament_view(c)}
                elif path == "/api/dealer/pin":
                    require_dealer(self)
                    post_id = body.get("post_id")
                    _require_post(c, post_id)
                    pinned = 0 if body.get("unpin") else 1
                    if pinned:
                        c.execute("UPDATE posts SET pinned=0")
                    c.execute("UPDATE posts SET pinned=? WHERE id=?",
                              (pinned, post_id))
                    audit(c, "pin_flex", post_id)
                    result = {"ok": True, "post_id": post_id,
                              "pinned": bool(pinned)}
                elif path.startswith("/api/posts/") and \
                        path.endswith("/react"):
                    post_id = int(path.split("/")[3])
                    _require_post(c, post_id)
                    emoji = str(body.get("emoji") or "")[:8]
                    if emoji not in ("\u26a1", "\U0001f525", "\U0001f40b",
                                     "\U0001f9ca", "\U0001f3b2", "\u2764"):
                        raise ValueError("unsupported reaction")
                    existing = c.execute(
                        "SELECT 1 FROM reactions WHERE post_id=? "
                        "AND player=? AND emoji=?",
                        (post_id, player, emoji)).fetchone()
                    if existing:
                        c.execute("DELETE FROM reactions WHERE post_id=? "
                                  "AND player=? AND emoji=?",
                                  (post_id, player, emoji))
                        reacted = False
                    else:
                        c.execute("INSERT INTO reactions VALUES (?,?,?,?)",
                                  (post_id, player, emoji,
                                   int(time.time())))
                        reacted = True
                    counts = {r["emoji"]: r["n"] for r in c.execute(
                        "SELECT emoji, COUNT(*) n FROM reactions "
                        "WHERE post_id=? GROUP BY emoji", (post_id,))}
                    result = {"post_id": post_id, "emoji": emoji,
                              "reacted": reacted, "reactions": counts}
                elif path == "/api/invite/redeem":
                    result = redeem_invite(c, body.get("code"), player)
                elif path == "/api/fedi/start":
                    result = fedi_start(
                        c, body.get("name"), player,
                        dealer=dealer_ok(self),
                        guardian_name=body.get("guardian_name", ""),
                        endpoint=body.get("endpoint", ""),
                        runs_core_lnd=body.get("runs_core_lnd") is True)
                elif path == "/api/fedi/invite":
                    result = fedi_invite(
                        c, body.get("npub") or body.get("pubkey") or
                        body.get("ref", ""), body.get("label", ""),
                        player, dealer=dealer_ok(self))
                elif path == "/api/fedi/accept":
                    result = fedi_accept(
                        c, player, body.get("name", ""),
                        body.get("endpoint", ""),
                        body.get("runs_core_lnd") is True,
                        slot=body.get("slot"))
                elif path == "/api/fedi/complete":
                    result = fedi_complete(
                        c, body.get("federation_id"),
                        body.get("invite_code"), player,
                        dealer=dealer_ok(self))
                elif path == "/api/entropy":
                    result = contribute_entropy(c, body.get("seed"), player)
                elif path == "/api/guest":
                    result = create_guest_token(c)
                elif path == "/api/tip":
                    result = send_tip(c, body.get("seat"), body.get("player"),
                                      body.get("amount"),
                                      body.get("currency", "play"),
                                      body.get("message", ""), player)
                    result["state"] = public_state(c, player)
                elif path == "/api/profile":
                    result = set_display_name(c, body.get("display_name"), player)
                elif path == "/api/waitlist":
                    result = join_waitlist(c, body.get("bet"),
                                           body.get("currency", "play"),
                                           player, body.get("side_pairs", 0),
                                           body.get("side_21_3", 0))
                elif path == "/api/waitlist/promote":
                    if GAME["phase"] == "done":
                        _maybe_promote_after_settle(c)
                    elif GAME["phase"] == "betting":
                        _promote_waitlist(c)
                    result = public_state(c, player)
                elif path == "/api/nostr/login":
                    result = nostr_login(
                        c, body.get("event"),
                        body.get("guest_token") or
                        self.headers.get("X-Guest-Token", ""))
                elif path == "/api/nostr/logout":
                    token = self.headers.get("X-Session-Token", "")
                    c.execute("DELETE FROM sessions WHERE token_hash=?",
                              (hashlib.sha256(token.encode()).hexdigest(),))
                    result = {"ok": True}
                elif path == "/api/seat":
                    take_seat(c, body.get("bet"), body.get("currency", "play"),
                              player, body.get("side_pairs", 0),
                              body.get("side_21_3", 0))
                    result = public_state(c, player)
                elif path == "/api/rail":
                    rail_bet = place_rail_bet(
                        c, body.get("seat"), body.get("pick"),
                        body.get("amount"), body.get("currency", "play"),
                        player)
                    result = public_state(c, player)
                    result["rail_bet"] = rail_bet
                elif path == "/api/deal":
                    deal(c, body.get("bet"), body.get("currency", "play"), player,
                         body.get("side_pairs", 0), body.get("side_21_3", 0))
                    result = public_state(c, player)
                elif path == "/api/chat":
                    result = post_chat(c, body.get("text"), player)
                elif path == "/api/flex":
                    result = create_flex(c, player, body.get("hand_id"),
                                         body.get("text"))
                elif path.startswith("/api/flex/") and path.endswith("/nostr"):
                    row = _require_post(c, int(path.split("/")[3]))
                    result = {"ok": True, "published": publish_flex(row),
                              "relays": len(NOSTR_RELAYS)}
                elif path.startswith("/api/posts/") and path.endswith("/comments"):
                    result = add_comment(c, int(path.split("/")[3]),
                                         body.get("text"), player)
                elif path.startswith("/api/posts/") and path.endswith("/like"):
                    result = toggle_like(c, int(path.split("/")[3]), player)
                elif path == "/api/action":
                    action(c, body.get("action", ""), player)
                    result = public_state(c, player)
                elif path == "/api/solo/deal":
                    # bet omitted/null = instant rebet of last solo bet
                    solo_deal(c, body.get("bet"),
                              body.get("currency", "play"), player,
                              body.get("side_pairs", 0),
                              body.get("side_21_3", 0))
                    result = public_state(c, player)
                elif path == "/api/solo/action":
                    solo_action(c, body.get("action", ""), player)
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
                elif path == "/api/cashu/deposit":
                    result = cashu_deposit(c, body.get("token", ""), player)
                elif path == "/api/cashu/withdraw":
                    if body.get("confirm") is not True:
                        raise ValueError("Cashu withdrawal needs confirm=true")
                    result = cashu_withdraw(c, body.get("amount"), player)
                elif path == "/api/fedimint/deposit":
                    result = fedimint_deposit_create(c, body.get("amount"), player)
                elif path == "/api/fedimint/withdraw":
                    if body.get("confirm") is not True:
                        raise ValueError("Fedimint withdrawal needs confirm=true")
                    result = fedimint_withdraw(c, body.get("bolt11", ""), player)
                elif path == "/api/withdraw":
                    if body.get("confirm") is not True:
                        raise ValueError("withdrawal needs confirm=true")
                    result = withdraw(c, body.get("bolt11", ""), player)
                else:
                    self.send_json({"error": "not found"}, 404)
                    return
                c.commit()
            self.send_json(result)
        except RegistryRateLimited as e:
            self.send_json({"error": str(e)}, 429)
        except PermissionError as e:
            self.send_json({"error": str(e)}, 403)
        except ValueError as e:
            self.send_json({"error": str(e)}, 400)
        except Exception as e:
            self.send_json({"error": f"server error: {e}"}, 500)


    def do_DELETE(self):
        path = urlparse(self.path).path
        if not access_ok(self):
            return self.send_json({"error": "table access code required", "code_required": True}, 401)
        try:
            with LOCK, db() as c:
                player = current_player(self, c)
                if path.startswith("/api/dealer/invites/"):
                    require_dealer(self)
                    result = revoke_invite(
                        c, int(path.rsplit("/", 1)[1]))
                elif path == "/api/waitlist":
                    result = leave_waitlist(c, player)
                elif path.startswith("/api/comments/"):
                    result = delete_comment(c, int(path.rsplit("/", 1)[1]), player)
                else:
                    return self.send_json({"error": "not found"}, 404)
                c.commit()
            self.send_json(result)
        except PermissionError as e:
            self.send_json({"error": str(e)}, 403)
        except ValueError as e:
            self.send_json({"error": str(e)}, 400)
        except Exception as e:
            self.send_json({"error": f"server error: {e}"}, 500)


def main():
    init_db()
    load_game()
    server = ThreadingHTTPServer((BIND_HOST, PORT), Handler)
    start_registry_heartbeat()
    print(f"21 Sats v10 listening on {PORT} (mock_lnbits={MOCK_LNBITS}, lobby=/ table=/blackjack)", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
