#!/usr/bin/env python3
"""
21 Sats - Lightning Blackjack v13 iPhone+iPad+website server (HGX Arcade Tier-1:
multi-hand solo, speed/pre-decisions/autopilot, infinite shared
hand, limit tiers/variants, extra side bets with published RTP,
live stats + 200-round history, provably-fair drawer + client
seed, solo autoplay, responsible-play suite, VIP/XP + rakeback).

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
import logging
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
import socket
from datetime import datetime, timezone
from xml.sax.saxutils import escape as xml_escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

import nostr as nostr_lib
import qr as qr_lib
import sovereign as sovereign_lib
import rail16 as rail16_lib
import bitcoin17 as bitcoin17_lib
import counting18 as counting18_lib
import spectator19 as spectator19_lib
import operator20 as operator20_lib
_log = logging.getLogger("21sats")


# --- SSRF guard (CodeQL #40): user-influenced fetches ---------------------
# Operator-configured endpoints (env: BLOCK_TIP_URL, LNBITS_URL,
# REGISTRY_URLS, LND_REST_URL, NOSTR_RELAYS) are the operator's own choice.
# Anything a player/peer can influence (relay info, LNURL/zap callback,
# Cashu mint, push endpoint) must pass this: http/https only, no
# credentials in URL, host resolves only to public IPs (blocks loopback,
# private, link-local incl. 169.254.169.254 metadata, reserved, multicast).
# ALLOW_PRIVATE_FETCH=1 is an explicit operator opt-in for LAN self-hosting.
ALLOW_PRIVATE_FETCH = os.environ.get("ALLOW_PRIVATE_FETCH", "0") == "1"

def _assert_public_url(url):
    u = urlparse(url)
    if u.scheme != "https" or not u.hostname or u.username or u.password:
        raise ValueError("public fetch must use https:// (TLS verified)")
    host = u.hostname
    if host.endswith(".onion"):
        raise ValueError("onion fetch requires Tor proxy; refused direct")
    if ALLOW_PRIVATE_FETCH:
        return url
    try:
        infos = socket.getaddrinfo(host, u.port or 443, proto=socket.IPPROTO_TCP)
    except Exception:
        raise ValueError("host does not resolve") from None
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if not ip.is_global:
            raise ValueError("URL resolves to a non-public address; refused (SSRF guard)")
    return url

def _valid_domain(domain):
    # Label-wise check (no regex): avoids polynomial backtracking on
    # attacker-controlled lud16 domains (CodeQL ReDoS, PR #41).
    if not domain or len(domain) > 253:
        return False
    labels = domain.split(".")
    if len(labels) < 2 or len(labels[-1]) < 2 or not labels[-1].isalpha():
        return False
    for label in labels:
        if not 1 <= len(label) <= 63 or label[0] == "-" or label[-1] == "-":
            return False
        if not all(ch.isalnum() or ch == "-" for ch in label):
            return False
    return True

def _safe_urlopen(url_or_req, timeout=10, **kw):
    url = url_or_req.full_url if hasattr(url_or_req, "full_url") else str(url_or_req)
    _assert_public_url(url)
    # Guarded by _assert_public_url above (refuses non-http(s),
    # credentialed, onion, non-global-IP hosts); CodeQL does not model
    # that guard. See docs/CODEQL-AUDIT-40.md + tests/test_security_codeql.py.
    # codeql[py/full-ssrf]
    return urllib.request.urlopen(url_or_req, timeout=timeout, **kw)  # noqa: S310 lgtm[py/full-ssrf]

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

def _require_secure_endpoint(url, what="endpoint"):
    """Credentials/bearer material only over verified TLS, except an
    operator-local endpoint (loopback/private/Docker-internal) where
    plain HTTP never leaves the dealer's own machine/LAN segment.
    Public plain-HTTP is refused (CodeQL insecure-protocol/TLS)."""
    u = urlparse(url or "")
    if u.username or u.password:
        raise ValueError(f"{what} URL must not embed credentials")
    if u.scheme == "https" and u.hostname:
        return url
    if u.scheme == "http" and _is_local_host(u.hostname or ""):
        return url
    raise ValueError(f"{what} must use https:// (http only for local endpoints)")

# --- encryption at rest for bearer material (Cashu proofs/tokens) ---
# Authenticated encryption from stdlib primitives: HMAC-SHA256 in
# counter mode (encrypt) + encrypt-then-MAC, independent subkeys,
# random 128-bit nonce per value. Key: AT_REST_ENCRYPTION_KEY env
# (>=32 chars, operator secret store). Real (non-mock) Cashu fails
# closed without it; mock mode uses an ephemeral process key.
_AT_REST_EPHEMERAL = secrets.token_bytes(32)
def _at_rest_key():
    raw = os.environ.get("AT_REST_ENCRYPTION_KEY", "")
    if raw:
        if len(raw) < 32:
            raise ValueError("AT_REST_ENCRYPTION_KEY must be at least 32 characters")
        return hashlib.sha256(b"21sats-at-rest-v1|" + raw.encode()).digest()
    return None
def _require_at_rest_key():
    if _at_rest_key() is None and not globals().get("CASHU_MOCK"):
        raise ValueError("AT_REST_ENCRYPTION_KEY is required before real Cashu "
                         "bearer material is stored (fail closed)")
def _at_rest_crypt(data, nonce, key):
    enc_key = hmac.new(key, b"enc", hashlib.sha256).digest()
    out = bytearray()
    counter = 0
    while len(out) < len(data):
        out += hmac.new(enc_key, nonce + counter.to_bytes(4, "big"),
                        hashlib.sha256).digest()
        counter += 1
    return bytes(a ^ b for a, b in zip(data, out))
def encrypt_at_rest(text):
    key = _at_rest_key() or _AT_REST_EPHEMERAL
    nonce = secrets.token_bytes(16)
    ct = _at_rest_crypt(text.encode(), nonce, key)
    mac_key = hmac.new(key, b"mac", hashlib.sha256).digest()
    tag = hmac.new(mac_key, nonce + ct, hashlib.sha256).digest()
    return "enc:v1:" + base64.urlsafe_b64encode(nonce + tag + ct).decode()
def decrypt_at_rest(value):
    if not value or not str(value).startswith("enc:v1:"):
        return value  # legacy plaintext row, migrated on next write
    key = _at_rest_key() or _AT_REST_EPHEMERAL
    raw = base64.urlsafe_b64decode(str(value)[7:].encode())
    nonce, tag, ct = raw[:16], raw[16:48], raw[48:]
    mac_key = hmac.new(key, b"mac", hashlib.sha256).digest()
    if not hmac.compare_digest(
            tag, hmac.new(mac_key, nonce + ct, hashlib.sha256).digest()):
        raise ValueError("stored bearer material failed authentication")
    return _at_rest_crypt(ct, nonce, key).decode()

PORT = int(os.environ.get("PORT", "2121"))
BIND_HOST = os.environ.get("BIND_HOST", "0.0.0.0")
# Optional shared secret for private online games. When set, every API
# call (except /api/health) must send it as the X-Table-Code header.
TABLE_ACCESS_CODE = os.environ.get("TABLE_ACCESS_CODE", "")
ALLOW_REAL_SATS = os.environ.get("ALLOW_REAL_SATS", "0") == "1"
# v8: per-game access. TABLE_ACCESS_MODE=anyone (default) or invite.
# The dealer switches mode for the next round via POST /api/dealer/access,
# authorized by DEALER_TOKEN (X-Dealer-Token header); with no token set,
# dealer actions are accepted from localhost only.
TABLE_ACCESS_MODE = os.environ.get("TABLE_ACCESS_MODE", "anyone").strip().lower()
if TABLE_ACCESS_MODE not in ("anyone", "invite"):
    TABLE_ACCESS_MODE = "anyone"
DEALER_TOKEN = os.environ.get("DEALER_TOKEN", "")
# Dealer sovereignty, enforced: the ONLY way real sats run is the
# dealer running a Bitcoin node (Core RPC verified) + LND (direct
# REST verified) locally. No escape hatch: REQUIRE_DEALER_NODE is
# retained only as a reported constant and cannot disable the gate.
# Mock mode is simulated sats for tests, never real sats.
REQUIRE_DEALER_NODE = True
# Optional direct LND REST check (getinfo). Macaroon is server-side only,
# never exposed in any response.
LND_REST_URL = os.environ.get("LND_REST_URL", "").rstrip("/")
LND_MACAROON_HEX = os.environ.get("LND_MACAROON_HEX", "")
# LND REST serves a self-signed cert: pin it by pointing this at the
# cert file (tls.cert from the LND data dir). TLS is always verified;
# there is no unverified fallback (CodeQL TLS alert, 2026-12-19).
LND_TLS_CERT = os.environ.get("LND_TLS_CERT", "")
# Optional direct Bitcoin Core RPC audit (getblockchaininfo). When set,
# the Core leg must pass RPC verification (main chain, not IBD,
# blocks==headers, tip hash matches) - a local tip URL alone is only
# labelled a local tip source, never claimed as verified Core.
BITCOIN_RPC_URL = os.environ.get("BITCOIN_RPC_URL", "").rstrip("/")
BITCOIN_RPC_USER = os.environ.get("BITCOIN_RPC_USER", "")
BITCOIN_RPC_PASSWORD = os.environ.get("BITCOIN_RPC_PASSWORD", "")
BITCOIN_RPC_COOKIE_FILE = os.environ.get("BITCOIN_RPC_COOKIE_FILE", "")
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
STATIC_GUI = Path(os.environ.get("STATIC_GUI")
                  or _static_default("gui.html"))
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
# v15 sovereign update (2026-12-17): 100 self-sovereign features,
# 79 live / 21 roadmap (docs/FEATURES-100-SOVEREIGN.md). Health
# version reports 15; API contract stays 14 (additive /api/sovereign/*).
VERSION = 19  # v19: spectator rail delayed view + replay, /api/spectator19/* (counting engine v18 retained)
RELEASE_VERSION = "19.0.0"  # spectator rail; real sats still gated by ALLOW_REAL_SATS + dealer node-check
API_VERSION = 14  # stable API contract version (docs/PLATFORM.md)
X_HANDLE = os.environ.get("X_HANDLE", "@basementjarvisu")
if X_HANDLE and not X_HANDLE.startswith("@"):
    X_HANDLE = "@" + X_HANDLE

MIN_BET = 21
MAX_BET = 21000
# v11 limit tiers (min preset -> max 1000x) + table variants.
TABLE_TIERS = {21: (21, 21000), 210: (210, 210000),
               2100: (2100, 2100000), 21000: (21000, 21000000)}
TABLE_VARIANTS = ("classic", "speed", "infinite", "salon")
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
                      "game_id": "TEXT NOT NULL DEFAULT 'blackjack'",
                      "variant": "TEXT NOT NULL DEFAULT 'classic'",
                      "tier": "INTEGER NOT NULL DEFAULT 21",
                      "min_bet": "INTEGER NOT NULL DEFAULT 21",
                      "max_bet": "INTEGER NOT NULL DEFAULT 21000"})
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
    "version": VERSION, "release": RELEASE_VERSION, "beta": False,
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
# v19 spectator rail: redacted snapshots released after a delay.
SPECTATOR_DELAY_SECONDS = spectator19_lib.clamp_delay(
    os.environ.get("SPECTATOR_DELAY_SECONDS", spectator19_lib.DELAY_DEFAULT))
SPECTATOR_BUFFER = spectator19_lib.SnapshotBuffer(SPECTATOR_DELAY_SECONDS)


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
                    print("v3 migration: interrupted v2 hand refunded",
                          flush=True)  # fixed string: no amounts logged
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
            _log.warning("loop4: swallowed exception in player_label", exc_info=True)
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
        "side_bets": s.get("side_bets") or {},
        "initial_bets": s.get("initial_bets") or [s["bet"]],
        "side_results": s.get("side_results", {}),
        "net": s.get("net"),
        "main_net": s.get("main_net"),
        "hand_id": s.get("hand_id"),
        "done": bool(s.get("done")),
    }


def player_stats(c, player=GUEST):
    """The caller's OWN record from settled hands (solo + multiplayer),
    never the shared table totals. Hands counts settled sub-hands."""
    rows = c.execute("SELECT net, detail FROM hands WHERE player=?",
                     (player,)).fetchall()
    wins = losses = pushes = blackjacks = hands = 0
    for r in rows:
        try:
            detail = json.loads(r["detail"] or "{}")
        except Exception:
            detail = {}
        subs = detail.get("hands") or [{}]
        hands += len(subs)
        blackjacks += sum(1 for h in subs
                          if h.get("result") == "BLACKJACK")
        if r["net"] > 0:
            wins += 1
        elif r["net"] < 0:
            losses += 1
        else:
            pushes += 1
    return {"hands": hands, "wins": wins, "losses": losses,
            "pushes": pushes, "blackjacks": blackjacks,
            "settled_rounds": len(rows)}


def _enforce_turn_deadline(c):
    """A multiplayer round must never freeze on an idle seat: once the
    published turn deadline passes, any state poll applies the honest
    decision (stand 12+, hit <=11, decline insurance) and advances.
    Solo hands are never auto-played."""
    if GAME.get("mode") == "solo":
        return
    for _ in range(50):
        if GAME.get("phase") not in ("player", "insurance"):
            return
        deadline = GAME.get("turn_deadline_ts")
        # Legacy rounds dealt before deadlines existed have none:
        # treat a missing deadline in player/insurance as expired.
        if deadline and int(time.time()) < deadline:
            return
        try:
            honest_decision(c)
        except Exception:
            return


def public_state(c, player=GUEST):
    _enforce_turn_deadline(c)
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
    state = {
        "version": VERSION, "release": RELEASE_VERSION, "beta": False,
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
        "stats": player_stats(c, player),
        "table_stats": GAME["stats"],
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
        "limits": {"min_bet": table_config(c)["min_bet"],
                   "max_bet": table_config(c)["max_bet"],
                   "tier": table_config(c)["tier"],
                   "variant": table_config(c)["variant"],
                   "faucet": FAUCET,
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
        "transparency": {"version": VERSION, "release": RELEASE_VERSION, "beta": False, "license": "MIT",
                         "source_url": SOURCE_URL, "open_source": True,
                         "bitcoin_only": True, "denomination": "sats",
                         "proof": "SHA-256 decks, hands and payments; "
                                  "games named by block height",
                         "access": "per-game anyone / invite-only; proof "
                                   "always public",
                         "dealer_node": "dealer runs Bitcoin Core + LND "
                                        "locally; only way real sats run is dealer Bitcoin node (Core RPC verified) + LND (direct REST verified) locally - absolutely no exceptions on it",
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
        "table_config": table_config(c),
        "infinite": infinite_public(c, player),
        "v11": v11_player_view(c, player),
        "turn_deadline_ts": GAME.get("turn_deadline_ts"),
        "spectators": spectator_count(),
        "tournament": tournament_view(c),
        "waitlist": waitlist_view(c, player),
        "wall": wall_of_fame(c, player, recent_limit=5),
        "tips": {"min_tip": MIN_TIP, "max_tip": MAX_TIP,
                 "note": "Tip a seated player; top tippers make the Wall of Fame."},
        "spectator19": {"delay_seconds": SPECTATOR_DELAY_SECONDS,
                        "view": "/api/spectator19/view",
                        "replays": "/api/spectator19/replays",
                        "note": "Delayed, hole-card-hidden spectator rail; "
                                "settled replay with proof."},
    }
    if GAME.get("mode") != "solo":
        SPECTATOR_BUFFER.capture(state)
    return state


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
        "version": VERSION, "release": RELEASE_VERSION, "beta": False,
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


def _validate_bet(bet, currency, c=None, apply_tier=True):
    if currency not in ("play", "real"):
        raise ValueError("currency must be play or real")
    lo, hi = MIN_BET, MAX_BET
    if apply_tier and c is not None:
        cfg = table_config(c)
        lo, hi = cfg["min_bet"], cfg["max_bet"]
    if not isinstance(bet, int) or isinstance(bet, bool) or bet < lo or bet > hi:
        raise ValueError(f"bet must be {lo} to {hi} sats "
                         f"(table tier {lo})")
    if currency == "real":
        require_real_sats()


def _validate_side(amount, name):
    if amount is None:
        return 0
    if not isinstance(amount, int) or isinstance(amount, bool) or \
            not (amount == 0 or MIN_SIDE_BET <= amount <= MAX_SIDE_BET):
        raise ValueError(f"{name} side bet must be 0 or {MIN_SIDE_BET} to {MAX_SIDE_BET} sats")
    return amount


def take_seat(c, bet, currency, player=GUEST, side_pairs=0, side_21_3=0,
              side_bets=None, hand_bets=None):
    if kv_get(c, "maintenance", "0") == "1":
        raise ValueError("table is in maintenance mode - viewing, proof "
                         "and withdrawals stay open")
    if GAME["phase"] in ("player", "insurance"):
        raise ValueError("a round is already in play - join the waitlist")
    apply_pending_access(c)
    require_table_access(c, player, "take a seat")
    if hand_bets:
        for hb in hand_bets:
            _validate_bet(hb, currency, c)
        bet = hand_bets[0]
    else:
        _validate_bet(bet, currency, c)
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
    _seat_player(c, bet, currency, player, side_pairs, side_21_3,
                 side_bets=side_bets, hand_bets=hand_bets)


def _seat_player(c, bet, currency, player, side_pairs=0, side_21_3=0,
                 side_bets=None, hand_bets=None):
    """Escrow + seat without phase/full checks (callers enforce those).
    v11: hand_bets = 1-5 initial hands (multi-hand solo); side_bets =
    dict of extra side stakes (any_pair/hot_3/bust_it/dealer_pair)
    alongside the legacy perfect-pairs / 21+3 stakes."""
    side_pairs = _validate_side(side_pairs, "perfect pairs")
    side_21_3 = _validate_side(side_21_3, "21+3")
    stakes = normalize_side_bets(side_bets, side_pairs, side_21_3)
    bets = list(hand_bets) if hand_bets else [bet]
    if not (1 <= len(bets) <= 5):
        raise ValueError("multi-hand solo plays 1 to 5 hands")
    for hb in bets:
        _validate_bet(hb, currency, c)
    total = sum(bets) + sum(stakes.values())
    check_bet_allowed(c, player, currency, total)
    if balances(c, player)[currency] < total:
        raise ValueError("insufficient balance for bet plus side bets")
    for hb in bets:
        adjust(c, currency, -hb, "bet escrow", player=player)
    for key, stake in stakes.items():
        if stake:
            adjust(c, currency, -stake,
                   f"side bet escrow ({SIDE_BET_LABELS[key]})",
                   player=player)
    GAME["seats"].append({
        "player": player, "bet": bets[0], "currency": currency,
        "initial_bets": list(bets),
        "hands": [{"cards": [], "bet": hb, "done": False,
                   "doubled": False, "split_aces": False,
                   "from_split": False, "result": ""} for hb in bets],
        "active_hand": 0,
        "insurance_bet": sum(bets) // 2, "insurance_taken": False,
        "insurance_decided": False,
        "side_pairs": stakes["pairs"], "side_21_3": stakes["twentyone3"],
        "side_bets": stakes, "side_results": {},
        "deferred_side_settled": False,
        "net": -total, "main_net": -sum(bets), "total_bet": total,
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
    _validate_bet(amount, currency, c, apply_tier=False)
    check_bet_allowed(c, player, currency, amount)
    if amount < MIN_RAIL_BET or amount > MAX_RAIL_BET:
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
        print("rail: pending bets refunded, round never dealt", flush=True)
    elif GAME["phase"] == "done":
        if GAME["seats"]:
            _settle_rail_bets(c)
        else:
            _refund_pending_rail(c, "round gone (restart)")
    # betting with seats / insurance / player: round can still finish.

# ---- side bets -----------------------------------------------------------
def perfect_pairs(cards):
    """Return (name, (num, den) profit odds) or (None, 0)."""
    a, b = cards[0], cards[1]
    if a["rank"] != b["rank"]:
        return None, 0
    if a["suit"] == b["suit"]:
        return "perfect pair", (25, 1)
    if a["red"] == b["red"]:
        return "coloured pair", (12, 1)
    return "mixed pair", (6, 1)


def _rank_num(rank):
    return {"A": 1, "J": 11, "Q": 12, "K": 13}.get(rank) or int(rank)


def twentyone_plus_three(cards):
    """Player two cards + dealer upcard. Return (name, odds) or (None, 0).
    Odds are (num, den) profit odds throughout the side-bet pack."""
    ranks = sorted(_rank_num(c["rank"]) for c in cards)
    suits = [c["suit"] for c in cards]
    flush = len(set(suits)) == 1
    trips = len(set(ranks)) == 1
    straight = (ranks[2] - ranks[0] == 2 and len(set(ranks)) == 3) or ranks == [1, 12, 13]
    if trips and flush:
        return "suited trips", (100, 1)
    if straight and flush:
        return "straight flush", (40, 1)
    if trips:
        return "three of a kind", (30, 1)
    if straight:
        return "straight", (10, 1)
    if flush:
        return "flush", (5, 1)
    return None, 0


def _side_payout(stake, odds):
    """odds = (num, den) profit odds; payout = stake + floored profit."""
    if not odds:
        return 0
    num, den = odds
    return stake + stake * num // den


def _settle_side_bets(c, seat):
    """Deal-time side bets: decided by cards already public (player's
    first two + dealer upcard) - perfect pairs, 21+3, hot 3. Side bets
    ride on the first hand in multi-hand solo (documented)."""
    stakes = seat.get("side_bets") or {}
    results = dict(seat.get("side_results") or {})
    first = seat["hands"][0]["cards"]
    for key, fn, cards in (
        ("pairs", perfect_pairs, first),
        ("twentyone3", twentyone_plus_three, first + [GAME["dealer"][0]]),
        ("hot_3", hot_three, first + [GAME["dealer"][0]]),
    ):
        stake = stakes.get(key, 0)
        if not stake or key in results:
            continue
        name, odds = fn(cards)
        payout = _side_payout(stake, odds) if name else 0
        if payout:
            adjust(c, seat["currency"], payout,
                   f"{SIDE_BET_LABELS[key]} payout ({name})",
                   player=seat["player"])
            seat["net"] += payout
        results[key] = {"stake": stake, "result": name or "no win",
                        "odds": (odds[0] / odds[1]) if odds else 0,
                        "payout": payout}
    seat["side_results"] = results


def _settle_deferred_side_bets(c, seat):
    """Round-end side bets: any pair + dealer pair (need the hole card,
    so they settle only once it is public - no information leak) and
    bust it (dealer's final hand; refunded void if the dealer never
    plays out a hand, e.g. every player hand ended early)."""
    if seat.get("deferred_side_settled"):
        return
    seat["deferred_side_settled"] = True
    stakes = seat.get("side_bets") or {}
    results = dict(seat.get("side_results") or {})
    first = seat["hands"][0]["cards"]
    dealer = GAME["dealer"]
    for key in ("any_pair", "dealer_pair", "bust_it"):
        stake = stakes.get(key, 0)
        if not stake or key in results:
            continue
        if key == "any_pair":
            name, odds = any_pair(first, dealer[:2])
        elif key == "dealer_pair":
            name, odds = dealer_pair(dealer[:2])
        else:
            name, odds = bust_it(dealer)
            if name == "void":
                adjust(c, seat["currency"], stake,
                       "bust it refund (dealer did not play out)",
                       player=seat["player"])
                seat["net"] += stake
                results[key] = {"stake": stake, "result": "void - refunded",
                                "odds": 0, "payout": stake}
                continue
        payout = _side_payout(stake, odds) if name else 0
        if payout:
            adjust(c, seat["currency"], payout,
                   f"{SIDE_BET_LABELS[key]} payout ({name})",
                   player=seat["player"])
            seat["net"] += payout
        results[key] = {"stake": stake, "result": name or "no win",
                        "odds": (odds[0] / odds[1]) if odds else 0,
                        "payout": payout}
    seat["side_results"] = results


def _has_deferred_side(seat):
    stakes = seat.get("side_bets") or {}
    return any(stakes.get(k) for k in ("any_pair", "dealer_pair", "bust_it"))


def deal(c, bet=None, currency="play", player=GUEST, side_pairs=0,
         side_21_3=0, side_bets=None, hand_bets=None):
    if GAME["phase"] in ("player", "insurance"):
        raise ValueError("a hand is already in play")
    if GAME["phase"] == "betting" and GAME["seats"]:
        if _seat_of(player)[1] is None:
            raise ValueError("only a seated player can deal this round - take a seat first")
        _start_round(c)
        return
    # Legacy solo flow: auto-seat the caller and deal immediately.
    take_seat(c, bet, currency, player, side_pairs, side_21_3,
              side_bets=side_bets, hand_bets=hand_bets)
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
        "version": VERSION, "release": RELEASE_VERSION, "beta": False, "mode": "solo", "solo_player": player,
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
            _log.warning("loop4: swallowed exception in _load_solo_game", exc_info=True)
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
              side_pairs=0, side_21_3=0, side_bets=None, hands=None,
              rebet_multiplier=1):
    """Deal solo immediately - no waiting for other seats. v11:
    hands=[bets] plays 1-5 hands vs the dealer, each with its own bet.
    bet=None (and no hands) is an instant REBET of the last solo bets;
    rebet_multiplier=2 is 2x REBET (every hand doubled, tier-checked)."""
    with _solo_context(c, player):
        if GAME["phase"] in ("player", "insurance"):
            raise ValueError("your solo hand is already in play - "
                             "finish it first")
        if rebet_multiplier not in (1, 2):
            raise ValueError("rebet_multiplier must be 1 or 2")
        if hands is not None:
            if not isinstance(hands, list) or not (1 <= len(hands) <= 5):
                raise ValueError("hands must be a list of 1 to 5 bets")
            hand_bets = [h * rebet_multiplier if isinstance(h, int)
                         and not isinstance(h, bool) else h
                         for h in hands]
            bet = hand_bets[0]
        elif bet is None:
            last = GAME["seats"][0] if GAME["seats"] else None
            if not last:
                raise ValueError("no previous solo bet to rebet - "
                                 "place a bet first")
            currency = last["currency"]
            side_pairs = last.get("side_pairs", 0)
            side_21_3 = last.get("side_21_3", 0)
            if side_bets is None:
                side_bets = {k: v for k, v in
                             (last.get("side_bets") or {}).items()
                             if k not in ("pairs", "twentyone3") and v}
            hand_bets = [b * rebet_multiplier
                         for b in (last.get("initial_bets")
                                   or [last["bet"]])]
            bet = hand_bets[0]
            # Clear the finished hand so take_seat re-seats cleanly.
            GAME.update(phase="done", dealer=[], seats=[],
                        active_seat=0)
        else:
            hand_bets = [bet * rebet_multiplier] \
                if rebet_multiplier == 2 else None
            if hand_bets:
                bet = hand_bets[0]
        deal(c, bet, currency, player, side_pairs, side_21_3,
             side_bets=side_bets, hand_bets=hand_bets)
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
                      "hands": last.get("initial_bets") or [last["bet"]],
                      "side_pairs": last.get("side_pairs", 0),
                      "side_21_3": last.get("side_21_3", 0),
                      "side_bets": last.get("side_bets") or {}}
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
        # v11: every seated player's saved client seed feeds the entropy
        # automatically (editable per player, shown in the proof drawer).
        for seat in GAME["seats"]:
            seed = v11_player(c, seat["player"]).get("client_seed")
            if seed:
                SHOE.add_client_seed(seat["player"],
                                     _short_label(seat["player"], c), seed)
        # Fix entropy + deck commitment BEFORE any card is drawn, and
        # persist it - this record is the pre-deal publication.
        SHOE.finalize(stamp["block_height"], stamp["block_hash"])
        save_game(c)
    SHOE.rounds_played += 1
    GAME["dealer"] = []
    GAME["active_seat"] = 0
    for seat in GAME["seats"]:
        for hand in seat["hands"]:
            hand["cards"].append(SHOE.draw())
    GAME["dealer"].append(SHOE.draw())
    for seat in GAME["seats"]:
        for hand in seat["hands"]:
            hand["cards"].append(SHOE.draw())
    GAME["dealer"].append(SHOE.draw())
    GAME["stats"]["hands"] += sum(len(s["hands"]) for s in GAME["seats"])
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
        GAME["turn_deadline_ts"] = int(time.time()) + turn_seconds(c)
        GAME["message"] = ("Dealer shows an ace. Insurance pays 2:1 - "
                           "each seat decides. " + " ".join(side_msgs)).strip()
        save_game(c)
    else:
        _resolve_blackjacks(c, side_msgs)
    apply_auto_decisions(c)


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
        "mode": GAME.get("mode", "multiplayer"),
        "initial_bets": seat.get("initial_bets") or [seat["bet"]],
        "side_bets": seat.get("side_bets") or {},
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
    try:
        v11_accrue(c, seat["player"], seat["currency"], seat["total_bet"])
    except Exception:
        pass  # XP/rakeback accrual never blocks settlement
    publish_result(seat["net"], seat["total_bet"], player=seat["player"],
                   currency=seat["currency"], message=GAME["message"])


def _resolve_blackjacks(c, prefix_msgs=None):
    """After insurance decisions (or immediately vs a non-ace upcard):
    settle initial hands where dealer or player has blackjack (every
    hand in multi-hand solo); other hands play on."""
    dealer_bj = is_blackjack(GAME["dealer"])
    msgs = list(prefix_msgs or [])
    for seat in GAME["seats"]:
        if seat.get("settled"):
            continue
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
        for hi, hand in enumerate(seat["hands"]):
            if hand.get("done") or hand.get("from_split"):
                continue
            player_bj = is_blackjack(hand["cards"])
            if not (dealer_bj or player_bj):
                continue
            hand["done"] = True
            tag = (f"{player_label(seat['player'])[:12]} hand {hi + 1}"
                   if len(seat["hands"]) > 1
                   else player_label(seat["player"])[:12])
            if player_bj and dealer_bj:
                adjust(c, seat["currency"], hand["bet"], "push refund",
                       player=seat["player"])
                seat["net"] += hand["bet"]
                seat["main_net"] = seat.get("main_net", -hand["bet"]) + hand["bet"]
                hand["result"] = "push"
                GAME["stats"]["pushes"] += 1
                msgs.append(f"{tag}: both blackjack, push.")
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
                msgs.append(f"{tag} blackjack! "
                            f"Pays 3:2 - {profit} sats profit.")
            else:
                hand["result"] = "dealer blackjack"
                GAME["stats"]["losses"] += 1
                msgs.append(f"{tag}: dealer blackjack.")
        if seat["hands"] and all(h.get("done") for h in seat["hands"]):
            seat["done"] = True
    # Record fully-settled seats now - unless deferred side bets still
    # need the hole card public (they settle at round end, then record).
    GAME["message"] = " ".join(msgs)
    for seat in GAME["seats"]:
        if not seat.get("settled") and seat.get("done") and \
                not _has_deferred_side(seat):
            _settle_deferred_side_bets(c, seat)
            _record_seat(c, seat)
    _advance_to_next_seat(c, msgs)


def _advance_to_next_seat(c, msgs=None):
    for i, seat in enumerate(GAME["seats"]):
        if not seat.get("done"):
            GAME["active_seat"] = i
            GAME["phase"] = "player"
            for hi, h in enumerate(seat["hands"]):
                if not h.get("done"):
                    seat["active_hand"] = hi
                    break
            GAME["turn_deadline_ts"] = int(time.time()) + turn_seconds(c)
            turn = (f"{player_label(seat['player'])[:12]} to act: "
                    f"{hand_value(seat['hands'][seat['active_hand']]['cards'])['total']}.")
            GAME["message"] = (" ".join(msgs or []) + " " + turn).strip() \
                if msgs else turn
            save_game(c)
            return
    _finalize_round(c, msgs)


def _finalize_round(c, msgs=None):
    """Round fully decided: deferred side bets (hole card now public),
    record any seat not yet recorded, settle rail, after-settle hooks."""
    GAME["phase"] = "done"
    GAME["turn_deadline_ts"] = None
    for seat in GAME["seats"]:
        _settle_deferred_side_bets(c, seat)
    for seat in GAME["seats"]:
        _record_seat(c, seat)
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
            GAME["turn_deadline_ts"] = int(time.time()) + turn_seconds(c)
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
            if h.get("result") in ("BLACKJACK", "push",
                                   "dealer blackjack"):
                continue  # settled at the deal (multi-hand safe)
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
    _finalize_round(c)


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
            check_wager_limit(c, player, seat["currency"],
                              seat["insurance_bet"])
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
            apply_auto_decisions(c)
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
        check_wager_limit(c, player, currency, h["bet"])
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
        _cap = 8 if len(seat.get("initial_bets") or [1]) > 1 else 4
        if len(seat["hands"]) >= _cap:
            raise ValueError(f"maximum {_cap} hands")
        check_wager_limit(c, player, currency, h["bet"])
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
    apply_auto_decisions(c)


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
                print("nostr publish ok", flush=True)
            except Exception as e:
                print("nostr publish failed", flush=True)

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
            _log.warning("loop4: swallowed exception in standings", exc_info=True)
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
                print("nostr publish ok", flush=True)
            except Exception as e:
                print("nostr publish failed", flush=True)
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
            _log.warning("loop4: swallowed exception in migrate_guest_to_nostr", exc_info=True)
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
    _validate_bet(bet, currency, c)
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
              "url_https": urlparse(LND_REST_URL).scheme == "https",
              "macaroon_configured": bool(LND_MACAROON_HEX),
              "tls_cert_pinned": bool(LND_TLS_CERT),
              "reachable": False, "synced_to_chain": False,
              "synced_to_graph": False, "block_height": None,
              "alias": None, "version": None, "error": None}
    try:
        _require_secure_endpoint(LND_REST_URL, "LND REST")
        if urlparse(LND_REST_URL).scheme != "https":
            raise ValueError("LND REST must use https:// with verified TLS "
                             "(pin tls.cert via LND_TLS_CERT)")
        headers = {"Content-Type": "application/json"}
        if LND_MACAROON_HEX:
            headers["Grpc-Metadata-macaroon"] = LND_MACAROON_HEX
        req = urllib.request.Request(LND_REST_URL + "/v1/getinfo",
                                     headers=headers)
        # LND serves a self-signed cert on the dealer's own machine:
        # verify against the pinned cert file when configured, else the
        # system trust store. Never unverified (macaroon is in flight).
        ctx = ssl.create_default_context(
            cafile=LND_TLS_CERT or None)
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
_CORE_CACHE = {"at": 0.0, "key": None, "value": None}

def _core_rpc_check(tip):
    """Direct Bitcoin Core RPC getblockchaininfo audit. None when not
    configured. Credentials via env/cookie file, secure endpoint only,
    never logged or returned."""
    if not BITCOIN_RPC_URL:
        return None
    key = (BITCOIN_RPC_URL, bool(BITCOIN_RPC_USER),
           bool(BITCOIN_RPC_COOKIE_FILE))
    now = time.time()
    if _CORE_CACHE["key"] == key and now - _CORE_CACHE["at"] < 15:
        return _CORE_CACHE["value"]
    result = {"configured": True, "url_local": _is_local_url(BITCOIN_RPC_URL),
              "reachable": False, "chain": None, "blocks": None,
              "headers": None, "initial_block_download": None,
              "best_block_hash": None, "verified": False, "error": None}
    try:
        _require_secure_endpoint(BITCOIN_RPC_URL, "Bitcoin Core RPC")
        user, password = BITCOIN_RPC_USER, BITCOIN_RPC_PASSWORD
        if BITCOIN_RPC_COOKIE_FILE:
            user, _, password = Path(
                BITCOIN_RPC_COOKIE_FILE).read_text().strip().partition(":")
        if not user or not password:
            raise ValueError("Core RPC credentials not configured "
                             "(BITCOIN_RPC_USER/PASSWORD or COOKIE_FILE)")
        body = json.dumps({"jsonrpc": "1.0", "id": "21sats",
                           "method": "getblockchaininfo",
                           "params": []}).encode()
        auth = base64.b64encode(f"{user}:{password}".encode()).decode()
        req = urllib.request.Request(
            BITCOIN_RPC_URL, data=body, method="POST",
            headers={"Content-Type": "application/json",
                     "Authorization": f"Basic {auth}"})
        ctx = ssl.create_default_context() \
            if urlparse(BITCOIN_RPC_URL).scheme == "https" else None
        with urllib.request.urlopen(req, timeout=5, context=ctx) as r:
            info = json.loads(r.read().decode() or "{}").get("result") or {}
        result.update(reachable=True, chain=info.get("chain"),
                      blocks=info.get("blocks"), headers=info.get("headers"),
                      initial_block_download=bool(
                          info.get("initialblockdownload")),
                      best_block_hash=info.get("bestblockhash"))
        result["verified"] = bool(
            result["url_local"] and result["chain"] == "main"
            and not result["initial_block_download"]
            and isinstance(result["blocks"], int)
            and result["blocks"] == result["headers"]
            and (not tip.get("hash")
                 or tip["hash"] == result["best_block_hash"]))
    except Exception as e:
        result["error"] = str(e)[:200]
    _CORE_CACHE.update(at=now, key=key, value=result)
    return result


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
    # Env-override tip is a test pin, never live Core evidence.
    core_rpc = _core_rpc_check(tip)
    # Only direct Core RPC verification passes. A local tip source,
    # public mempool, or env-override pin is evidence for display,
    # never a real-sats pass.
    core_pass = bool(core_rpc is not None and core_rpc["verified"])
    cashier = cashier if cashier is not None else cashier_status()
    direct = _lnd_direct_check()
    if MOCK_LNBITS:
        lnd_pass, lnd_via = False, "mock simulated sats (tests only, never real)"
    elif direct is not None:
        # Dealer-local claim requires local + https + macaroon-proven
        # operator control + chain sync; height must not lag Core tip
        # by more than 6 blocks when both heights are known.
        height_ok = (tip["height"] is None
                     or direct["block_height"] is None
                     or abs(tip["height"] - direct["block_height"]) <= 6)
        lnd_pass = bool(direct["reachable"] and direct["synced_to_chain"]
                        and direct["url_local"] and direct["url_https"]
                        and direct["macaroon_configured"] and height_ok)
        lnd_via = "direct LND REST getinfo"
    else:
        # LNbits cashier answering is not LND verification.
        lnd_pass = False
        lnd_via = "direct LND REST not configured (cashier alone never passes)"
    node_pass = bool(core_pass and lnd_pass)
    real_allowed = bool(ALLOW_REAL_SATS and node_pass and not MOCK_LNBITS)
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
                    "real sats locked: only way is dealer Bitcoin node "
                    "(Core RPC verified) + LND (direct REST verified) "
                    "running locally - no bypass")},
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
                 "tip_source_local": tip_local,
                 "rpc_configured": core_rpc is not None,
                 "rpc_verified": bool(core_rpc and core_rpc["verified"]),
                 "evidence": ("direct Core RPC getblockchaininfo"
                              if core_rpc is not None else
                              "local tip source only - Core RPC not "
                              "configured, not claimed as verified Core")},
        "lnd": {"pass": bool(lnd_pass), "via": lnd_via,
                "direct_configured": direct is not None,
                "cashier_configured": bool(cashier.get("configured")),
                "cashier_answering": bool(
                    cashier.get("configured") and
                    not cashier.get("real_table_locked"))},
        "require_dealer_node": True,
        "only_way_real_sats": "run Bitcoin node (Core RPC verified) + "
                              "LND (direct REST verified) locally",
        "mock_simulated_sats": bool(MOCK_LNBITS),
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
    if detail and core_rpc is not None:
        result["core"]["rpc"] = core_rpc
    if not detail:
        _NODE_CACHE.update(at=now, key=key, value=result)
    return result


def quality_audit(c):
    """Operator Quality Audit + Health + Uptime Score (0-100).

    Honest by construction: unknown liquidity/payout data scores 0 with
    the reason stated, never fabricated. Weights: node sync 25,
    LND liquidity 20, uptime 15, proof integrity 15, payout 10,
    fairness 10, response 5. See docs/AUDIT.md."""
    node = dealer_node_check()
    chains = verify_chains(c)
    uptime = int(time.time()) - _START_TS
    hands = chains.get("hands", {}).get("count", 0)
    parts = []
    def add(name, pts, mx, why):
        parts.append({"name": name, "points": round(pts, 1), "max": mx,
                      "why": why})
    add("node_sync", 25 if node["dealer_runs_core_and_lnd_locally"] else
        (12 if node["core"]["pass"] or node["lnd"]["pass"] else 0), 25,
        node["attestation"])
    liq = bool(os.environ.get("REAL_SATS_PROVEN") == "1" and
               node["lnd"]["cashier_answering"] and not MOCK_LNBITS)
    add("lnd_liquidity", 20 if liq else 0, 20,
        "cashier answering + real sats allowed" if liq else
        "no proven channel liquidity yet (funding/channel pending)")
    add("uptime", 15 * min(1, uptime / 86400), 15,
        f"up {uptime}s this run; full marks at 24h")
    ok = chains.get("ok", chains.get("valid", False))
    add("proof_integrity", 15 if ok else 0, 15,
        f"hash chains verify, {hands} hands" if ok else
        "chain verification not passing")
    add("payout", 10 if liq else 0, 10,
        "withdraw path live" if liq else
        "payout unproven until first real withdraw")
    add("fairness", 10 if hands else 5, 10,
        "committed shoe + hash-chained hands" if hands else
        "committed shoe ready, no hands yet")
    add("response", 5, 5, "health endpoint answering")
    score = round(sum(p["points"] for p in parts), 1)
    grade = ("A" if score >= 90 else "B" if score >= 75 else
             "C" if score >= 60 else "D" if score >= 40 else "F")
    return {"ok": True, "score": score, "grade": grade, "max": 100,
            "badge": f"Quality {grade} · {score}/100",
            "uptime_s": uptime, "parts": parts,
            "honest_gaps": [p["why"] for p in parts
                            if p["points"] < p["max"]],
            "docs": "docs/AUDIT.md"}


def require_real_sats():
    """Real-sats gate (bets, tips, deposits in). Withdrawals/exits are
    never gated - leaving with your sats always works."""
    if not ALLOW_REAL_SATS:
        raise ValueError("real-sats table is disabled by the operator "
                         "(ALLOW_REAL_SATS=0)")
    if MOCK_LNBITS:
        return  # simulated sats only; no real money can move in mock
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
    # Linear-time parse, no regex on user input (CodeQL ReDoS).
    host, sep, port = endpoint.rpartition(":")
    host_ok = bool(host) and len(host) <= 253 and all(
        ch.isalnum() or ch in "._-" for ch in host)
    if host.startswith("[") and host.endswith("]"):
        try:
            ipaddress.IPv6Address(host[1:-1]); host_ok = True
        except ValueError:
            host_ok = False
    if not sep or not host_ok or not port.isdigit() or len(port) > 5 \
            or not (1 <= int(port) <= 65535):
        raise ValueError("guardian endpoint must be host:port "
                         "(e.g. guardian.example.com:8173)")
    return endpoint


def _fedi_compose_snippet(name, slot):
    gname = "".join(ch if ch.isalnum() or ch == "-" else "-"
                    for ch in (name or f"guardian-{slot}").lower())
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
     "modes": ["solo", "multiplayer", "multi-hand solo", "speed",
               "infinite shared hand", "salon"],
     "variants": list(TABLE_VARIANTS),
     "tiers": [{"tier": t, "min_bet": TABLE_TIERS[t][0],
                "max_bet": TABLE_TIERS[t][1]}
               for t in sorted(TABLE_TIERS)],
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
            variants_hosted=sorted({g.get("variant") or "classic"
                                    for g in tables}),
            tiers_hosted=sorted({g.get("tier") or 21 for g in tables}),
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
        "version": VERSION, "release": RELEASE_VERSION, "beta": False,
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
     "lobby+table", "only way real sats run is dealer Bitcoin node (Core RPC verified) + LND (direct REST verified) locally, absolutely no exceptions; play never locked"),
    ("fedi_founding", "Fedi founding (4 guardians)", 1, 1, 0, 1, 1, 1,
     "table", "guardians are trusted NIP-07 npubs by design"),
    ("lobby_registry", "Lobby / registry / catalog", 1, 1, 1, 1, 1, 1,
     "lobby", "private tables redacted, proof still public"),
    ("genesis", "Genesis Table pinned first", 1, 1, 1, 1, 1, 1,
     "lobby+table", "seeded in every lobby; join lands /blackjack"),
    ("identity", "Identity: guest + NIP-07 login", 1, 1, 1, 1, 1, 1,
     "lobby+table", "one session shared lobby<->table; guest migrates"),
    ("multi_hand_solo", "Multi-hand solo 1-5 hands + REBET/2xREBET",
     1, 1, 1, 1, 1, 1, "table",
     "invite mode: redeemed invite; real: dealer node gate"),
    ("speed_auto", "Speed: pre-decisions, auto-decisions, autopilot, "
     "honest timeout, DEAL NOW", 1, 1, 1, 1, 1, 1, "table",
     "with seat / solo session"),
    ("infinite", "Infinite shared hand (unlimited players)",
     1, 1, 1, 1, 1, 1, "table",
     "invite mode: redeemed invite; real: dealer node gate"),
    ("tiers_variants", "Limit tiers 21/210/2100/21000 + variants "
     "classic/speed/infinite/salon", 1, 1, 1, 1, 1, 1, "lobby+table",
     "dealer sets tier/variant; lobby cards show both"),
    ("side_bets_v11", "Side bets: any pair, hot 3, bust it, dealer "
     "pair + published RTP", 1, 1, 1, 1, 1, 1, "table", "with seat"),
    ("stats_history", "Live stats HUD + 200-round history + replay",
     1, 1, 1, 1, 1, 1, "table", "open to viewers"),
    ("pf_drawer", "Provably-fair drawer + editable client seed",
     1, 1, 1, 1, 1, 1, "table", "seed is public in transcript"),
    ("autoplay", "Solo autoplay with mandatory caps",
     1, 1, 1, 1, 1, 1, "table",
     "caps mandatory; responsible limits still apply"),
    ("responsible", "Responsible play: limits, reality check, "
     "time-out/self-exclusion", 1, 1, 1, 1, 1, 1, "table",
     "increase delayed 24h; exits never gated"),
    ("vip_rakeback", "VIP/XP levels + rakeback + promo pool ledger",
     1, 1, 1, 1, 1, 1, "table",
     "dealer-funded pool; claims pay only while pool covers"),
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
        "version": VERSION, "release": RELEASE_VERSION, "beta": False,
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
    "dealer_node_pass", "real_sats", "table_npub", "genesis", "ts",
    "variant", "tier", "min_bet", "max_bet")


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
        if len(label) not in (16, 56) or not all(
                ch in "abcdefghijklmnopqrstuvwxyz234567" for ch in label):
            raise ValueError("onion address is not a valid v2/v3 onion")
    elif ".." in host or len(host) > 253 or not all(
            ch.isalnum() or ch in ".-" for ch in host):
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
    if not isinstance(tid, str) or not 3 <= len(tid.strip()) <= 80 or \
            not all(ch.isalnum() or ch in "._-" for ch in tid.strip()):
        raise ValueError("table_id must be 3-80 chars of [A-Za-z0-9._-]")
    game_id = str(body.get("game_id") or "blackjack").strip().lower()
    if not 2 <= len(game_id) <= 32 or not game_id[0].isalnum() or \
            not all(ch.isalnum() or ch == "-" for ch in game_id):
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
    variant = str(body.get("variant") or "classic").strip().lower()
    if variant not in TABLE_VARIANTS:
        raise ValueError(f"variant must be one of {list(TABLE_VARIANTS)}")
    tier = _registry_int(body, "tier", 1, 1000000, 21)
    if tier not in TABLE_TIERS:
        raise ValueError(f"tier must be one of {sorted(TABLE_TIERS)}")
    min_bet = _registry_int(body, "min_bet", 1, 100000000,
                            TABLE_TIERS[tier][0])
    max_bet = _registry_int(body, "max_bet", 1, 1000000000,
                            TABLE_TIERS[tier][1])
    if max_bet < min_bet:
        raise ValueError("max_bet cannot be below min_bet")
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
        "variant": variant, "tier": tier,
        "min_bet": min_bet, "max_bet": max_bet,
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
    candidates = [payload]
    for drop in (("game_id",), ("variant", "tier", "min_bet", "max_bet"),
                 ("game_id", "variant", "tier", "min_bet", "max_bet")):
        candidates.append({k: v for k, v in payload.items()
                           if k not in drop})
    if canonical_json(signed) not in [canonical_json(cand)
                                      for cand in candidates]:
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
        "genesis, game_id, variant, tier, min_bet, max_bet) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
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
        "genesis=excluded.genesis, game_id=excluded.game_id, "
        "variant=excluded.variant, tier=excluded.tier, "
        "min_bet=excluded.min_bet, max_bet=excluded.max_bet",
        (payload["table_id"], payload["name"], payload["url"],
         payload["access"], payload["game_name"], payload["block_height"],
         payload["seats_taken"], payload["seats_total"], payload["phase"],
         payload["version"], int(payload["dealer_node_pass"]),
         int(payload["real_sats"]), payload["table_npub"], payload["ts"],
         now, now + REGISTRY_TTL_SECONDS, int(verified),
         int(payload["genesis"]), payload["game_id"],
         payload["variant"], payload["tier"], payload["min_bet"],
         payload["max_bet"]))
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
        "version": VERSION, "release": RELEASE_VERSION, "beta": False,
        "dealer_node_pass": node["dealer_runs_core_and_lnd_locally"],
        "real_sats": node["real_sats_allowed"],
        "table_npub": table_npub(),
        "genesis": genesis,
        "ts": int(time.time()),
        "variant": table_config(c)["variant"],
        "tier": table_config(c)["tier"],
        "min_bet": table_config(c)["min_bet"],
        "max_bet": table_config(c)["max_bet"],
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
            "variant": row.get("variant") or "classic",
            "tier": row.get("tier") or 21,
            "min_bet": row.get("min_bet") or 21,
            "max_bet": row.get("max_bet") or 21000,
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
        "version": VERSION, "release": RELEASE_VERSION, "beta": False, "dealer_node_pass": True,
        "real_sats": True, "table_npub": None,
        "variant": "classic", "tier": 21, "min_bet": 21,
        "max_bet": 21000,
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
        "version": VERSION, "release": RELEASE_VERSION, "beta": False,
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
            print("registry announce skipped (set PUBLIC_TABLE_URL)", flush=True)
            return {"listed": True, "announced": False, "error": str(e)}
        body = dict(payload, signature=sign_announce(payload))
        registry_announce(c, body, ip="self", _self=True)
        c.commit()
    results = {}
    for base in REGISTRY_URLS:
        try:
            _require_secure_endpoint(base, "registry")
            req = urllib.request.Request(
                _registry_endpoint(base),
                data=json.dumps(body).encode(), method="POST",
                headers={"Content-Type": "application/json",
                         "User-Agent": "21sats-blackjack/9"})
            with urllib.request.urlopen(req, timeout=10) as r:
                results[base] = r.status
        except Exception as e:
            results[base] = str(e)[:160]
            print("registry announce failed", flush=True)
    return {"listed": True, "announced": True, "registries": results}


def start_registry_heartbeat():
    if not ANNOUNCE_TO_REGISTRY:
        return None

    def _loop():
        while True:
            try:
                announce_once()
            except Exception as e:
                print("registry heartbeat failed", flush=True)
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
        _log.warning("loop4: swallowed exception in cashier_config", exc_info=True)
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
    _require_secure_endpoint(LNBITS_URL, "LNbits cashier")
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
    if isinstance(amount, int) and not isinstance(amount, bool):
        check_deposit_allowed(c, player, amount)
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
    _require_secure_endpoint(url, "outbound JSON endpoint")
    try:
        opener = (urllib.request.urlopen
                  if _is_local_host(urlparse(url).hostname or "")
                  else _safe_urlopen)
        with opener(req, timeout=timeout) as resp:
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
        self._spend_lock = threading.Lock()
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
        # B1 fix (overnight audit): close the TOCTOU double-spend window.
        # Hold the spend lock for the whole verify+mark operation, and mark
        # each secret spent BEFORE its signature check so two concurrent
        # melts presenting the same proof can never both pass the spent-check.
        # On any failure the secrets claimed by THIS call are rolled back so
        # a rejected request cannot lock proofs forever.
        claimed = []
        try:
            with self._spend_lock:
                for p in inputs:
                    if p["secret"] in self.spent:
                        raise ValueError("proof already spent")
                    self.spent.add(p["secret"])
                    claimed.append(p["secret"])
                for p in inputs:
                    y = cashu_hash_to_curve(p["secret"].encode())
                    expected = _point_hex(nostr_lib._mul(y, self.secret_keys[p["amount"]]))
                    if expected != p["C"]:
                        raise ValueError("invalid proof signature")
        except Exception:
            for s in claimed:
                self.spent.discard(s)
            raise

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
            q = self.melt_quotes.get(path.rsplit("/", 1)[1])
            if q is None:
                raise ValueError("unknown melt quote")
            return {"quote": path.rsplit("/", 1)[1], "amount": q["amount"],
                    "fee_reserve": self.FEE_RESERVE, "state": q["state"]}
        if path == "/v1/melt/bolt11" and method == "POST":
            q = self.melt_quotes.get(body.get("quote"))
            if q is None:
                raise ValueError("unknown melt quote")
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
    _require_at_rest_key()
    parsed = cashu_parse_token(token)
    if parsed["mint"] not in _cashu_accepted_mints():
        raise ValueError(f"mint not accepted at this table: {parsed['mint']}")
    proofs = parsed["proofs"]
    total = sum(p["amount"] for p in proofs)
    check_deposit_allowed(c, player, total)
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
                   encrypt_at_rest(json.dumps(change_proofs)), token_hash))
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
    # Exits are never gated (require_real_sats docstring): players must
    # always be able to leave with their sats, even if the operator
    # disabled new real-sats action with ALLOW_REAL_SATS=0.
    _require_at_rest_key()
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
              (encrypt_at_rest(token), wid))
    return {"status": "issued", "withdrawal_id": wid, "amount": amount,
            "token": token, "mint": mint_url,
            "note": "Bearer ecash - whoever holds this token holds the sats. Save it now; re-fetch via GET /api/cashu/withdraw/<id>.",
            "balances": balances(c, player)}


def cashu_withdrawal(c, wid, player=GUEST):
    row = c.execute("SELECT * FROM cashu_withdrawals WHERE id=?", (wid,)).fetchone()
    if not row or row["player"] != player:
        raise ValueError("unknown Cashu withdrawal")
    return {"withdrawal_id": row["id"], "status": row["status"],
            "amount": row["amount"], "mint": row["mint"],
            "token": decrypt_at_rest(row["token"])}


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
    _require_secure_endpoint(FEDIMINT_GATEWAY_URL, "Fedimint gateway")
    return _http_json(method, FEDIMINT_GATEWAY_URL + path, body, headers)


def fedimint_deposit_create(c, amount, player=GUEST):
    if not (FEDIMINT_GATEWAY_URL or FEDIMINT_MOCK):
        raise ValueError("Fedimint rail is disabled (set FEDIMINT_GATEWAY_URL)")
    require_real_sats()
    if isinstance(amount, int) and not isinstance(amount, bool):
        check_deposit_allowed(c, player, amount)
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
    """The table's own Nostr keypair - never a player's.

    Clear-text storage fix (CodeQL, 2026-12-19): a generated secret is
    NEVER written to disk by this server. Persistence is the
    operator's explicit choice: TABLE_NOSTR_SECRET env (secret store)
    or a pre-existing operator-managed DATA_DIR/nostr_table_key.json
    (read-only here). With neither, identity is ephemeral per process
    and honestly rotates on restart."""
    global _TABLE_KEY
    if _TABLE_KEY:
        return _TABLE_KEY
    env_secret = os.environ.get("TABLE_NOSTR_SECRET", "").strip()
    if env_secret:
        if len(env_secret) != 64 or any(
                ch not in "0123456789abcdef" for ch in env_secret.lower()):
            raise ValueError("TABLE_NOSTR_SECRET must be 64 hex characters")
        _TABLE_KEY = env_secret.lower()
        return _TABLE_KEY
    path = DATA_DIR / "nostr_table_key.json"
    try:
        candidate = str(json.loads(path.read_text())["secret"]).lower()
        if len(candidate) != 64 or any(
                ch not in "0123456789abcdef" for ch in candidate):
            raise ValueError("table key file is not 64 hex")
        _TABLE_KEY = candidate
    except Exception:
        _TABLE_KEY = secrets.token_hex(32)  # memory only, never persisted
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
                print("nostr publish ok", flush=True)
            except Exception as e:
                print("nostr publish failed", flush=True)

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
                print("nostr publish ok", flush=True)
            except Exception as e:
                print("nostr publish failed", flush=True)

    threading.Thread(target=_publish, daemon=True).start()
    return True


def _cookie(handler, name):
    raw = handler.headers.get("Cookie", "") or ""
    for part in raw.split(";"):
        k, sep, v = part.strip().partition("=")
        if sep and k == name:
            return v.strip()
    return ""


def _auth_cookie(handler, name, value, max_age):
    # HttpOnly + Secure always (CodeQL cookie/clear-text storage,
    # 2026-12-19): browser JS never reads or persists auth tokens,
    # and the cookie is never sent over plain HTTP (localhost is a
    # secure context; LAN play uses HTTPS/funnel or header tokens).
    # Name/value are allowlist-validated so no CR/LF or ';' can split
    # the response header (CodeQL response splitting).
    if name not in ("hgx_session", "hgx_guest"):
        raise ValueError("unknown auth cookie")
    value = str(value or "")
    if value and not all(ch.isalnum() or ch in "-_" for ch in value):
        raise ValueError("auth cookie value not header-safe")
    # Quote-encode as a second, CodeQL-recognised sanitiser so no
    # CR/LF/';' can ever reach the Set-Cookie header sink (#18/#19).
    value = quote(value, safe="-._~")
    max_age = max(0, min(int(max_age), 366 * 24 * 3600))
    return (f"{name}={value}; Path=/; HttpOnly; Secure; "
            f"SameSite=Lax; Max-Age={max_age}")


def current_player(handler, c):
    token = handler.headers.get("X-Session-Token", "") or \
        _cookie(handler, "hgx_session")
    if token:
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        row = c.execute(
            "SELECT pubkey FROM sessions WHERE token_hash=? AND expires>?",
            (token_hash, int(time.time())),
        ).fetchone()
        if row:
            return row["pubkey"]
    nip98 = nostr_lib.verify_nip98(
        handler.headers.get("Authorization", ""),
        handler.headers.get("X-Original-URL", "") or
        ("https://" + handler.headers.get("Host", "") + handler.path),
        handler.command)
    if nip98:
        return nip98
    guest_player = _guest_player_for_token(
        c, handler.headers.get("X-Guest-Token", "") or
        _cookie(handler, "hgx_guest"))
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
# v12 NOSTR release: relay layer, all-signer login, profiles/follows,
# registry over relays, badges/standings/proof events, DM invites,
# table chat on Nostr, zaps/nutzaps (honest gates), compliance matrix.
# Doctrine: no nsec ever touches the server for players (signers only);
# table key stays dealer-local; relay down -> offline queue + local play.
# --------------------------------------------------------------------------
_RELAY_POOL = None
_NIP46_PENDING = {}

def relay_pool():
    global _RELAY_POOL
    if _RELAY_POOL is None or _RELAY_POOL.relays != NOSTR_RELAYS:
        _RELAY_POOL = nostr_lib.RelayPool(NOSTR_RELAYS)
    return _RELAY_POOL

def _queue_event(c, event, reason=""):
    queue = json.loads(kv_get(c, "nostr_queue", "[]"))
    if event["id"] not in [q["event"]["id"] for q in queue]:
        queue.append({"event": event, "queued_ts": int(time.time()),
                      "tries": 0, "reason": reason[:120]})
    kv_set(c, "nostr_queue", json.dumps(queue[-200:]))
    return len(queue)

def publish_event(c, event, queue_on_fail=True):
    """Publish via relay pool; queue offline when no relay accepts."""
    if not NOSTR_RELAYS:
        n = _queue_event(c, event, "no relays configured") if queue_on_fail else 0
        return {"published": False, "queued": bool(queue_on_fail),
                "queue_len": n, "event_id": event["id"],
                "note": "no relays configured; queued locally"}
    results = relay_pool().publish(event)
    ok = any(r.get("ok") for r in results.values())
    n = 0
    if not ok and queue_on_fail:
        n = _queue_event(c, event, "all relays refused/unreachable")
    return {"published": ok, "queued": not ok and queue_on_fail,
            "queue_len": n, "event_id": event["id"], "relays": results,
            "nevent": nostr_lib.nevent_encode(
                event["id"], NOSTR_RELAYS, event["pubkey"], event["kind"])}

def flush_nostr_queue(c):
    queue = json.loads(kv_get(c, "nostr_queue", "[]"))
    remaining, sent = [], 0
    for item in queue:
        if NOSTR_RELAYS and any(r.get("ok") for r in
                                relay_pool().publish(item["event"]).values()):
            sent += 1
        else:
            item["tries"] = item.get("tries", 0) + 1
            if item["tries"] < 50:
                remaining.append(item)
    kv_set(c, "nostr_queue", json.dumps(remaining))
    return {"sent": sent, "remaining": len(remaining)}

def _resolve_pubkey(value):
    value = (value or "").strip()
    if _is_pubkey(value):
        return value
    if value.startswith("npub1"):
        return nostr_lib.npub_decode(value)
    if value.startswith("nprofile1"):
        return nostr_lib.entity_decode(value)["pubkey"]
    raise ValueError("expected hex pubkey, npub or nprofile")

def _relay_info(relay):
    """NIP-11 relay info document (best effort, cached in-process)."""
    cache = getattr(_relay_info, "_cache", {})
    if relay in cache and time.time() - cache[relay][0] < 600:
        return cache[relay][1]
    info = {"url": relay, "reachable": False}
    try:
        http = relay.replace("wss://", "https://").replace("ws://", "http://")
        req = urllib.request.Request(http, headers={"Accept": "application/nostr+json"})
        with _safe_urlopen(req, timeout=4) as resp:
            doc = json.loads(resp.read().decode())
        info.update({"reachable": True, "name": doc.get("name"),
                     "software": doc.get("software"),
                     "version": doc.get("version"),
                     "supported_nips": doc.get("supported_nips", [])})
    except Exception as e:
        info["error"] = str(e)[:120]
    cache[relay] = (time.time(), info)
    _relay_info._cache = cache
    return info

NIP_MATRIX = [
    (1, "Basic protocol", "implemented", [0, 1, 3]),
    (2, "Follow list", "implemented", [3]),
    (5, "DNS identifiers", "read/display", [0]),
    (7, "Browser signer", "implemented", [22242]),
    (9, "Deletion", "accept signed", [5]),
    (10, "Threads", "implemented via comments", [1]),
    (11, "Relay info", "implemented", []),
    (17, "Private DMs", "implemented (DM invites)", [14, 10050]),
    (18, "Reposts", "implemented", [6]),
    (19, "Bech32 entities", "implemented", []),
    (21, "nostr: URIs", "implemented (deep links)", []),
    (22, "Comments", "implemented", [1111]),
    (24, "Extra profile fields", "implemented", [0]),
    (25, "Reactions", "implemented", [7]),
    (28, "Public chat", "unrecommended upstream - not built", [40]),
    (29, "Relay groups", "planned (relay support unverified)", [9]),
    (38, "User status / presence", "implemented", [30315]),
    (40, "Expiration", "implemented", [30078]),
    (42, "Relay authentication", "implemented (client)", [22242]),
    (44, "Encrypted payloads v2", "implemented (stdlib)", []),
    (45, "Counting", "implemented (client)", []),
    (46, "Remote signing bunker", "implemented", [24133]),
    (47, "Wallet Connect", "honest gate: needs wallet + liquidity", [23194]),
    (51, "Lists", "implemented (signed submit)", [10000, 30000]),
    (53, "Live activities + chat", "implemented", [30311, 1311]),
    (55, "Android signer", "implemented (intent + callback)", []),
    (57, "Lightning zaps", "implemented request; settlement gated", [9734, 9735]),
    (58, "Badges", "implemented", [30009, 8]),
    (59, "Gift wrap", "implemented", [13, 1059]),
    (60, "Cashu wallet", "planned", [17375]),
    (61, "Nutzaps", "implemented; mint liquidity gated", [9321, 10019]),
    (65, "Relay list metadata", "implemented (outbox read)", [10002]),
    (75, "Zap goals", "planned", [9041]),
    (78, "App-specific data", "implemented", [30078]),
    (89, "App handlers", "implemented", [31990]),
    (98, "HTTP auth", "implemented", [27235]),
]

def nostr_compliance(c):
    queue = json.loads(kv_get(c, "nostr_queue", "[]"))
    return {
        "version": VERSION, "release": RELEASE_VERSION, "beta": False, "brand": "HGX Arcade",
        "publisher": "HGX Engineering",
        "table_npub": table_npub(),
        "signers": ["nip07", "nip46-bunker", "nip55-android",
                    "readonly-npub", "guest"],
        "relays": [_relay_info(r) for r in NOSTR_RELAYS],
        "relay_health": relay_pool().health,
        "offline_queue_len": len(queue),
        "event_schema": {"tag": ["hgx", "arcade/1"], "schema": 1,
                         "parser_policy": "ignore unknown fields, accept N and N-1"},
        "nips": [{"nip": n, "title": t, "status": s, "kinds": k}
                 for n, t, s, k in NIP_MATRIX],
        "honest_gates": {
            "zaps": "recipient lud16/LNURL zap support + Lightning "
                    "liquidity (dealer LND channels); never faked",
            "nutzaps": "Cashu mint liquidity for redemption",
            "nwc": "player wallet connection + liquidity",
            "dm_invites": "recipient kind-10050 DM relays; copyable "
                          "invite link fallback always returned",
            "public_relays": "may filter; dealer relay is canonical, "
                             "proof stays in local hash chains",
        },
        "privacy": "no player nsec touches server; presence/flex opt-in; "
                   "DMs gift-wrapped; table key dealer-local",
    }

def nostr_profile(c, value, refresh=False):
    pubkey = _resolve_pubkey(value)
    cache_key = f"nostr_profile:{pubkey}"
    cached = kv_get(c, cache_key)
    if cached and not refresh:
        data = json.loads(cached)
        if time.time() - data.get("fetched_ts", 0) < 900:
            return data
    profile = {"pubkey": pubkey, "npub": nostr_lib.npub_encode(pubkey),
               "name": "", "found": False,
               "note": "no kind-0 found on configured relays"}
    follows, relays_meta, dm_relays = [], {}, []
    if NOSTR_RELAYS:
        events = relay_pool().query(
            {"authors": [pubkey], "kinds": [0, 3, 10002, 10050], "limit": 20})
        for ev in events:
            if ev["kind"] == 0 and not profile["found"]:
                profile = {**nostr_lib.parse_profile(ev), "found": True}
            elif ev["kind"] == 3 and not follows:
                follows = nostr_lib.parse_follows(ev)
            elif ev["kind"] == 10002 and not relays_meta:
                relays_meta = nostr_lib.parse_relay_list(ev)
            elif ev["kind"] == 10050 and not dm_relays:
                dm_relays = [t[1] for t in ev["tags"] if len(t) > 1 and t[0] == "relay"]
    profile.update({"follows": follows[:500], "follows_count": len(follows),
                    "relay_list": relays_meta, "dm_relays": dm_relays,
                    "nprofile": nostr_lib.nprofile_encode(pubkey, NOSTR_RELAYS),
                    "fetched_ts": int(time.time())})
    kv_set(c, cache_key, json.dumps(profile))
    return profile

def _make_session(c, pubkey, signer_type, guest_token=""):
    ensure_player(c, pubkey)
    token = secrets.token_urlsafe(32)
    c.execute("INSERT INTO sessions (token_hash, pubkey, expires) VALUES (?,?,?)",
              (hashlib.sha256(token.encode()).hexdigest(), pubkey,
               int(time.time()) + 30 * 24 * 3600))
    kv_set(c, "session_signer:" + hashlib.sha256(token.encode()).hexdigest(),
           signer_type)
    migrated = migrate_guest_to_nostr(c, guest_token, pubkey) \
        if signer_type != "readonly" else None
    return {"session_token": token, "pubkey": pubkey,
            "npub": nostr_lib.npub_encode(pubkey), "signer": signer_type,
            "readonly": signer_type == "readonly",
            "balances": balances(c, pubkey), "migrated_guest": migrated,
            "display_name": _display_name(c, pubkey)}

def nostr_readonly_login(c, value):
    pubkey = _resolve_pubkey(value)
    result = _make_session(c, pubkey, "readonly")
    result["note"] = ("read-only npub: spectate/profile only; "
                      "no play-money or real-money moves")
    return result

def session_signer(handler, c):
    token = handler.headers.get("X-Session-Token", "") or \
        _cookie(handler, "hgx_session")
    if not token:
        return None
    return kv_get(c, "session_signer:" +
                  hashlib.sha256(token.encode()).hexdigest())

def nip46_start(c, uri, guest_token=""):
    parsed = nostr_lib.parse_bunker_uri(uri)
    if parsed["type"] != "bunker":
        raise ValueError("paste a bunker:// URI from your signer app")
    remote = _resolve_pubkey(parsed["remote_pubkey"])
    relays = parsed["relays"] or NOSTR_RELAYS
    if not relays:
        raise ValueError("bunker URI carries no relay and none configured")
    client_secret = secrets.token_hex(32)
    pending_id = secrets.token_hex(12)
    challenge = nostr_challenge(c)["challenge"]
    _NIP46_PENDING[pending_id] = {"status": "connecting", "ts": time.time()}

    def _run():
        try:
            pool = nostr_lib.RelayPool(relays)
            connect_ev, rpc_id = nostr_lib.nip46_request(
                client_secret, remote, "connect",
                [remote, parsed.get("secret", "")])
            pool.publish(connect_ev)
            deadline = time.time() + 90
            user_pubkey = None
            while time.time() < deadline and not user_pubkey:
                events = pool.query({"kinds": [24133],
                                     "authors": [remote], "limit": 10},
                                    timeout=6)
                for ev in events:
                    try:
                        resp = nostr_lib.nip46_decrypt_response(client_secret, ev)
                    except Exception:
                        continue
                    if resp.get("id") == rpc_id and not resp.get("error"):
                        user_pubkey = remote
                        break
                    if resp.get("result") == "auth_url":
                        _NIP46_PENDING[pending_id] = {
                            "status": "auth_url", "url": resp.get("error", "")}
                if not user_pubkey:
                    time.sleep(2)
            if not user_pubkey:
                _NIP46_PENDING[pending_id] = {"status": "timeout",
                    "error": "bunker did not answer in 90s; approve in signer app"}
                return
            # ask signer to sign the login challenge (kind 22242)
            unsigned = {"kind": 22242, "content": challenge, "tags": [],
                        "created_at": int(time.time())}
            sign_ev, sign_id = nostr_lib.nip46_request(
                client_secret, remote, "sign_event", [json.dumps(unsigned)])
            pool.publish(sign_ev)
            deadline = time.time() + 90
            while time.time() < deadline:
                events = pool.query({"kinds": [24133],
                                     "authors": [remote], "limit": 10},
                                    timeout=6)
                for ev in events:
                    try:
                        resp = nostr_lib.nip46_decrypt_response(client_secret, ev)
                    except Exception:
                        continue
                    if resp.get("id") == sign_id and resp.get("result"):
                        signed = json.loads(resp["result"])
                        with LOCK, db() as conn:
                            result = nostr_login(conn, signed, guest_token)
                            conn.commit()
                        result["signer"] = "nip46"
                        _NIP46_PENDING[pending_id] = {"status": "done",
                                                      "result": result}
                        return
                time.sleep(2)
            _NIP46_PENDING[pending_id] = {"status": "timeout",
                "error": "signer did not sign the login challenge in 90s"}
        except Exception as e:
            _NIP46_PENDING[pending_id] = {"status": "error",
                                          "error": str(e)[:200]}

    threading.Thread(target=_run, daemon=True).start()
    return {"pending_id": pending_id, "status": "connecting",
            "note": "approve the connection + sign request in your signer app, then poll status"}

def nip46_status(pending_id):
    pending = _NIP46_PENDING.get(pending_id)
    if not pending:
        raise ValueError("unknown or expired NIP-46 login")
    return pending

def nip55_intent(c, callback=""):
    challenge = nostr_challenge(c)["challenge"]
    uri = nostr_lib.nip55_intent_uri(22242, challenge, callback=callback)
    return {"intent_uri": uri, "challenge": challenge,
            "note": "open on Android with Amber-style signer, then POST signed event to /api/nostr/login"}

BADGE_DEFS = [
    ("first_blackjack", "First Blackjack", "Hit a natural 21 at HGX Arcade"),
    ("hands_21", "21 Hands", "Play 21 hands at HGX Arcade"),
    ("hands_100", "Century", "Play 100 hands at HGX Arcade"),
    ("streak_5", "On Fire", "Win 5 in a row at HGX Arcade"),
    ("big_win", "Big Win", "Net +1,000 sats in one hand"),
    ("tipper", "Tipper", "Tip a player at HGX Arcade"),
    ("genesis_regular", "Genesis Regular", "Play at the Genesis Table"),
]

def nostr_badges(c, player=GUEST):
    ach = achievements(c, player) if _is_pubkey(player) else None
    unlocked = {a["id"] for a in ach["achievements"] if a["unlocked"]} if ach else set()
    if ach and ach["stats"]["hands"] >= 1:
        unlocked.add("genesis_regular")
    dealer = nostr_lib.pubkey_from_secret(table_secret())
    return {"dealer_npub": nostr_lib.npub_encode(dealer),
            "badges": [{"id": bid, "name": name, "description": desc,
                        "unlocked": bid in unlocked,
                        "coord": f"30009:{dealer}:{bid}",
                        "naddr": nostr_lib.naddr_encode(30009, dealer, bid, NOSTR_RELAYS)}
                       for bid, name, desc in BADGE_DEFS]}

def publish_badges(c, player=GUEST):
    """Publish badge definitions + awards for unlocked achievements."""
    if not _is_pubkey(player):
        raise ValueError("badges need a Nostr identity (npub), not guest")
    view = nostr_badges(c, player)
    published = []
    for badge in view["badges"]:
        definition = nostr_lib.badge_definition_event(
            table_secret(), badge["id"], badge["name"], badge["description"])
        published.append({"badge": badge["id"], "kind": 30009,
                          **publish_event(c, definition)})
        if badge["unlocked"]:
            award = nostr_lib.badge_award_event(table_secret(), badge["id"], player)
            published.append({"badge": badge["id"], "kind": 8,
                              **publish_event(c, award)})
    return {"badges": view["badges"], "published": published}

def publish_standings_event(c, window="week", currency="play"):
    data = standings(c, window, currency)
    rows = [{"player": r.get("player"), "npub": r.get("npub"),
             "points": r.get("points"), "net": r.get("net"),
             "wins": r.get("wins")} for r in data.get("standings", [])[:50]]
    event = nostr_lib.standings_event(table_secret(), "blackjack", window, rows)
    return {"window": window, "rows": len(rows), **publish_event(c, event)}

def publish_proof_event(c):
    proof = {"chains": proof_summary(c).get("chains"),
             "block_height": fetch_block_tip().get("height"),
             "round": GAME.get("name"), "version": VERSION}
    event = nostr_lib.proof_event(table_secret(), str(GAME.get("name", "round")), proof)
    return {"proof": proof, **publish_event(c, event)}

def nostr_dm_invite(c, to_value, invite_code="", message=""):
    recipient = _resolve_pubkey(to_value)
    profile = nostr_profile(c, recipient)
    join_url = (PUBLIC_TABLE_URL or "") + "/blackjack"
    text = message or (f"You are invited to 21 Sats Blackjack at HGX Arcade. "
                       f"Join: {join_url}" +
                       (f" Invite code: {invite_code}" if invite_code else ""))
    wrap = nostr_lib.giftwrap_dm(table_secret(), recipient, text)
    result = publish_event(c, wrap)
    return {"to_npub": nostr_lib.npub_encode(recipient),
            "dm_relays_known": profile.get("dm_relays", []),
            "fallback_join_url": join_url, "invite_code": invite_code,
            **result,
            "note": "gift-wrapped NIP-17/59 DM; if recipient published no "
                    "kind-10050 DM relays it may land nowhere - share the "
                    "fallback link too"}

def nostr_chat_publish(c, text, name=""):
    live = nostr_lib.live_table_event(
        table_secret(), "genesis-table", TABLE_NAME + " - 21 Sats Blackjack",
        (PUBLIC_TABLE_URL or "") + "/blackjack")
    coord = f"30311:{live['pubkey']}:hgx-arcade:table:genesis-table"
    chat_ev = nostr_lib.live_chat_event(table_secret(), coord, text, name)
    return {"live_event_id": live["id"], "coord": coord,
            **publish_event(c, chat_ev)}

def nostr_registry_publish(c):
    payload = {"table_id": "genesis-table", "name": TABLE_NAME,
               "game": "blackjack", "join_url": (PUBLIC_TABLE_URL or "") + "/blackjack",
               "lobby_url": (PUBLIC_TABLE_URL or "") + "/",
               "table_npub": table_npub(), "version": VERSION, "release": RELEASE_VERSION, "beta": False,
               "tiers": [21, 210, 2100, 21000],
               "variants": list(TABLE_VARIANTS), "genesis": GENESIS_TABLE}
    events = [
        nostr_lib.registry_table_event(table_secret(), "genesis-table", payload),
        nostr_lib.game_catalog_event(table_secret(), "blackjack",
            {"name": "21 Sats Blackjack", "join_url": payload["join_url"],
             "rails": ["Lightning", "Cashu", "Fedimint"],
             "identity": "NIP-07/46/55", "proof": "SHA-256"}),
        nostr_lib.handler_event(table_secret(), PUBLIC_TABLE_URL or ""),
        nostr_lib.live_table_event(table_secret(), "genesis-table",
            TABLE_NAME + " - 21 Sats Blackjack", payload["join_url"]),
    ]
    if CASHU_MINT_URL:
        events.append(nostr_lib.mint_recommendation_event(
            table_secret(), CASHU_MINT_URL))
    return {"published": [{"kind": ev["kind"], **publish_event(c, ev)}
                          for ev in events]}

def nostr_registry_discover(c):
    found = []
    if NOSTR_RELAYS:
        events = relay_pool().query(
            {"kinds": [30078], "limit": 50})
        now = int(time.time())
        for ev in events:
            tags = {t[0]: t[1] for t in ev["tags"] if len(t) > 1}
            if ["hgx", "arcade/1"] not in ev["tags"]:
                continue
            if tags.get("expiration") and int(tags["expiration"]) < now:
                continue
            try:
                payload = json.loads(ev["content"])
            except Exception:
                continue
            found.append({"d": tags.get("d"), "author_npub":
                          nostr_lib.npub_encode(ev["pubkey"]),
                          "created_at": ev["created_at"], "payload": payload})
    return {"discovered": found, "relays": NOSTR_RELAYS,
            "note": "signature-verified kind-30078 announcements; "
                    "Genesis pinned by canonical npub+onion in lobby"}

def nostr_zap(c, to_value, amount_sats, lud16="", comment="", player=GUEST):
    recipient = _resolve_pubkey(to_value)
    amount = int(amount_sats or 0)
    if not 1 <= amount <= MAX_TIP:
        raise ValueError(f"zap amount 1..{MAX_TIP} sats")
    if not lud16:
        profile = nostr_profile(c, recipient)
        lud16 = profile.get("lud16", "")
    request = nostr_lib.zap_request_event(
        table_secret(), recipient, amount * 1000, NOSTR_RELAYS, comment=comment)
    if not lud16 or "@" not in lud16:
        return {"zap_request_event_id": request["id"], "settled": False,
                "gate": "recipient has no lud16 Lightning address on relays; "
                        "zap cannot settle - use tip/nutzap instead"}
    name, domain = lud16.split("@", 1)
    if not name or len(name) > 64 or not all(
            ch.isalnum() or ch in "._%+-" for ch in name) or not _valid_domain(domain):
        return {"zap_request_event_id": request["id"], "settled": False, "gate": "invalid Lightning address"}
    try:
        with _safe_urlopen(
                f"https://{domain}/.well-known/lnurlp/{quote(name, safe='')}", timeout=6) as resp:
            lnurl = json.loads(resp.read().decode())
    except Exception as e:
        return {"zap_request_event_id": request["id"], "settled": False,
                "gate": f"LNURL lookup failed: {str(e)[:120]}"}
    if not lnurl.get("allowsNostr"):
        return {"zap_request_event_id": request["id"], "settled": False,
                "gate": "recipient LNURL server does not allow Nostr zaps"}
    callback = lnurl.get("callback", "")
    sep = "&" if "?" in callback else "?"
    url = (f"{callback}{sep}amount={amount*1000}&nostr=" +
           urllib.request.quote(json.dumps(request)))
    try:
        with _safe_urlopen(url, timeout=8) as resp:
            invoice = json.loads(resp.read().decode())
    except Exception as e:
        return {"zap_request_event_id": request["id"], "settled": False,
                "gate": f"zap invoice fetch failed: {str(e)[:120]}"}
    bolt11 = invoice.get("pr", "")
    return {"zap_request_event_id": request["id"], "settled": False,
            "invoice": bolt11, "amount_sats": amount,
            "gate": "pay this invoice from a Lightning wallet; settlement "
                    "needs Lightning liquidity - receipt kind-9735 is "
                    "published by recipient LNURL server, never faked here"}

def nostr_nutzap(c, to_value, proofs, mint_url="", comment=""):
    recipient = _resolve_pubkey(to_value)
    mint_url = mint_url or CASHU_MINT_URL
    if not proofs or not isinstance(proofs, list):
        return {"settled": False,
                "gate": "nutzap needs Cashu proofs; mint liquidity gates "
                        "redemption - no proofs supplied, nothing sent"}
    if not mint_url:
        return {"settled": False, "gate": "no Cashu mint configured"}
    event = nostr_lib.nutzap_event(table_secret(), recipient, proofs,
                                   mint_url, comment)
    return {"mint": mint_url, **publish_event(c, event),
            "note": "kind-9321 nutzap published; recipient redeems at mint"}

def nostr_submit_signed(c, event, allowed_kinds=(3, 5, 6, 7, 1111, 30315,
                                                   30078, 10000, 30000)):
    if not isinstance(event, dict) or event.get("kind") not in allowed_kinds:
        raise ValueError(f"signed event kind must be one of {allowed_kinds}")
    if not nostr_lib.verify_event(event):
        raise ValueError("invalid Nostr signature")
    return publish_event(c, event)

def nostr_presence(c, event):
    return nostr_submit_signed(c, event, allowed_kinds=(30315,))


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
        _act = action if re.fullmatch(r"[a-z0-9_]{1,40}", str(action)) else "other"
        print(json.dumps({"ts": int(time.time()),
                          "event": "dealer_action",
                          "action": _act}), flush=True)
    try:
        c.execute("INSERT INTO audit_log (ts, actor, action, detail) "
                  "VALUES (?,?,?,?)",
                  (int(time.time()), _AUDIT_ACTOR, action, str(detail)[:200]))
    except Exception:
        _log.warning("loop4: swallowed exception in audit", exc_info=True)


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
            _log.warning("loop4: swallowed exception in achievements", exc_info=True)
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
                _log.warning("loop4: swallowed exception in daily_challenge", exc_info=True)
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
            _log.warning("loop4: swallowed exception in fee_estimate", exc_info=True)
    _FEE_CACHE.update({"at": time.time(), "value": result})
    return result


def metrics(c):
    def count(sql):
        try:
            return c.execute(sql).fetchone()[0]
        except Exception:
            return 0
    return {"version": VERSION, "release": RELEASE_VERSION, "beta": False, "api_version": API_VERSION,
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
    {"version": 13, "name": "iPhone + iPad + website",
     "notes": "PNG icons/splash, install coach, safe-area, one-thumb iPhone table, iPad split layout, offline shell v2, session handoff, NIP-46-first iOS identity, Web Push/badging/wake lock, design-matched website, Capacitor shell + docs/IOS.md"},
    {"version": 12, "name": "NOSTR release",
     "notes": "relay layer + NIP-44, all-signer login NIP-07/46/55/read-only, profiles/follows, registry over relays, badges/standings/proof events, gift-wrapped DM invites, NIP-53 live table chat, zaps/nutzaps honest gates, /api/nostr compliance matrix"},
    {"version": 11, "name": "Tier-1 table pack",
     "notes": "multi-hand solo 1-5 + REBET/2xREBET, speed "
              "pre-decisions/autopilot/honest timeout/DEAL NOW, "
              "infinite shared hand, limit tiers + variants, any "
              "pair/hot 3/bust it/dealer pair with published RTP, "
              "live stats + 200-round history/replay, provably-fair "
              "drawer + client seed, solo autoplay with caps, "
              "responsible-play suite, VIP/XP + rakeback + promo pool"},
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

# --------------------------------------------------------------------------
# v11 Tier-1 (HGX Arcade): patterns from the best blackjack platforms,
# Bitcoin-mapped. No copied assets/text/branding - mechanics only.
# Everything below works in ALL settings: anyone/invite (invited),
# guest/NIP-07, play/real (honest gates), local/world. Sats only.
# --------------------------------------------------------------------------

_TURN_SECONDS = {"classic": 60, "speed": 15, "infinite": 60, "salon": 120}


def table_config(c):
    """Dealer-set limit tier + variant (kv). Tier = minimum bet preset;
    maximum is 1000x the tier, so the default tier 21 keeps the classic
    21-21,000 sats limits exactly."""
    try:
        cfg = json.loads(kv_get(c, "v11:table_config", "") or "{}")
    except Exception:
        cfg = {}
    tier = cfg.get("tier") if cfg.get("tier") in TABLE_TIERS else 21
    variant = cfg.get("variant") if cfg.get("variant") in TABLE_VARIANTS \
        else "classic"
    lo, hi = TABLE_TIERS[tier]
    return {"tier": tier, "variant": variant, "min_bet": lo,
            "max_bet": hi, "tiers": sorted(TABLE_TIERS),
            "variants": list(TABLE_VARIANTS),
            "turn_seconds": _TURN_SECONDS[variant],
            "updated_ts": cfg.get("updated_ts")}


def set_table_config(c, tier=None, variant=None):
    cfg = table_config(c)
    if tier is not None:
        if tier not in TABLE_TIERS:
            raise ValueError(f"tier must be one of {sorted(TABLE_TIERS)}")
        cfg["tier"] = tier
    if variant is not None:
        if variant not in TABLE_VARIANTS:
            raise ValueError(f"variant must be one of {list(TABLE_VARIANTS)}")
        cfg["variant"] = variant
    kv_set(c, "v11:table_config", json.dumps(
        {"tier": cfg["tier"], "variant": cfg["variant"],
         "updated_ts": int(time.time())}))
    audit(c, "table_config", f"tier={cfg['tier']} variant={cfg['variant']}")
    return {"ok": True, "table_config": table_config(c),
            "note": "Applies to new bets immediately; a round in play "
                    "finishes under the bets already escrowed."}


def turn_seconds(c):
    try:
        return table_config(c)["turn_seconds"]
    except Exception:
        return 60


# ---- v11 side-bet pack -----------------------------------------------------
SIDE_BET_LABELS = {"pairs": "perfect pairs", "twentyone3": "21+3",
                   "any_pair": "any pair", "hot_3": "hot 3",
                   "bust_it": "bust it", "dealer_pair": "dealer pair"}
SIDE_BET_KEYS = tuple(SIDE_BET_LABELS)


def normalize_side_bets(side_bets, side_pairs=0, side_21_3=0):
    """Merge legacy stakes + v11 dict into one validated stakes dict."""
    stakes = {k: 0 for k in SIDE_BET_KEYS}
    stakes["pairs"] = _validate_side(side_pairs, "perfect pairs")
    stakes["twentyone3"] = _validate_side(side_21_3, "21+3")
    if side_bets:
        if not isinstance(side_bets, dict):
            raise ValueError("side_bets must be an object")
        for key, amount in side_bets.items():
            if key not in SIDE_BET_KEYS:
                raise ValueError(f"unknown side bet {key!r} - one of "
                                 f"{list(SIDE_BET_KEYS)}")
            stakes[key] = _validate_side(amount, SIDE_BET_LABELS[key])
    return stakes


def any_pair(player_cards, dealer_cards):
    """Your first two OR the dealer's first two form a rank pair."""
    if player_cards[0]["rank"] == player_cards[1]["rank"] or \
            dealer_cards[0]["rank"] == dealer_cards[1]["rank"]:
        return "any pair", (11, 2)
    return None, 0


def dealer_pair(dealer_cards):
    if dealer_cards[0]["rank"] == dealer_cards[1]["rank"]:
        return "dealer pair", (23, 2)
    return None, 0


def hot_three(cards):
    """Player two + dealer upcard, ace counts 1, faces 10. Pays on a
    total of 19/20/21 (suited 21 and three 7s pay more)."""
    def val(card):
        return 1 if card["rank"] == "A" else min(10, _rank_num(card["rank"]))
    if all(c["rank"] == "7" for c in cards):
        return "three 7s", (100, 1)
    total = sum(val(c) for c in cards)
    if total == 21 and len({c["suit"] for c in cards}) == 1:
        return "suited 21", (25, 1)
    if total == 21:
        return "21", (5, 1)
    if total == 20:
        return "20", (2, 1)
    if total == 19:
        return "19", (1, 1)
    return None, 0


_BUST_IT_ODDS = {3: (3, 2), 4: (3, 1), 5: (6, 1), 6: (12, 1),
                 7: (20, 1), 8: (40, 1)}


def bust_it(dealer_cards):
    """Dealer busts; pays more the more cards the bust takes. Void
    (refunded) when the dealer never plays out a hand."""
    if len(dealer_cards) < 3:
        return "void", 0
    if hand_value(dealer_cards)["total"] <= 21:
        return None, 0
    n = min(len(dealer_cards), 8)
    return f"dealer busts with {len(dealer_cards)} cards", _BUST_IT_ODDS[n]


_ODDS_CACHE = {}


def _exact_rtp(n_cards, evaluate):
    """Exact RTP over a fresh 6-deck shoe: enumerate ordered card types
    (rank+suit) weighted by remaining copies. evaluate(cards)->odds."""
    from itertools import product as _product
    suits = [s for s, _ in SUITS]
    red = {s: r for s, r in SUITS}
    types = [(rank, suit) for suit in suits for rank in RANKS]
    total_w = 0.0
    rtp_w = 0.0
    for combo in _product(range(52), repeat=n_cards):
        w = 1.0
        seen = {}
        for idx in combo:
            k = seen.get(idx, 0)
            w *= (6 - k)
            seen[idx] = k + 1
        cards = [{"rank": types[i][0], "suit": types[i][1],
                  "red": red[types[i][1]]} for i in combo]
        odds = evaluate(cards)
        total_w += w
        if odds:
            rtp_w += w * (1 + odds[0] / odds[1])
    return rtp_w / total_w


def _bust_it_rtp():
    """Infinite-deck dealer recursion (S17), unconditional two-card
    start, conditional on the dealer playing out (voids refunded)."""
    from functools import lru_cache

    @lru_cache(maxsize=None)
    def dist(total, soft, n):
        if total > 21:
            return ((("bust", n), 1.0),)
        if total >= 17:
            return (((total, n), 1.0),)
        out = {}
        for v, p in [(11, 1/13), (2, 1/13), (3, 1/13), (4, 1/13),
                     (5, 1/13), (6, 1/13), (7, 1/13), (8, 1/13),
                     (9, 1/13), (10, 4/13)]:
            nt, ns = total + v, soft or v == 11
            if nt > 21 and ns:
                nt, ns = nt - 10, False
            for k, pr in dist(nt, ns, n + 1):
                out[k] = out.get(k, 0) + p * pr
        return tuple(out.items())

    values = [(11, 1/13)] + [(v, 1/13) for v in range(2, 10)] + [(10, 4/13)]
    rtp = 0.0
    bust_p = 0.0
    for v1, p1 in values:
        for v2, p2 in values:
            t, soft = v1 + v2, (v1 == 11 or v2 == 11)
            if t > 21:
                t, soft = t - 10, True
            for (outcome, n), pr in dist(t, soft, 2):
                if outcome == "bust":
                    bust_p += p1 * p2 * pr
                    num, den = _BUST_IT_ODDS[min(n, 8)]
                    rtp += p1 * p2 * pr * (1 + num / den)
    return rtp, bust_p


def side_bet_odds():
    """Published paytables + RTP/edge for every side bet. Math is
    computed, not asserted: exact fresh-6-deck enumeration where the
    bet is decided by dealt cards; infinite-deck recursion for bust it
    (void refunds excluded, stated). Payouts floor to whole sats, which
    shaves a fraction of a sat of RTP at small stakes - stated too."""
    if _ODDS_CACHE:
        return _ODDS_CACHE["odds"]
    # Pair bets: exact counts in a fresh 6-deck shoe. Given the first
    # card, 23 of the remaining 311 match its rank (5 same suit,
    # 6 same colour, 12 mixed).
    pp = (5 * 26 + 6 * 13 + 12 * 7) / 311
    dp = (23 / 311) * (1 + 23 / 2)
    # Any pair: exact rank enumeration (13^4 ordered, weighted by the
    # 24 copies of each rank in 6 decks).
    from itertools import product as _product
    _tot = _win = 0.0
    for _ranks in _product(range(13), repeat=4):
        _w = 1.0
        _seen = {}
        for _r in _ranks:
            _k = _seen.get(_r, 0)
            _w *= (24 - _k)
            _seen[_r] = _k + 1
        _tot += _w
        if _ranks[0] == _ranks[1] or _ranks[2] == _ranks[3]:
            _win += _w
    anyp = (_win / _tot) * (1 + 11 / 2)
    t3 = _exact_rtp(3, lambda cs: twentyone_plus_three(cs)[1])
    hot = _exact_rtp(3, lambda cs: hot_three(cs)[1])
    bust_rtp, bust_p = _bust_it_rtp()

    def entry(key, pays, rtp, method, when):
        return {"id": key, "name": SIDE_BET_LABELS[key], "pays": pays,
                "rtp": round(rtp, 4), "house_edge": round(1 - rtp, 4),
                "method": method, "settles": when,
                "min_bet": MIN_SIDE_BET, "max_bet": MAX_SIDE_BET}

    exact = "exact enumeration, fresh 6-deck shoe"
    odds = {
        "version": VERSION, "release": RELEASE_VERSION, "beta": False,
        "side_bets": [
            entry("pairs", "mixed 6:1, coloured 12:1, perfect 25:1",
                  pp, exact, "at the deal"),
            entry("twentyone3",
                  "flush 5:1, straight 10:1, trips 30:1, "
                  "straight flush 40:1, suited trips 100:1",
                  t3, exact, "at the deal"),
            entry("any_pair", "your pair or dealer's pair 11:2",
                  anyp, exact, "round end (hole card public)"),
            entry("hot_3",
                  "19 pays 1:1, 20 pays 2:1, 21 pays 5:1, "
                  "suited 21 pays 25:1, three 7s pay 100:1 (ace=1)",
                  hot, exact, "at the deal"),
            entry("bust_it",
                  "dealer busts: 3 cards 3:2, 4 cards 3:1, 5 cards 6:1, "
                  "6 cards 12:1, 7 cards 20:1, 8+ cards 40:1; "
                  "void/refunded if dealer does not play out",
                  bust_rtp,
                  "infinite-deck dealer recursion (S17), conditional "
                  f"on dealer playing out; P(dealer bust)={bust_p:.4f}",
                  "round end"),
            entry("dealer_pair", "dealer's first two pair 23:2",
                  dp, exact, "round end (hole card public)"),
        ],
        "main_game": {
            "blackjack_pays": "3:2 (never 6:5)",
            "dealer": "stands on all 17s",
            "note": "Basic-strategy house edge is roughly 0.5%; your "
                    "decisions move it. Side bets are entertainment "
                    "with the edges published above - no bet here is "
                    "presented as +EV.",
        },
        "rounding": "Payouts floor to whole sats (stake + floored "
                    "profit); at minimum stakes that costs a fraction "
                    "of a sat versus the exact RTP.",
    }
    _ODDS_CACHE["odds"] = odds
    return odds


# ---- per-player v11 state (kv JSON) ----------------------------------------
def _v11_key(player):
    return "v11:player:" + str(player)


def v11_player(c, player):
    try:
        state = json.loads(kv_get(c, _v11_key(player), "") or "{}")
        if not isinstance(state, dict):
            state = {}
    except Exception:
        state = {}
    state.setdefault("client_seed", None)
    state.setdefault("auto", {"autopilot": False, "auto_hit_below": None,
                              "auto_stand_at": None,
                              "auto_insurance": None})
    state.setdefault("pre_decisions", [])
    state.setdefault("limits", {})
    state.setdefault("pending_limits", {})
    state.setdefault("timeout_until", 0)
    state.setdefault("self_excluded_until", 0)
    state.setdefault("session_started_ts", int(time.time()))
    state.setdefault("reality_interval_min", 60)
    state.setdefault("reality_last_ack_ts", state["session_started_ts"])
    state.setdefault("xp_milli", 0)
    state.setdefault("wagered_total", 0)
    state.setdefault("rakeback_milli", {"play": 0, "real": 0})
    state.setdefault("rakeback_claimed", {"play": 0, "real": 0})
    state.setdefault("pending_bonus", {"play": 0, "real": 0})
    state.setdefault("last_rakeback_claim_ts", 0)
    # Apply due limit increases (24h delay served).
    now = int(time.time())
    changed = False
    for key, pend in list(state["pending_limits"].items()):
        if pend.get("effective_ts", 0) <= now:
            if pend.get("value") is None:
                state["limits"].pop(key, None)
            else:
                state["limits"][key] = pend["value"]
            del state["pending_limits"][key]
            changed = True
    if changed:
        v11_save(c, player, state)
    return state


def v11_save(c, player, state):
    kv_set(c, _v11_key(player), json.dumps(state))


def set_client_seed(c, seed, player=GUEST):
    if not isinstance(seed, str) or not (1 <= len(seed.strip()) <= 128) \
            or not all(ch.isprintable() for ch in seed):
        raise ValueError("client seed must be 1 to 128 printable "
                         "characters (it becomes public in the entropy "
                         "transcript)")
    seed = seed.strip()
    state = v11_player(c, player)
    state["client_seed"] = seed
    v11_save(c, player, state)
    contributed = False
    if not SHOE.finalized and GAME["phase"] in ("betting", "done"):
        SHOE.add_client_seed(player, _short_label(player, c), seed)
        save_game(c)
        contributed = True
    return {"ok": True, "client_seed": seed,
            "client_seed_hash": sha256_hex(seed),
            "contributed_to_current_shoe": contributed,
            "note": "Your seed feeds the shuffle entropy automatically "
                    "every shoe you sit in (mixed with the committed "
                    "server seed + Bitcoin block hash). It is public "
                    "in the entropy transcript - never put a secret "
                    "in it."}


def proof_drawer(c, player=GUEST):
    state = v11_player(c, player)
    row = c.execute(
        "SELECT * FROM hands WHERE player=? ORDER BY id DESC LIMIT 1",
        (player,)).fetchone()
    last = _hand_view(row) if row else None
    return {
        "version": VERSION, "release": RELEASE_VERSION, "beta": False,
        "shoe": SHOE.public(),
        "your_client_seed": state.get("client_seed"),
        "your_client_seed_hash": sha256_hex(state["client_seed"])
        if state.get("client_seed") else None,
        "round": game_view(),
        "nonce": GAME.get("round_slug"),
        "last_hand": last,
        "verify": {
            "chains": "/api/proof/verify-chain",
            "deck": "POST /api/proof/verify with the revealed "
                    "server_seed + shoe_id at reshuffle",
            "algorithm": proof_summary(c, recent=0)["algorithm"],
        },
        "note": "Commitment is published before entropy exists; your "
                "client seed + the block hash are mixed in at the "
                "deal; seed and full deck reveal at reshuffle.",
    }


# ---- responsible play -------------------------------------------------------
_LIMIT_KEYS = tuple(f"{kind}_{window}" for kind in
                    ("deposit", "loss", "wager")
                    for window in ("day", "week", "month"))
_WINDOW_SECONDS = {"day": 86400, "week": 7 * 86400, "month": 30 * 86400}
_DEPOSIT_REASONS = ("Lightning deposit", "Cashu deposit (melted)",
                    "Fedimint deposit (gateway)")


def _usage(c, player, currency, kind, window):
    since = int(time.time()) - _WINDOW_SECONDS[window]
    if kind == "deposit":
        marks = ",".join("?" * len(_DEPOSIT_REASONS))
        row = c.execute(
            f"SELECT COALESCE(SUM(delta),0) FROM ledger WHERE player=? "
            f"AND currency=? AND ts>=? AND reason IN ({marks})",
            (player, currency, since, *_DEPOSIT_REASONS)).fetchone()
        return int(row[0])
    if kind == "wager":
        row = c.execute(
            "SELECT COALESCE(SUM(bet),0) FROM hands WHERE player=? "
            "AND currency=? AND ts>=?", (player, currency, since)).fetchone()
        return int(row[0])
    row = c.execute(
        "SELECT COALESCE(SUM(net),0) FROM hands WHERE player=? "
        "AND currency=? AND ts>=?", (player, currency, since)).fetchone()
    return max(0, -int(row[0]))  # net loss in window


def _blocked_until(state):
    return max(state.get("timeout_until", 0),
               state.get("self_excluded_until", 0))


def check_bet_allowed(c, player, currency, amount):
    """Timeout/self-exclusion + wager/loss limits. Called on every new
    escrow path (seat, solo, multi-hand, rail, infinite, autoplay)."""
    state = v11_player(c, player)
    until = _blocked_until(state)
    if until > int(time.time()):
        kind = "self-exclusion" if state.get("self_excluded_until", 0) \
            >= state.get("timeout_until", 0) else "time-out"
        raise ValueError(
            f"responsible play: your {kind} runs until "
            f"{iso_ts(until)} - betting and deposits are paused; "
            "viewing, proof and withdrawals stay open")
    check_wager_limit(c, player, currency, amount, state=state)


def check_wager_limit(c, player, currency, amount, state=None):
    state = state or v11_player(c, player)
    for window in ("day", "week", "month"):
        limit = state["limits"].get(f"wager_{window}")
        if limit is not None and \
                _usage(c, player, currency, "wager", window) + amount > limit:
            raise ValueError(
                f"responsible play: {window} wager limit {limit} sats "
                f"reached for {currency} sats")
        limit = state["limits"].get(f"loss_{window}")
        if limit is not None and \
                _usage(c, player, currency, "loss", window) >= limit:
            raise ValueError(
                f"responsible play: {window} loss limit {limit} sats "
                f"reached for {currency} sats")


def check_deposit_allowed(c, player, amount):
    state = v11_player(c, player)
    until = _blocked_until(state)
    if until > int(time.time()):
        raise ValueError(
            f"responsible play: deposits are paused until "
            f"{iso_ts(until)} (time-out/self-exclusion); withdrawals "
            "stay open")
    for window in ("day", "week", "month"):
        limit = state["limits"].get(f"deposit_{window}")
        if limit is not None and \
                _usage(c, player, "real", "deposit", window) + amount > limit:
            raise ValueError(
                f"responsible play: {window} deposit limit {limit} "
                "sats would be exceeded")


def set_responsible_limits(c, limits, player=GUEST):
    """Decrease (or first set) applies instantly; increase or removal
    waits 24h. limits: {deposit_day: sats|null, ...} partial update."""
    if not isinstance(limits, dict) or not limits:
        raise ValueError("limits object required, e.g. "
                         "{\"loss_day\": 21000}")
    state = v11_player(c, player)
    now = int(time.time())
    applied, pending = {}, {}
    for key, value in limits.items():
        if key not in _LIMIT_KEYS:
            raise ValueError(f"unknown limit {key!r} - one of "
                             f"{list(_LIMIT_KEYS)}")
        if value is not None and (not isinstance(value, int)
                                  or isinstance(value, bool)
                                  or value < 0):
            raise ValueError(f"{key} must be null or a non-negative "
                             "integer (sats)")
        current = state["limits"].get(key)
        is_increase = current is not None and \
            (value is None or value > current)
        if is_increase:
            state["pending_limits"][key] = {
                "value": value, "effective_ts": now + 86400}
            pending[key] = state["pending_limits"][key]
        else:
            state["pending_limits"].pop(key, None)
            if value is None:
                state["limits"].pop(key, None)
            else:
                state["limits"][key] = value
            applied[key] = value
    v11_save(c, player, state)
    return {"ok": True, "applied_now": applied,
            "pending_24h": pending,
            "dashboard": responsible_dashboard(c, player)}


def set_timeout(c, hours=None, days=None, player=GUEST):
    state = v11_player(c, player)
    now = int(time.time())
    if days is not None:
        if not isinstance(days, (int, float)) or isinstance(days, bool) \
                or not (1 <= days <= 3650):
            raise ValueError("self-exclusion days must be 1 to 3650")
        until = now + int(days * 86400)
        if until <= state.get("self_excluded_until", 0):
            raise ValueError("self-exclusion can only be extended, "
                             "never shortened")
        state["self_excluded_until"] = until
        kind = "self-exclusion"
    elif hours is not None:
        if not isinstance(hours, (int, float)) or isinstance(hours, bool) \
                or not (0 < hours <= 24 * 30):
            raise ValueError("time-out hours must be up to 720")
        until = now + int(hours * 3600)
        if until <= state.get("timeout_until", 0):
            raise ValueError("time-out can only be extended, "
                             "never shortened")
        state["timeout_until"] = until
        kind = "time-out"
    else:
        raise ValueError("give hours (time-out) or days (self-exclusion)")
    v11_save(c, player, state)
    return {"ok": True, "kind": kind, "until_ts": until,
            "until": iso_ts(until),
            "note": "Betting and deposits pause; viewing, proof and "
                    "withdrawals stay open. It cannot be shortened."}


def responsible_dashboard(c, player=GUEST):
    state = v11_player(c, player)
    now = int(time.time())
    usage = {kind: {window: {cur: _usage(c, player, cur, kind, window)
                             for cur in ("play", "real")}
                    for window in ("day", "week", "month")}
             for kind in ("deposit", "loss", "wager")}
    session_net = {}
    for cur in ("play", "real"):
        row = c.execute(
            "SELECT COALESCE(SUM(net),0), COUNT(*) FROM hands "
            "WHERE player=? AND currency=? AND ts>=?",
            (player, cur, state["session_started_ts"])).fetchone()
        session_net[cur] = {"net": int(row[0]), "hands": int(row[1])}
    interval = max(1, int(state.get("reality_interval_min") or 60)) * 60
    reality_due = now - state.get("reality_last_ack_ts", now) >= interval
    return {
        "limits": state["limits"],
        "pending_limits": state["pending_limits"],
        "limit_keys": list(_LIMIT_KEYS),
        "usage": usage,
        "windows": "rolling 24h / 7d / 30d, per currency, sats",
        "session": {"started_ts": state["session_started_ts"],
                    "elapsed_s": now - state["session_started_ts"],
                    "net": session_net},
        "reality_check": {
            "interval_min": state.get("reality_interval_min", 60),
            "due": reality_due,
            "elapsed_s": now - state["session_started_ts"],
            "net": session_net,
            "message": "Reality check: you have been playing "
                       f"{(now - state['session_started_ts']) // 60} "
                       "minutes this session. Net: "
                       f"{session_net['play']['net']:+d} play sats, "
                       f"{session_net['real']['net']:+d} real sats."},
        "timeout_until": state.get("timeout_until", 0) or None,
        "self_excluded_until": state.get("self_excluded_until", 0) or None,
        "blocked": _blocked_until(state) > now,
    }


def reality_ack(c, player=GUEST, interval_min=None):
    state = v11_player(c, player)
    if interval_min is not None:
        if not isinstance(interval_min, int) or \
                isinstance(interval_min, bool) or \
                not (1 <= interval_min <= 24 * 60):
            raise ValueError("reality interval must be 1 to 1440 minutes")
        state["reality_interval_min"] = interval_min
    state["reality_last_ack_ts"] = int(time.time())
    v11_save(c, player, state)
    return {"ok": True, "dashboard": responsible_dashboard(c, player)}


def session_reset(c, player=GUEST):
    state = v11_player(c, player)
    now = int(time.time())
    state["session_started_ts"] = now
    state["reality_last_ack_ts"] = now
    v11_save(c, player, state)
    return {"ok": True, "dashboard": responsible_dashboard(c, player)}


# ---- VIP / XP / rakeback / promo pool ---------------------------------------
_VIP_LEVELS = [(0, "Railbird"), (10, "Regular"), (50, "Sharp"),
               (150, "High Roller"), (400, "Whale Watcher"),
               (1000, "Salon Guest"), (2500, "Salon Regular"),
               (6000, "Private Table"), (15000, "Genesis Circle"),
               (40000, "House Legend")]
_THEORETICAL_EDGE = 0.005  # basic-strategy main-game edge, stated


def vip_level(xp):
    level = 0
    for i, (threshold, _title) in enumerate(_VIP_LEVELS):
        if xp >= threshold:
            level = i
    return level


def rakeback_rate(level):
    """Share of theoretical edge returned: 5% at level 0, +2% per
    level, capped at 25%."""
    return min(0.25, 0.05 + 0.02 * level)


def _promo_pool(c):
    try:
        pool = json.loads(kv_get(c, "v11:promo_pool", "") or "{}")
    except Exception:
        pool = {}
    pool.setdefault("play", 0)
    pool.setdefault("real", 0)
    pool.setdefault("ledger", [])
    return pool


def _promo_entry(c, pool, kind, currency, amount, player_label_text):
    prev = pool["ledger"][-1]["entry_hash"] if pool["ledger"] \
        else GENESIS_HASH
    entry = {"id": len(pool["ledger"]) + 1, "ts": int(time.time()),
             "kind": kind, "currency": currency, "amount": amount,
             "player": player_label_text,
             "pool_after": pool[currency], "prev_hash": prev}
    entry["entry_hash"] = canonical_hash(entry)
    pool["ledger"].append(entry)
    kv_set(c, "v11:promo_pool", json.dumps(pool))
    return entry


def promo_fund(c, amount, currency="play"):
    """Dealer funds the transparent promo pool. Play sats are created
    as play (labelled); real sats are an earmark of the dealer's own
    cashier wallet - the node gate must pass, and claims only pay
    while the pool covers them. No fake money either way."""
    if currency not in ("play", "real"):
        raise ValueError("currency must be play or real")
    if not isinstance(amount, int) or isinstance(amount, bool) \
            or not (1 <= amount <= 21000000):
        raise ValueError("promo fund amount must be 1 to 21,000,000 sats")
    if currency == "real":
        require_real_sats()
    pool = _promo_pool(c)
    pool[currency] += amount
    entry = _promo_entry(c, pool, "fund", currency, amount, "dealer")
    audit(c, "promo_fund", f"{amount} {currency}")
    return {"ok": True, "pool": {"play": pool["play"],
                                 "real": pool["real"]},
            "entry": entry}


def v11_accrue(c, player, currency, wagered):
    """XP is edge-weighted: XP = wagered x theoretical edge (0.5%),
    tracked in milli-XP. Rakeback accrues in milli-sats at the
    player's level rate on the same theoretical edge."""
    if wagered <= 0:
        return
    state = v11_player(c, player)
    old_level = vip_level(state["xp_milli"] / 1000)
    state["xp_milli"] += int(wagered * _THEORETICAL_EDGE * 1000)
    state["wagered_total"] += wagered
    new_level = vip_level(state["xp_milli"] / 1000)
    rate = rakeback_rate(new_level)
    state["rakeback_milli"][currency] = \
        state["rakeback_milli"].get(currency, 0) + \
        int(wagered * _THEORETICAL_EDGE * rate * 1000)
    if new_level > old_level:
        bonus = 21 * new_level
        state["pending_bonus"][currency] = \
            state["pending_bonus"].get(currency, 0) + bonus
    v11_save(c, player, state)


def vip_view(c, player=GUEST):
    state = v11_player(c, player)
    xp = state["xp_milli"] / 1000
    level = vip_level(xp)
    nxt = _VIP_LEVELS[level + 1] if level + 1 < len(_VIP_LEVELS) else None
    pool = _promo_pool(c)
    now = int(time.time())
    next_claim = state.get("last_rakeback_claim_ts", 0) + 1800 \
        if state.get("last_rakeback_claim_ts") else 0
    return {
        "xp": xp, "level": level, "title": _VIP_LEVELS[level][1],
        "next_level": ({"level": level + 1, "title": nxt[1],
                        "xp_needed": nxt[0]} if nxt else None),
        "levels": [{"level": i, "title": t, "xp": x,
                    "rakeback_rate": rakeback_rate(i)}
                   for i, (x, t) in enumerate(_VIP_LEVELS)],
        "wagered_total": state["wagered_total"],
        "theoretical_edge": _THEORETICAL_EDGE,
        "rakeback_rate": rakeback_rate(level),
        "rakeback_accrued_sats": {cur: state["rakeback_milli"].get(cur, 0) / 1000
                                  for cur in ("play", "real")},
        "rakeback_claimable_sats": {cur: state["rakeback_milli"].get(cur, 0) // 1000
                                    for cur in ("play", "real")},
        "rakeback_claimed_total": state["rakeback_claimed"],
        "pending_level_bonus": state["pending_bonus"],
        "next_claim_ts": next_claim if next_claim > now else None,
        "claim_cooldown_s": 1800,
        "promo_pool": {"play": pool["play"], "real": pool["real"],
                       "ledger": pool["ledger"][-20:],
                       "note": "Dealer-funded, hash-chained. Claims pay "
                               "only while the pool covers them."},
    }


def vip_claim(c, currency="play", player=GUEST):
    if currency not in ("play", "real"):
        raise ValueError("currency must be play or real")
    if currency == "real":
        require_real_sats()
    state = v11_player(c, player)
    now = int(time.time())
    last = state.get("last_rakeback_claim_ts", 0)
    if last and now - last < 1800:
        raise ValueError(f"rakeback claim cooldown: next claim at "
                         f"{iso_ts(last + 1800)}")
    rakeback = state["rakeback_milli"].get(currency, 0) // 1000
    bonus = state["pending_bonus"].get(currency, 0)
    total = rakeback + bonus
    if total < 1:
        raise ValueError("nothing claimable yet - rakeback accrues "
                         "as you wager")
    pool = _promo_pool(c)
    if pool[currency] < total:
        raise ValueError(
            f"promo pool holds {pool[currency]} {currency} sats, "
            f"claim needs {total} - the dealer must fund the pool; "
            "your accrual is kept, not lost")
    pool[currency] -= total
    _promo_entry(c, pool, "rakeback_claim", currency, total,
                 _short_label(player, c))
    adjust(c, currency, total,
           f"VIP rakeback + level bonus claim ({rakeback} + {bonus})",
           player=player)
    state["rakeback_milli"][currency] -= rakeback * 1000
    state["rakeback_claimed"][currency] = \
        state["rakeback_claimed"].get(currency, 0) + rakeback
    state["pending_bonus"][currency] = 0
    state["last_rakeback_claim_ts"] = now
    v11_save(c, player, state)
    return {"ok": True, "claimed": total, "rakeback": rakeback,
            "level_bonus": bonus, "currency": currency,
            "balances": balances(c, player), "vip": vip_view(c, player)}


# ---- speed: pre-decisions, auto-decisions, autopilot, honest timeout -------
_AUTO_RUNNING = [False]
_PRE_ACTIONS = ("hit", "stand", "double", "split", "surrender",
                "insurance", "no_insurance")


def set_auto_settings(c, settings, player=GUEST):
    if not isinstance(settings, dict):
        raise ValueError("auto settings object required")
    state = v11_player(c, player)
    auto = dict(state["auto"])
    if "autopilot" in settings:
        if not isinstance(settings["autopilot"], bool):
            raise ValueError("autopilot must be true or false")
        auto["autopilot"] = settings["autopilot"]
    for key in ("auto_hit_below", "auto_stand_at"):
        if key in settings:
            value = settings[key]
            if value is not None and (not isinstance(value, int)
                                      or isinstance(value, bool)
                                      or not (4 <= value <= 21)):
                raise ValueError(f"{key} must be null or 4 to 21")
            auto[key] = value
    if "auto_insurance" in settings:
        if settings["auto_insurance"] not in (None, "take", "decline"):
            raise ValueError("auto_insurance must be take, decline or null")
        auto["auto_insurance"] = settings["auto_insurance"]
    state["auto"] = auto
    v11_save(c, player, state)
    return {"ok": True, "auto": auto,
            "note": "Autopilot plays the basic-strategy chart (same "
                    "engine as the hint). Auto-decisions and queued "
                    "pre-decisions fire the moment your turn arrives."}


def queue_pre_decision(c, act, player=GUEST, clear=False):
    state = v11_player(c, player)
    if clear:
        state["pre_decisions"] = []
    else:
        if act not in _PRE_ACTIONS:
            raise ValueError(f"pre-decision must be one of "
                             f"{list(_PRE_ACTIONS)}")
        if len(state["pre_decisions"]) >= 10:
            raise ValueError("pre-decision queue is full (10)")
        state["pre_decisions"].append(
            {"action": act, "round_slug": GAME.get("round_slug"),
             "ts": int(time.time())})
    v11_save(c, player, state)
    return {"ok": True,
            "pre_decisions": [d["action"] for d in state["pre_decisions"]]}


def _autopilot_action(c, seat):
    hand = seat["hands"][seat["active_hand"]]
    hint = strategy_hint([cd["rank"] for cd in hand["cards"]],
                         GAME["dealer"][0]["rank"])
    act = hint["action"]
    total = hand_value(hand["cards"])["total"]
    if act == "double" and (len(hand["cards"]) != 2 or hand["split_aces"]
                            or balances(c, seat["player"])[seat["currency"]]
                            < hand["bet"]):
        act = "stand" if total >= 17 else "hit"
    if act == "split" and (len(hand["cards"]) != 2
                           or hand["cards"][0]["rank"]
                           != hand["cards"][1]["rank"]
                           or balances(c, seat["player"])[seat["currency"]]
                           < hand["bet"]):
        act = "stand" if total >= 17 else "hit"
    if act == "surrender" and (len(hand["cards"]) != 2
                               or hand.get("from_split")
                               or len(seat["hands"]) != 1):
        act = "hit"
    return act


def apply_auto_decisions(c):
    """Fire queued pre-decisions / auto-decisions / autopilot for
    whoever's turn it is, until a human decision is needed. Guarded
    against re-entry (action() calls back here)."""
    if _AUTO_RUNNING[0]:
        return
    _AUTO_RUNNING[0] = True
    try:
        for _ in range(200):
            if GAME["phase"] == "insurance":
                progressed = False
                for seat in list(GAME["seats"]):
                    if seat.get("insurance_decided"):
                        continue
                    state = v11_player(c, seat["player"])
                    act = None
                    queue = state["pre_decisions"]
                    if queue and queue[0]["action"] in ("insurance",
                                                        "no_insurance"):
                        act = queue.pop(0)["action"]
                        state["pre_decisions"] = queue
                        v11_save(c, seat["player"], state)
                    elif state["auto"].get("auto_insurance"):
                        act = "insurance" if \
                            state["auto"]["auto_insurance"] == "take" \
                            else "no_insurance"
                    elif state["auto"].get("autopilot"):
                        act = "no_insurance"  # chart: insurance is -EV
                    if act:
                        try:
                            action(c, act, seat["player"])
                        except ValueError:
                            action(c, "no_insurance", seat["player"])
                        progressed = True
                        break
                if not progressed:
                    return
                continue
            if GAME["phase"] != "player" or not GAME["seats"]:
                return
            seat = GAME["seats"][GAME["active_seat"]]
            if seat.get("done"):
                return
            state = v11_player(c, seat["player"])
            hand = seat["hands"][seat["active_hand"]]
            total = hand_value(hand["cards"])["total"]
            act = None
            queue = state["pre_decisions"]
            # Drop stale insurance entries; consume one queued action.
            while queue and queue[0]["action"] in ("insurance",
                                                   "no_insurance"):
                queue.pop(0)
            if queue:
                act = queue.pop(0)["action"]
                state["pre_decisions"] = queue
                v11_save(c, seat["player"], state)
            elif state["auto"].get("autopilot"):
                act = _autopilot_action(c, seat)
            elif state["auto"].get("auto_stand_at") is not None and \
                    total >= state["auto"]["auto_stand_at"]:
                act = "stand"
            elif state["auto"].get("auto_hit_below") is not None and \
                    total < state["auto"]["auto_hit_below"]:
                act = "hit"
            if not act:
                return
            try:
                action(c, act, seat["player"])
            except ValueError:
                # Illegal queued/auto action: fall back honestly.
                action(c, "stand" if total >= 12 else "hit",
                       seat["player"])
    finally:
        _AUTO_RUNNING[0] = False


def honest_decision(c, force=False):
    """Timeout/disconnect rule, published: stand on 12+, hit on 11 or
    less, decline insurance. Anyone may trigger it once the turn
    deadline passes; the dealer may force it."""
    now = int(time.time())
    deadline = GAME.get("turn_deadline_ts")
    if not force and deadline and now < deadline:
        raise ValueError(f"turn deadline not reached "
                         f"({deadline - now}s left)")
    if GAME["phase"] == "insurance":
        acted = []
        for seat in list(GAME["seats"]):
            if not seat.get("insurance_decided"):
                action(c, "no_insurance", seat["player"])
                acted.append(_short_label(seat["player"], c))
        return {"ok": True, "honest_decision": "decline insurance",
                "players": acted, "phase": GAME["phase"]}
    if GAME["phase"] == "player" and GAME["seats"]:
        seat = GAME["seats"][GAME["active_seat"]]
        hand = seat["hands"][seat["active_hand"]]
        total = hand_value(hand["cards"])["total"]
        act = "stand" if total >= 12 else "hit"
        action(c, act, seat["player"])
        return {"ok": True, "honest_decision": act, "total": total,
                "player": _short_label(seat["player"], c),
                "phase": GAME["phase"]}
    raise ValueError("no decision is pending")


def deal_now(c, player=GUEST, dealer=False):
    """DEAL NOW: skip the betting wait - any seated player (or the
    dealer) starts the round immediately with the seats reserved."""
    if GAME["phase"] in ("player", "insurance"):
        raise ValueError("a round is already in play")
    if GAME["phase"] == "done":
        raise ValueError("round finished - take seats for the next "
                         "round first")
    if not GAME["seats"]:
        raise ValueError("no seats reserved yet")
    if not dealer and _seat_of(player)[1] is None:
        raise ValueError("only a seated player can DEAL NOW")
    _start_round(c)
    return {"ok": True, "phase": GAME["phase"],
            "note": "DEAL NOW - betting wait skipped."}


# ---- infinite shared-hand mode ----------------------------------------------
def _infinite_state(c):
    try:
        state = json.loads(kv_get(c, "v11:infinite", "") or "{}")
        if not isinstance(state, dict):
            state = {}
    except Exception:
        state = {}
    state.setdefault("phase", "betting")
    state.setdefault("dealer", [])
    state.setdefault("shared", [])
    state.setdefault("entries", {})
    state.setdefault("round_slug", None)
    state.setdefault("round_name", None)
    state.setdefault("block_height", None)
    state.setdefault("message", "Infinite: unlimited players, one "
                                 "shared hand, your own decisions.")
    state.setdefault("deadline_ts", None)
    return state


def _infinite_save(c, state):
    kv_set(c, "v11:infinite", json.dumps(state))


def infinite_public(c, player=GUEST):
    state = _infinite_state(c)
    hide = state["phase"] in ("player", "insurance")
    dealer = [{"face_down": True} if hide and i == 1 else card
              for i, card in enumerate(state["dealer"])]
    entries = []
    for who, entry in state["entries"].items():
        hands = []
        for h in entry["hands"]:
            v = hand_value(h["cards"]) if h["cards"] else \
                {"total": 0, "soft": False}
            hands.append({**h, "total": v["total"], "soft": v["soft"]})
        entries.append({
            "player": _short_label(who, c), "you": who == player,
            "bet": entry["bet"], "currency": entry["currency"],
            "hands": hands, "active_hand": entry.get("active_hand", 0),
            "done": bool(entry.get("done")), "net": entry.get("net"),
            "side_bets": entry.get("side_bets") or {},
            "side_results": entry.get("side_results") or {},
            "insurance_decided": bool(entry.get("insurance_decided")),
            "insurance_taken": bool(entry.get("insurance_taken")),
        })
    return {"mode": "infinite", "phase": state["phase"],
            "dealer": dealer,
            "dealer_score": (hand_value([state["dealer"][0]])["total"]
                             if hide and state["dealer"]
                             else hand_value(state["dealer"])["total"]
                             if state["dealer"] else None),
            "shared_hand": state["shared"], "entries": entries,
            "players": len(entries),
            "round_slug": state.get("round_slug"),
            "round_name": state.get("round_name"),
            "block_height": state.get("block_height"),
            "deadline_ts": state.get("deadline_ts"),
            "message": state.get("message"),
            "note": "Unlimited players share one starting hand; each "
                    "bet and each decision is your own, settled "
                    "against the dealer."}


def infinite_bet(c, bet, currency="play", player=GUEST, side_pairs=0,
                 side_21_3=0, side_bets=None):
    require_table_access(c, player, "play infinite")
    if kv_get(c, "maintenance", "0") == "1":
        raise ValueError("table is in maintenance mode")
    _validate_bet(bet, currency, c)
    stakes = normalize_side_bets(side_bets, side_pairs, side_21_3)
    state = _infinite_state(c)
    if state["phase"] == "done":
        state = {"phase": "betting", "dealer": [], "shared": [],
                 "entries": {}, "round_slug": None, "round_name": None,
                 "block_height": None, "deadline_ts": None,
                 "message": "Infinite: betting open."}
    if state["phase"] != "betting":
        raise ValueError("infinite round already dealt - next round "
                         "opens when it settles")
    if player in state["entries"]:
        raise ValueError("you already have an infinite bet this round")
    total = bet + sum(stakes.values())
    check_bet_allowed(c, player, currency, total)
    if balances(c, player)[currency] < total:
        raise ValueError("insufficient balance for bet plus side bets")
    adjust(c, currency, -bet, "infinite bet escrow", player=player)
    for key, stake in stakes.items():
        if stake:
            adjust(c, currency, -stake,
                   f"infinite side bet escrow ({SIDE_BET_LABELS[key]})",
                   player=player)
    state["entries"][player] = {
        "bet": bet, "currency": currency, "initial_bets": [bet],
        "hands": [{"cards": [], "bet": bet, "done": False,
                   "doubled": False, "split_aces": False,
                   "from_split": False, "result": ""}],
        "active_hand": 0, "insurance_bet": bet // 2,
        "insurance_taken": False, "insurance_decided": False,
        "side_bets": stakes, "side_results": {},
        "deferred_side_settled": False,
        "net": -total, "main_net": -bet, "total_bet": total,
        "done": False, "settled": False}
    state["message"] = (f"Infinite: {len(state['entries'])} player(s) "
                        "in. Any entrant may deal.")
    _infinite_save(c, state)
    return infinite_public(c, player)


def infinite_deal(c, player=GUEST, dealer=False):
    state = _infinite_state(c)
    if state["phase"] != "betting" or not state["entries"]:
        raise ValueError("infinite needs bets before the deal")
    if not dealer and player not in state["entries"]:
        raise ValueError("only an entrant (or the dealer) can deal "
                         "the infinite round")
    stamp = current_stamp()
    state["round_slug"] = (stamp["slug"] or "infinite") + "-infinite"
    state["round_name"] = (stamp["name"] or "Infinite") + " · Infinite"
    state["block_height"] = stamp["block_height"]
    state["block_hash"] = stamp["block_hash"]
    if SHOE.finalized and len(SHOE.cards) < CUT_CARD:
        SHOE.reshuffle()
    if not SHOE.finalized:
        for who in state["entries"]:
            seed = v11_player(c, who).get("client_seed")
            if seed:
                SHOE.add_client_seed(who, _short_label(who, c), seed)
        SHOE.finalize(stamp["block_height"], stamp["block_hash"])
        save_game(c)
    SHOE.rounds_played += 1
    shared = [SHOE.draw()]
    dealer_cards = [SHOE.draw()]
    shared.append(SHOE.draw())
    dealer_cards.append(SHOE.draw())
    state["shared"] = shared
    state["dealer"] = dealer_cards
    # Deal-time side bets per entrant, on the shared hand.
    saved_dealer = GAME["dealer"]
    GAME["dealer"] = dealer_cards
    try:
        for entry in state["entries"].values():
            entry["hands"][0]["cards"] = [dict(cd) for cd in shared]
            _settle_side_bets(c, entry)
    finally:
        GAME["dealer"] = saved_dealer
    state["deadline_ts"] = int(time.time()) + turn_seconds(c)
    if dealer_cards[0]["rank"] == "A":
        state["phase"] = "insurance"
        state["message"] = "Infinite: dealer shows an ace - insurance?"
    else:
        state["phase"] = "player"
        state["message"] = "Infinite: shared hand dealt - your move."
        _infinite_resolve_blackjacks(c, state)
    _infinite_save(c, state)
    _infinite_maybe_finish(c, state)
    return infinite_public(c, player)


def _infinite_resolve_blackjacks(c, state):
    dealer_bj = is_blackjack(state["dealer"])
    for who, entry in state["entries"].items():
        if entry.get("settled"):
            continue
        if entry["insurance_taken"]:
            if dealer_bj:
                payout = entry["insurance_bet"] * 3
                adjust(c, entry["currency"], payout,
                       "infinite insurance payout 2:1", player=who)
                entry["net"] += payout
        for hand in entry["hands"]:
            if hand.get("done") or hand.get("from_split"):
                continue
            player_bj = is_blackjack(hand["cards"])
            if not (dealer_bj or player_bj):
                continue
            hand["done"] = True
            if player_bj and dealer_bj:
                adjust(c, entry["currency"], hand["bet"],
                       "infinite push refund", player=who)
                entry["net"] += hand["bet"]
                entry["main_net"] += hand["bet"]
                hand["result"] = "push"
            elif player_bj:
                profit = hand["bet"] * 3 // 2
                adjust(c, entry["currency"], hand["bet"] + profit,
                       "infinite blackjack payout 3:2", player=who)
                entry["net"] += hand["bet"] + profit
                entry["main_net"] += hand["bet"] + profit
                hand["result"] = "BLACKJACK"
            else:
                hand["result"] = "dealer blackjack"
        if all(h.get("done") for h in entry["hands"]):
            entry["done"] = True


def infinite_decide(c, act, player=GUEST):
    state = _infinite_state(c)
    entry = state["entries"].get(player)
    if entry is None:
        raise ValueError("no infinite bet - join the next round")
    if state["phase"] == "insurance":
        if act not in ("insurance", "no_insurance"):
            raise ValueError("insurance decision required")
        if entry["insurance_decided"]:
            raise ValueError("insurance already decided")
        if act == "insurance":
            check_wager_limit(c, player, entry["currency"],
                              entry["insurance_bet"])
            if balances(c, player)[entry["currency"]] < \
                    entry["insurance_bet"]:
                raise ValueError("insufficient balance for insurance")
            adjust(c, entry["currency"], -entry["insurance_bet"],
                   "infinite insurance escrow", player=player)
            entry["insurance_taken"] = True
            entry["net"] -= entry["insurance_bet"]
            entry["total_bet"] += entry["insurance_bet"]
        entry["insurance_decided"] = True
        if all(e["insurance_decided"]
               for e in state["entries"].values()):
            state["phase"] = "player"
            state["deadline_ts"] = int(time.time()) + turn_seconds(c)
            _infinite_resolve_blackjacks(c, state)
        _infinite_save(c, state)
        _infinite_maybe_finish(c, state)
        return infinite_public(c, player)
    if state["phase"] != "player":
        raise ValueError("no infinite hand in play")
    if entry.get("done"):
        raise ValueError("your infinite hand is finished")
    hand = entry["hands"][entry["active_hand"]]
    currency = entry["currency"]

    def next_hand():
        hand["done"] = True
        entry["active_hand"] += 1
        while entry["active_hand"] < len(entry["hands"]):
            h = entry["hands"][entry["active_hand"]]
            if h["split_aces"] or hand_value(h["cards"])["total"] >= 21:
                h["done"] = True
                entry["active_hand"] += 1
            else:
                break
        if entry["active_hand"] >= len(entry["hands"]):
            entry["done"] = True

    if act == "hit":
        if hand["split_aces"]:
            raise ValueError("split aces take one card only")
        hand["cards"].append(SHOE.draw())
        if hand_value(hand["cards"])["total"] >= 21:
            next_hand()
    elif act == "stand":
        next_hand()
    elif act == "surrender":
        if len(hand["cards"]) != 2 or hand.get("from_split") \
                or len(entry["hands"]) != 1:
            raise ValueError("surrender is only as your first action")
        refund = hand["bet"] // 2
        adjust(c, currency, refund, "infinite surrender refund",
               player=player)
        entry["net"] += refund
        entry["main_net"] += refund
        hand["result"] = "surrender"
        next_hand()
    elif act == "double":
        if len(hand["cards"]) != 2 or hand["split_aces"]:
            raise ValueError("double is only on the first two cards")
        check_wager_limit(c, player, currency, hand["bet"])
        if balances(c, player)[currency] < hand["bet"]:
            raise ValueError("insufficient balance to double")
        adjust(c, currency, -hand["bet"], "infinite double escrow",
               player=player)
        entry["net"] -= hand["bet"]
        entry["main_net"] -= hand["bet"]
        entry["total_bet"] += hand["bet"]
        hand["bet"] *= 2
        hand["doubled"] = True
        hand["cards"].append(SHOE.draw())
        next_hand()
    elif act == "split":
        if len(hand["cards"]) != 2 or \
                hand["cards"][0]["rank"] != hand["cards"][1]["rank"]:
            raise ValueError("split requires a pair")
        if len(entry["hands"]) >= 4:
            raise ValueError("maximum 4 hands")
        check_wager_limit(c, player, currency, hand["bet"])
        if balances(c, player)[currency] < hand["bet"]:
            raise ValueError("insufficient balance to split")
        adjust(c, currency, -hand["bet"], "infinite split escrow",
               player=player)
        entry["net"] -= hand["bet"]
        entry["main_net"] -= hand["bet"]
        entry["total_bet"] += hand["bet"]
        second = hand["cards"].pop()
        new_hand = {"cards": [second], "bet": hand["bet"], "done": False,
                    "doubled": False, "split_aces": False,
                    "from_split": True, "result": ""}
        hand["from_split"] = True
        if second["rank"] == "A":
            hand["split_aces"] = True
            new_hand["split_aces"] = True
        entry["hands"].insert(entry["active_hand"] + 1, new_hand)
        hand["cards"].append(SHOE.draw())
        new_hand["cards"].append(SHOE.draw())
        if hand["split_aces"]:
            next_hand()
    else:
        raise ValueError(f"unknown action {act}")
    _infinite_save(c, state)
    save_game(c)  # shoe state
    _infinite_maybe_finish(c, state)
    return infinite_public(c, player)


def _infinite_maybe_finish(c, state):
    if state["phase"] != "player":
        return
    if not all(e.get("done") for e in state["entries"].values()):
        return
    live = [h for e in state["entries"].values() for h in e["hands"]
            if h.get("result") not in ("surrender", "BLACKJACK",
                                       "push", "dealer blackjack")]
    if any(hand_value(h["cards"])["total"] <= 21 for h in live):
        while hand_value(state["dealer"])["total"] < 17:
            state["dealer"].append(SHOE.draw())
    dv = hand_value(state["dealer"])["total"]
    saved_dealer = GAME["dealer"]
    GAME["dealer"] = state["dealer"]
    try:
        for who, entry in state["entries"].items():
            for hand in entry["hands"]:
                if hand.get("result"):
                    continue
                pv = hand_value(hand["cards"])["total"]
                if pv > 21:
                    hand["result"] = "bust"
                elif dv > 21 or pv > dv:
                    adjust(c, entry["currency"], hand["bet"] * 2,
                           "infinite win payout", player=who)
                    entry["net"] += hand["bet"] * 2
                    entry["main_net"] += hand["bet"] * 2
                    hand["result"] = "win"
                elif pv < dv:
                    hand["result"] = "lose"
                else:
                    adjust(c, entry["currency"], hand["bet"],
                           "infinite push refund", player=who)
                    entry["net"] += hand["bet"]
                    entry["main_net"] += hand["bet"]
                    hand["result"] = "push"
            _settle_deferred_side_bets(c, entry)
            _infinite_record(c, state, who, entry)
    finally:
        GAME["dealer"] = saved_dealer
    state["phase"] = "done"
    state["deadline_ts"] = None
    state["message"] = (f"Infinite settled: dealer {dv}. "
                        "Bet again for the next shared hand.")
    _infinite_save(c, state)
    save_game(c)
    publish_round_proof(c)


def _infinite_record(c, state, player, entry):
    if entry.get("settled"):
        return
    entry["settled"] = True
    entry["done"] = True
    detail_obj = {"dealer": state["dealer"], "hands": entry["hands"],
                  "shared_hand": state["shared"],
                  "side_results": entry["side_results"],
                  "message": state.get("message"),
                  "round_name": state.get("round_name"),
                  "block_height": state.get("block_height"),
                  "shoe_id": SHOE.shoe_id,
                  "deck_commitment": SHOE.deck_commitment,
                  "mode": "infinite",
                  "initial_bets": entry.get("initial_bets"),
                  "side_bets": entry.get("side_bets") or {}}
    detail = json.dumps(detail_obj)
    prev_row = c.execute(
        "SELECT hand_hash FROM hands ORDER BY id DESC LIMIT 1").fetchone()
    prev = prev_row["hand_hash"] if prev_row and prev_row["hand_hash"] \
        else GENESIS_HASH
    ts = int(time.time())
    label = player_label(player, c)
    cur = c.execute(
        "INSERT INTO hands (ts, currency, bet, net, detail, player, "
        "player_label, prev_hash, block_height, block_hash, round_name, "
        "round_slug, shoe_id, shoe_commitment, deck_commitment, "
        "backfilled) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,0)",
        (ts, entry["currency"], entry["total_bet"], entry["net"], detail,
         player, label, prev, state.get("block_height"),
         state.get("block_hash"), state.get("round_name"),
         state.get("round_slug"), SHOE.shoe_id, SHOE.commit,
         SHOE.deck_commitment))
    row = {"id": cur.lastrowid, "ts": ts, "player_label": label,
           "currency": entry["currency"], "bet": entry["total_bet"],
           "net": entry["net"], "detail": detail,
           "block_height": state.get("block_height"),
           "block_hash": state.get("block_hash"),
           "round_name": state.get("round_name"),
           "round_slug": state.get("round_slug"),
           "shoe_id": SHOE.shoe_id, "shoe_commitment": SHOE.commit,
           "deck_commitment": SHOE.deck_commitment, "backfilled": 0,
           "prev_hash": prev}
    entry["hand_hash"] = canonical_hash(_hand_canonical(row))
    c.execute("UPDATE hands SET hand_hash=? WHERE id=?",
              (entry["hand_hash"], cur.lastrowid))
    entry["hand_id"] = cur.lastrowid
    try:
        v11_accrue(c, player, entry["currency"], entry["total_bet"])
    except Exception:
        _log.warning("loop4: swallowed exception in _infinite_record", exc_info=True)


def infinite_timeout(c, force=False):
    """Honest decision for every pending infinite entrant."""
    state = _infinite_state(c)
    now = int(time.time())
    if not force and state.get("deadline_ts") and \
            now < state["deadline_ts"]:
        raise ValueError("infinite deadline not reached")
    acted = []
    if state["phase"] == "insurance":
        for who, entry in list(state["entries"].items()):
            if not entry["insurance_decided"]:
                infinite_decide(c, "no_insurance", who)
                acted.append(_short_label(who, c))
    elif state["phase"] == "player":
        for who, entry in list(state["entries"].items()):
            guard = 0
            while not entry.get("done") and guard < 30:
                guard += 1
                hand = entry["hands"][entry["active_hand"]]
                total = hand_value(hand["cards"])["total"]
                infinite_decide(c, "stand" if total >= 12 else "hit", who)
                entry = _infinite_state(c)["entries"][who]
            acted.append(_short_label(who, c))
    else:
        raise ValueError("no infinite decision is pending")
    return {"ok": True, "honest_decision_players": acted,
            "infinite": infinite_public(c)}


# ---- live stats HUD + 200-round history + replay ----------------------------
def stats_history(c, player=GUEST, limit=200):
    limit = max(1, min(200, int(limit)))
    rows = c.execute("SELECT * FROM hands ORDER BY id DESC LIMIT ?",
                     (limit * 8,)).fetchall()
    rounds = {}
    order = []
    dealer_totals = []
    rank_counts = {}
    for row in rows:
        slug = row["round_slug"] or f"hand-{row['id']}"
        try:
            detail = json.loads(row["detail"] or "{}")
        except Exception:
            detail = {}
        if slug not in rounds:
            if len(order) >= limit:
                continue
            dealer = detail.get("dealer") or []
            dtotal = hand_value(dealer)["total"] if dealer else None
            rounds[slug] = {
                "round_slug": slug, "round_name": row["round_name"],
                "ts": row["ts"], "at": iso_ts(row["ts"]),
                "block_height": row["block_height"],
                "dealer_cards": dealer, "dealer_total": dtotal,
                "dealer_bust": bool(dtotal and dtotal > 21),
                "mode": detail.get("mode", "multiplayer"),
                "seats": 0, "total_bet": 0, "total_net": 0,
                "hands": []}
            order.append(slug)
            if dtotal is not None:
                dealer_totals.append(dtotal)
            for card in dealer:
                rank_counts[card["rank"]] = \
                    rank_counts.get(card["rank"], 0) + 1
        rnd = rounds[slug]
        rnd["seats"] += 1
        rnd["total_bet"] += row["bet"]
        rnd["total_net"] += row["net"]
        rnd["hands"].append({
            "hand_id": row["id"], "player": row["player_label"],
            "you": row["player"] == player, "currency": row["currency"],
            "bet": row["bet"], "net": row["net"],
            "hand_hash": row["hand_hash"],
            "results": [h.get("result") for h in detail.get("hands", [])],
            "side_results": detail.get("side_results") or {}})
    mine = c.execute(
        "SELECT currency, bet, net, detail FROM hands WHERE player=? "
        "ORDER BY id DESC LIMIT 200", (player,)).fetchall()
    wins = sum(1 for r in mine if r["net"] > 0)
    losses = sum(1 for r in mine if r["net"] < 0)
    pushes = sum(1 for r in mine if r["net"] == 0)
    streak = 0
    for r in mine:
        if r["net"] > 0:
            streak += 1
        elif r["net"] < 0:
            break
    cold_streak = 0
    for r in mine:
        if r["net"] < 0:
            cold_streak += 1
        elif r["net"] > 0:
            break
    side_stats = {}
    for r in mine:
        try:
            detail = json.loads(r["detail"] or "{}")
        except Exception:
            continue
        for key, res in (detail.get("side_results") or {}).items():
            agg = side_stats.setdefault(
                key, {"bets": 0, "wins": 0, "staked": 0, "returned": 0})
            agg["bets"] += 1
            agg["staked"] += res.get("stake", 0)
            agg["returned"] += res.get("payout", 0)
            if res.get("payout", 0) > res.get("stake", 0):
                agg["wins"] += 1
    hot = sorted(rank_counts.items(), key=lambda kv: -kv[1])[:3]
    cold = sorted(rank_counts.items(), key=lambda kv: kv[1])[:3]
    return {
        "rounds": [rounds[slug] for slug in order],
        "round_count": len(order),
        "hud": {
            "your_last_200": {
                "hands": len(mine), "wins": wins, "losses": losses,
                "pushes": pushes,
                "win_rate": round(wins / len(mine), 4) if mine else None,
                "net_play": sum(r["net"] for r in mine
                                if r["currency"] == "play"),
                "net_real": sum(r["net"] for r in mine
                                if r["currency"] == "real"),
                "wagered": sum(r["bet"] for r in mine),
                "win_streak": streak, "loss_streak": cold_streak,
                "side_bets": side_stats},
            "dealer_last_rounds": {
                "totals": dealer_totals[:20],
                "bust_rate": round(
                    sum(1 for t in dealer_totals if t > 21)
                    / len(dealer_totals), 4) if dealer_totals else None,
                "hot_ranks": [{"rank": r, "count": n} for r, n in hot],
                "cold_ranks": [{"rank": r, "count": n} for r, n in cold]},
        },
        "note": "Click a round/hand to replay it and verify its "
                "hash-chain proof (GET /api/stats/replay?hand_id=).",
    }


def stats_replay(c, hand_id):
    try:
        hand_id = int(hand_id)
    except (TypeError, ValueError):
        raise ValueError("hand_id required")
    row = c.execute("SELECT * FROM hands WHERE id=?",
                    (hand_id,)).fetchone()
    if not row:
        raise ValueError("unknown hand")
    view = _hand_view(row)
    recomputed = canonical_hash(_hand_canonical(dict(row)))
    return {"hand": view,
            "replay": view["detail"],
            "proof": {"hand_hash": row["hand_hash"],
                      "recomputed_hash": recomputed,
                      "hash_matches": recomputed == row["hand_hash"],
                      "prev_hash": row["prev_hash"],
                      "shoe_id": row["shoe_id"],
                      "shoe_commitment": row["shoe_commitment"],
                      "deck_commitment": row["deck_commitment"],
                      "round_slug": row["round_slug"],
                      "verify_chain": "/api/proof/verify-chain"}}


# ---- v19 spectator rail -----------------------------------------------------
def spectator19_view(c, player=GUEST):
    """Delayed redacted snapshot. Guests spectate; invite-only tables
    stay hidden from non-invited viewers (state/proof remain public
    elsewhere, but the rail honours the private-table parity rule)."""
    if access_mode(c) == "invite" and not has_invite_rights(c, player):
        return {"ready": False, "private_table": True,
                "delay_seconds": SPECTATOR_DELAY_SECONDS,
                "seconds_remaining": None, "snapshot": None,
                "narration": "Private table: spectator rail hidden. "
                             "Redeem an invite to watch."}
    SPECTATOR_BUFFER.capture(public_state(c, player))
    out = SPECTATOR_BUFFER.view()
    out["private_table"] = False
    out["etiquette"] = spectator19_lib.ETIQUETTE
    return out


def spectator19_replays(c, limit=20):
    limit = max(1, min(50, int(limit)))
    rows = c.execute("SELECT * FROM hands ORDER BY id DESC LIMIT ?",
                     (limit,)).fetchall()
    return {"replays": [{"hand_id": r["id"], "player": r["player_label"],
                         "round_slug": r["round_slug"],
                         "block_height": r["block_height"],
                         "net_sats": r["net"], "currency": r["currency"],
                         "at": iso_ts(r["ts"])} for r in rows],
            "note": "Settled hands only."}


def spectator19_replay(c, hand_id, player=GUEST):
    base = stats_replay(c, hand_id)
    row = c.execute("SELECT player FROM hands WHERE id=?",
                    (int(hand_id),)).fetchone()
    timeline = spectator19_lib.replay_timeline(
        base["hand"], base["replay"], base["proof"],
        caller_is_owner=bool(row and row["player"] == player
                             and player != GUEST))
    return {"hand": base["hand"], "proof": base["proof"], **timeline}


def spectator19_audit(c, player=GUEST):
    view = spectator19_view(c, player)
    snap = view.get("snapshot")
    if not snap:
        # Audit the redaction of the current state without releasing it.
        snap = spectator19_lib.redact_state(public_state(c, player))
    return {"delay_seconds": SPECTATOR_DELAY_SECONDS,
            "ready": view.get("ready", False),
            **spectator19_lib.audit_snapshot(snap)}


# ---- solo autoplay ------------------------------------------------------------
_AUTOPLAY = {}  # player -> status dict (also mirrored to kv)


def _autoplay_status(c, player):
    status = _AUTOPLAY.get(player)
    if status:
        return dict(status)
    try:
        saved = json.loads(kv_get(c, "v11:autoplay:" + str(player), "")
                           or "null")
    except Exception:
        saved = None
    return saved or {"running": False, "hands_played": 0,
                     "stop_reason": None}


def autoplay_start(c, spec, player=GUEST):
    """Bounded server-side autoplay. Caps are mandatory: hand count,
    stop-loss and max bet must all be set - no unbounded runs."""
    if not isinstance(spec, dict):
        raise ValueError("autoplay spec object required")
    if _AUTOPLAY.get(player, {}).get("running"):
        raise ValueError("autoplay already running - stop it first")
    hands = spec.get("hands")
    base = spec.get("base_bet")
    currency = spec.get("currency", "play")
    stop_loss = spec.get("stop_loss")
    max_bet = spec.get("max_bet")
    stop_profit = spec.get("stop_profit")
    stop_balance = spec.get("stop_balance")
    if not isinstance(hands, int) or isinstance(hands, bool) \
            or not (1 <= hands <= 1000):
        raise ValueError("autoplay hands must be 1 to 1000 (cap)")
    _validate_bet(base, currency, c)
    cfg = table_config(c)
    if not isinstance(max_bet, int) or isinstance(max_bet, bool) \
            or not (base <= max_bet <= cfg["max_bet"]):
        raise ValueError("autoplay max_bet cap is mandatory and must "
                         "be >= base_bet within table limits")
    if not isinstance(stop_loss, int) or isinstance(stop_loss, bool) \
            or stop_loss <= 0:
        raise ValueError("autoplay stop_loss cap is mandatory (> 0 sats)")
    for name, value in (("stop_profit", stop_profit),
                        ("stop_balance", stop_balance)):
        if value is not None and (not isinstance(value, int)
                                  or isinstance(value, bool)
                                  or value <= 0):
            raise ValueError(f"{name} must be a positive integer or null")

    def progression(name):
        rule = spec.get(name) or {"action": "reset", "pct": 0}
        if not isinstance(rule, dict) or \
                rule.get("action") not in ("reset", "increase", "same"):
            raise ValueError(f"{name}.action must be reset, increase "
                             "or same")
        pct = rule.get("pct", 0)
        if not isinstance(pct, (int, float)) or isinstance(pct, bool) \
                or not (0 <= pct <= 1000):
            raise ValueError(f"{name}.pct must be 0 to 1000")
        return {"action": rule["action"], "pct": pct}

    on_win = progression("on_win")
    on_loss = progression("on_loss")
    speed_ms = spec.get("speed_ms", 250)
    if not isinstance(speed_ms, int) or isinstance(speed_ms, bool) \
            or not (0 <= speed_ms <= 5000):
        raise ValueError("speed_ms must be 0 to 5000")
    check_bet_allowed(c, player, currency, base)
    status = {"running": True, "hands_requested": hands,
              "hands_played": 0, "base_bet": base,
              "current_bet": base, "currency": currency,
              "net": 0, "wins": 0, "losses": 0, "pushes": 0,
              "stop_loss": stop_loss, "stop_profit": stop_profit,
              "stop_balance": stop_balance, "max_bet": max_bet,
              "on_win": on_win, "on_loss": on_loss,
              "started_ts": int(time.time()), "stop_reason": None,
              "stop_requested": False}
    _AUTOPLAY[player] = status
    kv_set(c, "v11:autoplay:" + str(player), json.dumps(status))

    def run():
        bet = base
        try:
            while status["hands_played"] < hands:
                if status["stop_requested"]:
                    status["stop_reason"] = "stopped by player"
                    break
                with LOCK, db() as conn:
                    if balances(conn, player)[currency] < bet:
                        status["stop_reason"] = "insufficient balance"
                        break
                    try:
                        solo_deal(conn, bet, currency, player)
                    except ValueError as exc:
                        status["stop_reason"] = str(exc)
                        break
                    # Strategy autopilot until the hand settles.
                    for _ in range(60):
                        game = _load_solo_game(conn, player)
                        if not game or game["phase"] == "done":
                            break
                        if game["phase"] == "insurance":
                            solo_action(conn, "no_insurance", player)
                            continue
                        seat = game["seats"][0]
                        hand = seat["hands"][seat["active_hand"]]
                        hint = strategy_hint(
                            [cd["rank"] for cd in hand["cards"]],
                            game["dealer"][0]["rank"])
                        act = hint["action"]
                        total = hand_value(hand["cards"])["total"]
                        if act in ("double", "split") and (
                                len(hand["cards"]) != 2
                                or balances(conn, player)[currency]
                                < hand["bet"]):
                            act = "stand" if total >= 17 else "hit"
                        if act == "split" and (
                                hand["cards"][0]["rank"]
                                != hand["cards"][1]["rank"]):
                            act = "stand" if total >= 17 else "hit"
                        if act == "surrender" and len(seat["hands"]) != 1:
                            act = "hit"
                        try:
                            solo_action(conn, act, player)
                        except ValueError:
                            solo_action(conn,
                                        "stand" if total >= 12 else "hit",
                                        player)
                    game = _load_solo_game(conn, player)
                    seat = game["seats"][0] if game and game["seats"] \
                        else {"net": 0}
                    net = seat.get("net") or 0
                    balance = balances(conn, player)[currency]
                    conn.commit()
                status["hands_played"] += 1
                status["net"] += net
                if net > 0:
                    status["wins"] += 1
                    rule = on_win
                elif net < 0:
                    status["losses"] += 1
                    rule = on_loss
                else:
                    status["pushes"] += 1
                    rule = {"action": "same", "pct": 0}
                if status["net"] <= -stop_loss:
                    status["stop_reason"] = "stop-loss reached"
                    break
                if stop_profit and status["net"] >= stop_profit:
                    status["stop_reason"] = "stop-profit reached"
                    break
                if stop_balance and balance <= stop_balance:
                    status["stop_reason"] = "stop-balance reached"
                    break
                if rule["action"] == "reset":
                    bet = base
                elif rule["action"] == "increase":
                    bet = int(bet * (1 + rule["pct"] / 100))
                    bet = max(base, min(bet, max_bet))
                status["current_bet"] = bet
                if speed_ms:
                    time.sleep(speed_ms / 1000)
            else:
                status["stop_reason"] = "hand count reached"
        except Exception as exc:  # never die silently in a thread
            status["stop_reason"] = f"error: {exc}"
        finally:
            status["running"] = False
            status["finished_ts"] = int(time.time())
            try:
                with LOCK, db() as conn:
                    kv_set(conn, "v11:autoplay:" + str(player),
                           json.dumps(status))
                    conn.commit()
            except Exception:
                _log.warning("loop4: swallowed exception in run", exc_info=True)

    thread = threading.Thread(target=run, daemon=True,
                              name=f"autoplay-{str(player)[:12]}")
    thread.start()
    return {"ok": True, "autoplay": dict(status),
            "note": "Runs server-side with mandatory caps; strategy "
                    "autopilot plays every decision; responsible-play "
                    "limits still apply to every hand."}


def autoplay_stop(c, player=GUEST):
    status = _AUTOPLAY.get(player)
    if status and status.get("running"):
        status["stop_requested"] = True
        return {"ok": True, "autoplay": dict(status),
                "note": "Stops after the current hand settles."}
    return {"ok": True, "autoplay": _autoplay_status(c, player),
            "note": "Autoplay is not running."}


def v11_player_view(c, player):
    """Light per-player v11 summary embedded in /api/state."""
    state = v11_player(c, player)
    dash = responsible_dashboard(c, player)
    vip = vip_view(c, player)
    return {
        "client_seed": state.get("client_seed"),
        "auto": state["auto"],
        "pre_decisions": [d["action"] for d in state["pre_decisions"]],
        "responsible": {"blocked": dash["blocked"],
                        "session_elapsed_s":
                            dash["session"]["elapsed_s"],
                        "reality_check_due":
                            dash["reality_check"]["due"],
                        "limits": dash["limits"]},
        "vip": {"xp": vip["xp"], "level": vip["level"],
                "title": vip["title"],
                "rakeback_rate": vip["rakeback_rate"],
                "rakeback_claimable_sats":
                    vip["rakeback_claimable_sats"]},
        "autoplay": _autoplay_status(c, player),
    }



# --------------------------------------------------------------------------
# v13 iPhone + iPad + website: PNG icons/splash (stdlib-generated),
# offline shell v2, Web Push (VAPID + RFC8291, pure stdlib), session
# handoff Safari<->installed app, iOS identity ordering info.
# --------------------------------------------------------------------------
import struct as _struct
import zlib as _zlib

SPLASH_SIZES = {(750,1334),(828,1792),(1125,2436),(1170,2532),(1179,2556),
                (1242,2688),(1284,2778),(1290,2796),(1320,2868),
                (1206,2622),(1242,2208),(1668,2224),(1536,2048),(1620,2160),(1640,2360),(1668,2388),
                (2048,2732),(2064,2752)}
_ICON_CACHE = {}


def _png_chunk(tag, data):
    return (_struct.pack(">I", len(data)) + tag + data +
            _struct.pack(">I", _zlib.crc32(tag + data) & 0xffffffff))


def _coin_png(w, h, maskable=False):
    """Premium coin art PNG (span-filled, fast): dark field, orange
    gradient coin, white Bitcoin B from rect spans."""
    key = (w, h, maskable)
    if key in _ICON_CACHE:
        return _ICON_CACHE[key]
    cx, cy = w / 2, h / 2
    r = min(w, h) * (0.34 if maskable else 0.40)
    rows = []
    for y in range(h):
        bg = bytes((10, 10, 14))
        row = bytearray(b"\x00" + bg * w)
        dy = y - cy
        if abs(dy) < r:
            half = (r * r - dy * dy) ** 0.5
            x0, x1 = int(cx - half), int(cx + half)
            t = max(0.0, min(1.0, (cy - y + r) / (2 * r)))
            coin = bytes((int(205 + 42 * t), int(120 + 40 * t),
                          int(10 + 30 * t)))
            row[1 + x0 * 3:1 + x1 * 3] = coin * (x1 - x0)
            rim = bytes((255, 217, 160))
            row[1 + x0 * 3:1 + (x0 + max(2, int(r * 0.02))) * 3] = \
                rim * max(2, int(r * 0.02))
            row[1 + (x1 - max(2, int(r * 0.02))) * 3:1 + x1 * 3] = \
                rim * max(2, int(r * 0.02))
            v = dy / r
            spans = []
            if -0.55 < v < 0.55:
                spans.append((-0.34, -0.14))
            if -0.68 < v < -0.5 or 0.5 < v < 0.68:
                spans += [(-0.24, -0.17), (-0.06, 0.01)]
            if -0.55 < v < -0.06:
                spans.append((-0.14, 0.34))
                if -0.42 < v < -0.19:
                    spans.append((0.20, 0.34))
            if -0.06 < v < 0.55:
                spans.append((-0.14, 0.40))
                if 0.07 < v < 0.42:
                    spans.append((0.26, 0.40))
            # bowl counters repaint coin colour over the white bowl
            white = b"\xff\xff\xff"
            for a, b in spans:
                xa, xb = int(cx + a * r), int(cx + b * r)
                row[1 + xa * 3:1 + xb * 3] = white * (xb - xa)
            for a, b, va, vb in ((-0.02, 0.20, -0.42, -0.19),
                                 (-0.02, 0.26, 0.07, 0.42)):
                if va < v < vb:
                    xa, xb = int(cx + a * r), int(cx + b * r)
                    row[1 + xa * 3:1 + xb * 3] = coin * (xb - xa)
        rows.append(bytes(row))
    raw = b"".join(rows)
    png = (b"\x89PNG\r\n\x1a\n" +
           _png_chunk(b"IHDR", _struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) +
           _png_chunk(b"IDAT", _zlib.compress(raw, 6)) +
           _png_chunk(b"IEND", b""))
    _ICON_CACHE[key] = png
    return png


# --- P-256 + ES256 (VAPID) + AES-128-GCM (RFC8291 web push), stdlib only
_P256_P = 0xffffffff00000001000000000000000000000000ffffffffffffffffffffffff
_P256_A = _P256_P - 3
_P256_B = 0x5ac635d8aa3a93e7b3ebbd55769886bc651d06b0cc53b0f63bce3c3e27d2604b
_P256_G = (0x6b17d1f2e12c4247f8bce6e563a440f277037d812deb33a0f4a13945d898c296,
           0x4fe342e2fe1a7f9b8ee7eb4a7c0f9e162bce33576b315ececbb6406837bf51f5)
_P256_N = 0xffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551


def _p256_add(p, q):
    if p is None:
        return q
    if q is None:
        return p
    x1, y1 = p; x2, y2 = q
    if x1 == x2 and (y1 + y2) % _P256_P == 0:
        return None
    if p == q:
        m = (3 * x1 * x1 + _P256_A) * pow(2 * y1, -1, _P256_P) % _P256_P
    else:
        m = (y2 - y1) * pow(x2 - x1, -1, _P256_P) % _P256_P
    x3 = (m * m - x1 - x2) % _P256_P
    return x3, (m * (x1 - x3) - y1) % _P256_P


def _p256_mul(k, p=_P256_G):
    r = None
    while k:
        if k & 1:
            r = _p256_add(r, p)
        p = _p256_add(p, p); k >>= 1
    return r


def _b64u(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _b64ud(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def vapid_keys(c):
    raw = kv_get(c, "vapid_keys")
    if raw:
        d = json.loads(raw)
        return int(d["d"], 16), _b64ud(d["pub"])
    d = secrets.randbelow(_P256_N - 1) + 1
    x, y = _p256_mul(d)
    pub = b"\x04" + x.to_bytes(32, "big") + y.to_bytes(32, "big")
    kv_set(c, "vapid_keys", json.dumps({"d": format(d, "x"),
                                        "pub": _b64u(pub)}))
    return d, pub


def _es256_sign(d, msg):
    z = int.from_bytes(hashlib.sha256(msg).digest(), "big")
    while True:
        k = secrets.randbelow(_P256_N - 1) + 1
        r = _p256_mul(k)[0] % _P256_N
        if r:
            s = pow(k, -1, _P256_N) * (z + r * d) % _P256_N
            if s:
                return r.to_bytes(32, "big") + s.to_bytes(32, "big")


# AES-128 (encrypt block) + GCM, compact pure python.
def _aes_sbox():
    p = q = 1; sbox = [0] * 256
    while True:
        p = p ^ ((p << 1) & 0xff) ^ (0x1b if p & 0x80 else 0)
        q ^= q << 1; q ^= q << 2; q ^= q << 4; q &= 0xff
        if q & 0x80:
            q ^= 0x09
        x = q; s = q
        for _ in range(4):
            x = ((x << 1) | (x >> 7)) & 0xff; s ^= x
        sbox[p] = (s ^ 0x63) & 0xff
        if p == 1:
            break
    sbox[0] = 0x63
    return sbox


_SBOX = _aes_sbox()
_RCON = [1, 2, 4, 8, 16, 32, 64, 128, 27, 54]


def _aes128_block(key, block):
    s = [b ^ k for b, k in zip(block, key)]
    rk = list(key)
    for rnd in range(1, 11):
        s = [_SBOX[b] for b in s]
        s = [s[0], s[5], s[10], s[15], s[4], s[9], s[14], s[3],
             s[8], s[13], s[2], s[7], s[12], s[1], s[6], s[11]]
        if rnd < 10:
            def xt(a):
                return ((a << 1) ^ (0x1b if a & 0x80 else 0)) & 0xff
            for i in range(0, 16, 4):
                a = s[i:i + 4]
                s[i:i + 4] = [xt(a[0]) ^ xt(a[1]) ^ a[1] ^ a[2] ^ a[3],
                              a[0] ^ xt(a[1]) ^ xt(a[2]) ^ a[2] ^ a[3],
                              a[0] ^ a[1] ^ xt(a[2]) ^ xt(a[3]) ^ a[3],
                              xt(a[0]) ^ a[0] ^ a[1] ^ a[2] ^ xt(a[3])]
        # key expansion one round
        t = rk[-4:]
        t = [_SBOX[t[1]] ^ _RCON[rnd - 1], _SBOX[t[2]], _SBOX[t[3]],
             _SBOX[t[0]]]
        for i in range(16):
            rk.append(rk[-16] ^ (t[i] if i < 4 else rk[-4]))
        s = [b ^ k for b, k in zip(s, rk[-16:])]
    return bytes(s)


def _ghash(h, data):
    def mul(x, y):
        z = v = 0
        v = y
        for i in range(128):
            if (x >> (127 - i)) & 1:
                z ^= v
            v = (v >> 1) ^ (0xe1000000000000000000000000000000
                             if v & 1 else 0)
        return z
    hint = int.from_bytes(h, "big"); y = 0
    for i in range(0, len(data), 16):
        blk = data[i:i + 16].ljust(16, b"\x00")
        y = mul(y ^ int.from_bytes(blk, "big"), hint)
    return y.to_bytes(16, "big")


def _aes_gcm_encrypt(key, nonce, plain):
    h = _aes128_block(key, bytes(16))
    j0 = nonce + b"\x00\x00\x00\x01"
    out = bytearray(); ctr = 2
    for i in range(0, len(plain), 16):
        ks = _aes128_block(key, nonce + ctr.to_bytes(4, "big")); ctr += 1
        out += bytes(a ^ b for a, b in zip(plain[i:i + 16], ks))
    lens = (0).to_bytes(8, "big") + (len(plain) * 8).to_bytes(8, "big")
    s = _ghash(h, bytes(out) + b"\x00" * (-len(out) % 16) + lens)
    tag = bytes(a ^ b for a, b in zip(s, _aes128_block(key, j0)))
    return bytes(out) + tag


def _hkdf(salt, ikm, info, length):
    prk = hmac.new(salt, ikm, hashlib.sha256).digest()
    out = b""; t = b""; i = 1
    while len(out) < length:
        t = hmac.new(prk, t + info + bytes([i]), hashlib.sha256).digest()
        out += t; i += 1
    return out[:length]


def webpush_send(c, sub, payload):
    """RFC8291 aes128gcm push. Returns HTTP status or raises."""
    endpoint = sub["endpoint"]
    ua_pub = _b64ud(sub["keys"]["p256dh"])
    auth = _b64ud(sub["keys"]["auth"])
    ua = (int.from_bytes(ua_pub[1:33], "big"),
          int.from_bytes(ua_pub[33:65], "big"))
    eph = secrets.randbelow(_P256_N - 1) + 1
    ex, ey = _p256_mul(eph)
    eph_pub = b"\x04" + ex.to_bytes(32, "big") + ey.to_bytes(32, "big")
    shared = _p256_mul(eph, ua)[0].to_bytes(32, "big")
    ikm = _hkdf(auth, shared, b"WebPush: info\x00" + ua_pub + eph_pub, 32)
    salt = secrets.token_bytes(16)
    cek = _hkdf(salt, ikm, b"Content-Encoding: aes128gcm\x00", 16)
    nonce = _hkdf(salt, ikm, b"Content-Encoding: nonce\x00", 12)
    body = salt + (4096).to_bytes(4, "big") + bytes([65]) + eph_pub + \
        _aes_gcm_encrypt(cek, nonce, payload + b"\x02")
    d, pub = vapid_keys(c)
    _ep = urlparse(endpoint)
    origin = f"{_ep.scheme}://{_ep.netloc}"
    header = _b64u(json.dumps({"typ": "JWT", "alg": "ES256"}).encode())
    claims = _b64u(json.dumps({"aud": origin,
                               "exp": int(time.time()) + 3600,
                               "sub": "mailto:basementjarvisunleashed@gmail.com"}
                              ).encode())
    jwt = header + "." + claims + "." + _b64u(
        _es256_sign(d, (header + "." + claims).encode()))
    req = urllib.request.Request(endpoint, data=body, method="POST",
                                 headers={
        "Content-Encoding": "aes128gcm", "Content-Type":
        "application/octet-stream", "TTL": "86400",
        "Authorization": f"vapid t={jwt}, k={_b64u(pub)}"})
    try:
        with _safe_urlopen(req, timeout=10) as resp:
            return resp.status
    except urllib.error.HTTPError as e:
        return e.code


def push_subscribe(c, player, sub):
    if player == GUEST:
        raise ValueError("log in (guest token or NIP) before push")
    if not isinstance(sub, dict) or not str(
            sub.get("endpoint", "")).startswith("https://") or \
            not sub.get("keys", {}).get("p256dh") or \
            not sub.get("keys", {}).get("auth"):
        raise ValueError("invalid push subscription")
    key = "push_sub:" + hashlib.sha256(
        sub["endpoint"].encode()).hexdigest()
    kv_set(c, key, json.dumps({"player": player, "sub": sub,
                               "ts": int(time.time())}))
    return {"ok": True, "note": "push works in the installed Home "
            "Screen app over HTTPS; onion/Safari-tab origins cannot push"}


def push_notify(c, player, title, body, url="/blackjack"):
    sent = 0; failed = 0
    for row in c.execute("SELECT key, value FROM kv WHERE key LIKE "
                         "'push_sub:%'").fetchall():
        rec = json.loads(row["value"])
        if rec.get("player") != player:
            continue
        try:
            status = webpush_send(c, rec["sub"], json.dumps(
                {"title": title, "body": body, "url": url}).encode())
            if status in (200, 201, 202):
                sent += 1
            else:
                failed += 1
                if status in (404, 410):
                    c.execute("DELETE FROM kv WHERE key=?", (row["key"],))
        except Exception:
            failed += 1
    return {"sent": sent, "failed": failed}


def session_handoff_create(c, player):
    if player == GUEST:
        raise ValueError("create a guest identity or log in first")
    code = "".join(secrets.choice("ABCDEFGHJKMNPQRSTUVWXYZ23456789")
                   for _ in range(8))
    kv_set(c, "handoff:" + hashlib.sha256(code.encode()).hexdigest(),
           json.dumps({"player": player,
                       "exp": int(time.time()) + 600}))
    return {"code": code, "expires_in_s": 600,
            "note": "enter this one-time code in the installed app "
                    "(or other browser) within 10 minutes; single use"}


def session_handoff_redeem(c, code):
    key = "handoff:" + hashlib.sha256(
        str(code or "").strip().upper().encode()).hexdigest()
    raw = kv_get(c, key)
    if not raw:
        raise ValueError("unknown handoff code")
    c.execute("DELETE FROM kv WHERE key=?", (key,))
    rec = json.loads(raw)
    if rec["exp"] < int(time.time()):
        raise ValueError("handoff code expired")
    player = rec["player"]
    if isinstance(player, str) and player.startswith("guest:"):
        token = secrets.token_urlsafe(32)
        c.execute("INSERT INTO guest_tokens (token_hash, player, created) "
                  "VALUES (?,?,?)",
                  (hashlib.sha256(token.encode()).hexdigest(), player,
                   int(time.time())))
        return {"guest_token": token, "player": player,
                "balances": balances(c, player)}
    ensure_player(c, player)
    token = secrets.token_urlsafe(32)
    c.execute("INSERT INTO sessions (token_hash, pubkey, expires) "
              "VALUES (?,?,?)",
              (hashlib.sha256(token.encode()).hexdigest(), player,
               int(time.time()) + 30 * 24 * 3600))
    return {"session_token": token, "pubkey": player,
            "npub": nostr_lib.npub_encode(player),
            "balances": balances(c, player)}


def ios_info():
    return {
        "version": VERSION, "release": RELEASE_VERSION, "beta": False, "platform": "iPhone + iPad + website",
        "install": "Safari Share -> Add to Home Screen (manual only; "
                   "no install prompt exists on iOS)",
        "identity_order": ["NIP-46 nostrconnect/bunker (Clave/Aegis/"
                           "Signstr) - works in installed app",
                           "guest instant",
                           "NIP-07 extension (Safari tab only; "
                           "extensions do not run in Home Screen apps)"],
        "push": "Web Push + badging: installed app + HTTPS origin only "
                "(iOS 16.4+); onion cannot push",
        "wake_lock": "screen wake lock during live hand where supported",
        "haptics": "not available in iOS web; Capacitor shell only",
        "app_store": "real-money gaming needs licensing per territory "
                     "(guideline 5.3.4); PWA + self-built Capacitor "
                     "are the open routes; no submission made",
        "icons": ["/icon-180.png", "/icon-192.png", "/icon-512.png",
                  "/icon-maskable-512.png"],
        "docs": "docs/IOS.md",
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
    ("feature_registry", "platform", "Feature registry (v11, 100+ live entries)", "/api/features"),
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
    ("multi_hand_solo", "table", "Multi-hand solo 1-5 hands, per-hand bets", "/api/solo/deal {hands:[bets]} + table"),
    ("bet_controls", "table", "CLEAR / UNDO / DOUBLE-all bet controls", "table solo panel"),
    ("rebet_2x", "table", "REBET and 2x REBET", "/api/solo/deal rebet_multiplier + table"),
    ("speed_pre_decisions", "table", "Pre-decision queue (early decisions)", "/api/pre-decision + table"),
    ("auto_decisions", "table", "Auto-decisions (auto hit/stand/insurance)", "/api/auto-settings + table"),
    ("strategy_autopilot", "table", "Strategy-chart autopilot (hint engine)", "/api/auto-settings + table"),
    ("honest_timeout", "table", "Honest decision on timeout (stand 12+, hit <=11)", "/api/timeout-decision + table"),
    ("deal_now", "table", "DEAL NOW (skip betting wait)", "/api/deal-now + table"),
    ("infinite_shared_hand", "table", "Infinite shared hand, unlimited players", "/api/infinite/* + table"),
    ("table_tiers", "lobby", "Limit tiers 21/210/2100/21000 sats", "lobby cards + /api/dealer/table-config"),
    ("table_variants", "lobby", "Variants classic/speed/infinite/salon", "lobby cards + /api/games"),
    ("side_any_pair", "table", "Side bet: any pair", "table side bets"),
    ("side_hot_3", "table", "Side bet: hot 3", "table side bets"),
    ("side_bust_it", "table", "Side bet: bust it", "table side bets"),
    ("side_dealer_pair", "table", "Side bet: dealer pair", "table side bets"),
    ("side_bet_rtp", "table", "Published side-bet RTP/edge (computed)", "/api/odds + table odds panel"),
    ("live_stats_hud", "table", "Live stats HUD (streaks, hot/cold, win rate)", "/api/stats/history + table"),
    ("round_history_200", "table", "200-round history with round slugs", "/api/stats/history + table"),
    ("history_replay_verify", "table", "Click history row: replay + proof verify", "/api/stats/replay + table"),
    ("pf_drawer", "table", "Provably-fair drawer (commitment, entropy, nonce)", "/api/proof/drawer + proof tab"),
    ("client_seed_editable", "table", "Editable client seed feeding entropy", "/api/client-seed + proof tab"),
    ("solo_autoplay", "table", "Solo autoplay with mandatory caps", "/api/solo/autoplay/* + table"),
    ("responsible_limits", "platform", "Deposit/loss/wager limits day/week/month", "/api/responsible/* + table"),
    ("reality_check", "platform", "Reality check + session timer", "/api/responsible + table"),
    ("timeout_self_exclusion", "platform", "Time-out / self-exclusion per player", "/api/responsible/timeout + table"),
    ("vip_xp_levels", "platform", "VIP/XP levels and titles (edge-weighted)", "/api/vip + table"),
    ("rakeback_claim", "platform", "Rakeback (% of theoretical edge) + claim timer", "/api/vip/claim + table"),
    ("promo_pool_ledger", "platform", "Dealer promo pool, hash-chained ledger", "/api/vip + /api/dealer/promo/fund"),
    ("nostr_relay_pool", "platform", "Relay pool: health, NIP-11/42/65, offline queue", "/api/nostr + lobby"),
    ("nostr_nip44", "platform", "NIP-44 v2 encryption (stdlib ChaCha20/HKDF)", "server/nostr.py"),
    ("nostr_signer_abstraction", "platform", "Signer abstraction NIP-07/46/55/read-only/guest", "lobby identity"),
    ("nostr_bunker_login", "lobby", "NIP-46 bunker remote-signer login (mobile)", "lobby + /api/nostr/login/nip46"),
    ("nostr_android_login", "lobby", "NIP-55 Android signer login", "lobby + /api/nostr/login/nip55"),
    ("nostr_readonly", "lobby", "Read-only npub spectate/profile", "lobby + /api/nostr/login/readonly"),
    ("nostr_profiles", "table", "Kind-0 profiles, NIP-05/lud16, follows at table", "/api/nostr/profile + table"),
    ("nostr_registry_relays", "platform", "Registry over relays kind-30078 + expiry", "/api/nostr/registry/*"),
    ("nostr_catalog_discovery", "platform", "Game catalog discovery + NIP-89 handler", "/api/nostr/registry/discover"),
    ("nostr_badges", "table", "NIP-58 achievement badges (portable)", "/api/nostr/badges + table"),
    ("nostr_standings_events", "platform", "Standings snapshots as signed events", "/api/nostr/standings/publish"),
    ("nostr_proof_events", "platform", "Proof events linked nevent", "/api/nostr/proof/publish"),
    ("nostr_dm_invites", "table", "NIP-17/59 gift-wrapped DM invites", "/api/nostr/dm-invite + dealer"),
    ("nostr_live_chat", "table", "NIP-53 live table event + chat dual-write", "table chat + /api/nostr/chat"),
    ("nostr_zaps", "table", "NIP-57 zap requests, honest settlement gate", "/api/nostr/zap + table"),
    ("nostr_nutzaps", "table", "NIP-61 nutzap Cashu tips + mint recommendation", "/api/nostr/nutzap"),
    ("nostr_presence", "lobby", "NIP-38 presence status opt-in", "/api/nostr/presence"),
    ("nostr_social_graph", "table", "Flex comments/reactions/reposts on relays", "/api/nostr/event"),
    ("nostr_prefs_lists", "platform", "NIP-78 prefs + NIP-51 lists sync (signed)", "/api/nostr/event"),
    ("nostr_http_auth", "platform", "NIP-98 signed HTTP auth", "Authorization: Nostr header"),
    ("nostr_compliance", "platform", "NIP compliance matrix live", "/api/nostr + docs/NOSTR.md"),
    ("nostr_entities", "platform", "NIP-19 nprofile/nevent/naddr + nostr: links", "lobby + table"),
    ("nostr_offline_queue", "platform", "Offline publish queue with retry/dedupe", "/api/nostr/queue/flush"),
    ("nostr_cross_game_rep", "platform", "Cross-game identity/reputation/badges by npub", "lobby profile"),
    ("ios_pwa_icons", "platform", "iOS PNG icon set + apple-touch-icon", "/icon-180.png"),
    ("ios_splash", "platform", "apple-touch-startup-image splash set", "/splash/<W>x<H>.png"),
    ("ios_install_coach", "lobby", "Add to Home Screen install coach", "lobby + table"),
    ("iphone_one_thumb", "table", "iPhone one-thumb portrait table", "table <=640px"),
    ("ipad_split_table", "table", "iPad split-view table + right rail", "table >=1024px"),
    ("ipad_lobby_grid", "lobby", "iPad lobby grid + sidebar nav", "lobby >=1024px"),
    ("safe_area_hardening", "platform", "Safe-area all insets + svh/dvh", "lobby + table CSS"),
    ("offline_shell_v2", "platform", "Offline shell SWR, /api network-only", "/sw.js"),
    ("session_handoff", "platform", "One-time session handoff Safari<->installed", "/api/session/handoff"),
    ("ios_identity_order", "lobby", "iOS identity NIP-46 first, guest, NIP-07 tab-only", "lobby identity + /api/ios"),
    ("web_push", "platform", "Web Push VAPID RFC8291 installed-app", "/api/push/*"),
    ("badging_api", "platform", "App badging for pending invites", "installed app"),
    ("wake_lock", "table", "Screen wake lock during live hand", "table"),
    ("keyboard_shim", "table", "visualViewport keyboard shim, 16px inputs", "table + lobby"),
    ("website_design_matched", "platform", "Website on shared design system", "website/ GitHub Pages"),
    ("website_install_funnel", "platform", "Device-aware install funnel + QR", "website/"),
    ("capacitor_shell", "platform", "Capacitor iOS shell project (open source)", "capacitor/"),
    ("ios_docs", "platform", "iOS build + App Store honest gates doc", "docs/IOS.md"),
    ("ios_info_api", "platform", "iOS platform facts API", "/api/ios"),
    ("multitasking_degrade", "platform", "Split View/Slide Over narrow degradation", "container queries"),

    # --- v14 GUI-100: 90s arcade x modern app (docs/GUI-100.md) ---
    ("gui14_001_neon_marquee", "gui-v14", "Neon marquee header glow", "arcade layer"),
    ("gui14_002_marquee_lights", "gui-v14", "Animated marquee bulb strip", "arcade layer"),
    ("gui14_003_cabinet_bezel", "gui-v14", "Arcade cabinet bezel framing", "arcade layer"),
    ("gui14_004_side_art_stripes", "gui-v14", "Cabinet side-art gradient stripes", "arcade layer"),
    ("gui14_005_coin_door", "gui-v14", "Coin-door footer plate", "arcade layer"),
    ("gui14_006_crt_scanlines", "gui-v14", "CRT scanlines overlay (toggle)", "arcade layer"),
    ("gui14_007_crt_vignette", "gui-v14", "CRT vignette curvature shade", "arcade layer"),
    ("gui14_008_phosphor_glow", "gui-v14", "Phosphor text glow", "arcade layer"),
    ("gui14_009_neon_button_rims", "gui-v14", "Neon-rimmed arcade buttons", "arcade layer"),
    ("gui14_010_attract_palette", "gui-v14", "Attract-mode neon palette cycle", "arcade layer"),
    ("gui14_011_pixel_headings", "gui-v14", "Pixel/arcade heading accents", "arcade layer"),
    ("gui14_012_score_digits", "gui-v14", "Tabular LED score digits", "arcade layer"),
    ("gui14_013_insert_coin_type", "gui-v14", "INSERT COIN blinking type", "arcade layer"),
    ("gui14_014_press_start_type", "gui-v14", "PRESS START prompt type", "arcade layer"),
    ("gui14_015_hi_score_type", "gui-v14", "HI-SCORE table typography", "arcade layer"),
    ("gui14_016_plain_words", "gui-v14", "Plain-words next-step labels", "arcade layer"),
    ("gui14_017_big_touch_type", "gui-v14", "Large one-thumb type scale", "arcade layer"),
    ("gui14_018_letter_spacing", "gui-v14", "Arcade letter-spaced kickers", "arcade layer"),
    ("gui14_019_text_shadow_stack", "gui-v14", "Layered neon text shadows", "arcade layer"),
    ("gui14_020_readable_body", "gui-v14", "Readable modern body text kept", "arcade layer"),
    ("gui14_021_insert_coin_screen", "gui-v14", "Insert-coin start screen", "arcade layer"),
    ("gui14_022_press_start_gate", "gui-v14", "Press-start dismiss gate", "arcade layer"),
    ("gui14_023_attract_mode", "gui-v14", "Idle attract mode", "arcade layer"),
    ("gui14_024_attract_demo_cards", "gui-v14", "Attract demo card fan", "arcade layer"),
    ("gui14_025_vs_dealer_screen", "gui-v14", "VS DEALER splash", "arcade layer"),
    ("gui14_026_continue_countdown", "gui-v14", "Game-over continue countdown", "arcade layer"),
    ("gui14_027_credit_counter", "gui-v14", "CREDIT counter HUD", "arcade layer"),
    ("gui14_028_free_play_badge", "gui-v14", "FREE PLAY badge", "arcade layer"),
    ("gui14_029_one_coin_one_game", "gui-v14", "1 COIN = 1 GAME plate", "arcade layer"),
    ("gui14_030_start_sound_cue", "gui-v14", "Start jingle cue (muted default)", "arcade layer"),
    ("gui14_031_chiptune_bleeps", "gui-v14", "Chiptune WebAudio bleeps", "arcade layer"),
    ("gui14_032_sound_mute_default", "gui-v14", "Sound muted by default", "arcade layer"),
    ("gui14_033_button_clack", "gui-v14", "Arcade button clack feel", "arcade layer"),
    ("gui14_034_joystick_nudge", "gui-v14", "Joystick nudge micro-motion", "arcade layer"),
    ("gui14_035_spring_press", "gui-v14", "Spring-eased button press", "arcade layer"),
    ("gui14_036_chip_clink_visual", "gui-v14", "Chip clink visual pulse", "arcade layer"),
    ("gui14_037_card_snap", "gui-v14", "Card snap landing", "arcade layer"),
    ("gui14_038_win_fanfare_visual", "gui-v14", "Win fanfare burst", "arcade layer"),
    ("gui14_039_lose_buzz_visual", "gui-v14", "Lose buzz shake (subtle)", "arcade layer"),
    ("gui14_040_haptics_ready", "gui-v14", "Haptics-ready vibration hooks", "arcade layer"),
    ("gui14_041_fps60_transforms", "gui-v14", "60fps transform-only animation", "arcade layer"),
    ("gui14_042_spring_easing", "gui-v14", "Spring easing tokens", "arcade layer"),
    ("gui14_043_page_transitions", "gui-v14", "Smooth page transitions", "arcade layer"),
    ("gui14_044_skeleton_shimmer", "gui-v14", "Skeleton shimmer loading", "arcade layer"),
    ("gui14_045_stagger_cards", "gui-v14", "Staggered card entrances", "arcade layer"),
    ("gui14_046_hover_lift", "gui-v14", "Hover lift game cards", "arcade layer"),
    ("gui14_047_focus_ring_neon", "gui-v14", "Neon focus rings", "arcade layer"),
    ("gui14_048_reduced_motion", "gui-v14", "Reduced-motion respect", "arcade layer"),
    ("gui14_049_contrast_mode", "gui-v14", "High-contrast respect", "arcade layer"),
    ("gui14_050_no_layout_shift", "gui-v14", "No-layout-shift HUD", "arcade layer"),
    ("gui14_051_sprite_coins", "gui-v14", "Sprite coin animations", "arcade layer"),
    ("gui14_052_combo_popups", "gui-v14", "Combo/streak popups", "arcade layer"),
    ("gui14_053_streak_flames", "gui-v14", "Win-streak flame meter", "arcade layer"),
    ("gui14_054_blackjack_burst", "gui-v14", "Blackjack starburst", "arcade layer"),
    ("gui14_055_bust_stamp", "gui-v14", "BUST rubber stamp", "arcade layer"),
    ("gui14_056_push_stamp", "gui-v14", "PUSH stamp", "arcade layer"),
    ("gui14_057_dealer_taunt", "gui-v14", "Dealer speech bubble", "arcade layer"),
    ("gui14_058_shoe_meter", "gui-v14", "Shoe depth meter", "arcade layer"),
    ("gui14_059_bet_stack_visual", "gui-v14", "Bet stack visual height", "arcade layer"),
    ("gui14_060_side_bet_glow", "gui-v14", "Side-bet neon glow", "arcade layer"),
    ("gui14_061_hi_score_table", "gui-v14", "High-score table", "arcade layer"),
    ("gui14_062_personal_best", "gui-v14", "Personal-best marker", "arcade layer"),
    ("gui14_063_record_hud", "gui-v14", "Your record HUD (W-L-P)", "arcade layer"),
    ("gui14_064_hands_hud", "gui-v14", "Hands-played HUD", "arcade layer"),
    ("gui14_065_balance_led", "gui-v14", "Balance LED readout", "arcade layer"),
    ("gui14_066_block_height_led", "gui-v14", "Block-height LED", "arcade layer"),
    ("gui14_067_node_health_dot", "gui-v14", "Node health dot", "arcade layer"),
    ("gui14_068_session_timer", "gui-v14", "Session timer", "arcade layer"),
    ("gui14_069_xp_bar_arcade", "gui-v14", "XP arcade bar", "arcade layer"),
    ("gui14_070_level_badge", "gui-v14", "Player level badge", "arcade layer"),
    ("gui14_071_game_select_grid", "gui-v14", "Game-select arcade grid", "arcade layer"),
    ("gui14_072_cabinet_cards", "gui-v14", "Cabinet-style game cards", "arcade layer"),
    ("gui14_073_coming_soon_cabinet", "gui-v14", "Coming-soon cabinet dimmed", "arcade layer"),
    ("gui14_074_lobby_marquee", "gui-v14", "Lobby marquee title", "arcade layer"),
    ("gui14_075_table_lights", "gui-v14", "Hosted-table status lights", "arcade layer"),
    ("gui14_076_genesis_cabinet", "gui-v14", "Genesis cabinet pinned glow", "arcade layer"),
    ("gui14_077_solo_big_button", "gui-v14", "Big SOLO start button", "arcade layer"),
    ("gui14_078_multi_big_button", "gui-v14", "Big MULTIPLAYER button", "arcade layer"),
    ("gui14_079_invite_coin_slot", "gui-v14", "Invite coin-slot entry", "arcade layer"),
    ("gui14_080_nostr_player_card", "gui-v14", "Nostr player card", "arcade layer"),
    ("gui14_081_one_thumb_dock", "gui-v14", "One-thumb action dock", "arcade layer"),
    ("gui14_082_bottom_tab_arcade", "gui-v14", "Arcade bottom tab bar", "arcade layer"),
    ("gui14_083_safe_area_bezel", "gui-v14", "Safe-area cabinet padding", "arcade layer"),
    ("gui14_084_ipad_split_cabinet", "gui-v14", "iPad split cabinet layout", "arcade layer"),
    ("gui14_085_landscape_table", "gui-v14", "Landscape table fit", "arcade layer"),
    ("gui14_086_portrait_table", "gui-v14", "Portrait one-hand table", "arcade layer"),
    ("gui14_087_swipe_tabs", "gui-v14", "Swipe-friendly tabs", "arcade layer"),
    ("gui14_088_tap_targets_48", "gui-v14", "48px minimum tap targets", "arcade layer"),
    ("gui14_089_install_coach_arcade", "gui-v14", "Install coach arcade card", "arcade layer"),
    ("gui14_090_offline_cabinet", "gui-v14", "Offline cabinet screen", "arcade layer"),
    ("gui14_091_aria_live_wins", "gui-v14", "ARIA live win announcements", "arcade layer"),
    ("gui14_092_keyboard_start", "gui-v14", "Keyboard Enter-to-start", "arcade layer"),
    ("gui14_093_esc_closes_overlays", "gui-v14", "Esc closes overlays", "arcade layer"),
    ("gui14_094_crt_toggle_persist", "gui-v14", "CRT toggle persisted", "arcade layer"),
    ("gui14_095_sound_toggle_persist", "gui-v14", "Sound toggle persisted", "arcade layer"),
    ("gui14_096_attract_toggle", "gui-v14", "Attract mode toggle", "arcade layer"),
    ("gui14_097_skip_start_link", "gui-v14", "Skip start screen link", "arcade layer"),
    ("gui14_098_plain_error_toasts", "gui-v14", "Plain-words error toasts", "arcade layer"),
    ("gui14_099_loading_coin_spinner", "gui-v14", "Coin spinner loading", "arcade layer"),
    ("gui14_100_footer_credit_plate", "gui-v14", "HGX Arcade credit plate", "arcade layer"),
    ("sovereign_100", "sovereign", "100 self-sovereign features (79 live / 21 roadmap, honest)", "/api/sovereign + docs/FEATURES-100-SOVEREIGN.md"),
    ("sovereign_score", "sovereign", "Personal sovereignty score + ladder", "/api/sovereign/score"),
    ("sovereign_timelock_calc", "sovereign", "Timelock CLTV/CSV calculator", "/api/sovereign/timelock"),
    ("sovereign_channel_plan", "sovereign", "LND channel planner reserve/min/fee", "/api/sovereign/channel-plan"),
    ("sovereign_clock", "sovereign", "Halving + supply clock", "/api/sovereign/clock"),
    ("sovereign_address_check", "sovereign", "Address type + hygiene checker", "/api/sovereign/address"),
    ("sovereign_invoice_parse", "sovereign", "BOLT11 invoice parser", "/api/sovereign/invoice"),
    ("sovereign_privacy_grade", "sovereign", "Operator privacy grade", "/api/sovereign/privacy"),
    ("sovereign_checklists", "sovereign", "Backup/dealer/player checklists", "/api/sovereign/checklist"),
    ("sovereign_manifest", "sovereign", "Export manifest SHA-256 hashing", "/api/sovereign/manifest"),
    ("rail16_100", "rail-v16", "100 rail/side watcher features (35 live / 65 roadmap, audit-corrected)", "/api/rail16"),
    ("rail16_odds", "rail-v16", "Rail+side odds/RTP calculator", "/api/rail16"),
    ("rail16_leaderboard", "rail-v16", "Rail/side leaderboard", "/api/rail16"),
    ("rail16_watcher", "rail-v16", "Watcher XP/levels/badges/missions", "/api/rail16"),
    ("rail16_party", "rail-v16", "Watch party codes", "/api/rail16"),
    ("rail16_sentiment", "rail-v16", "Crowd sentiment meter", "/api/rail16"),
    ("rail16_notifications", "rail-v16", "Watcher notification prefs", "/api/rail16"),
    ("rail16_streaks", "rail-v16", "Watcher streaks", "/api/rail16"),
    ("rail16_safety", "rail-v16", "Rail responsible limits/anti-collusion", "/api/rail16"),
    ("rail16_proof", "rail-v16", "Rail proof/flex", "/api/rail16"),
    ("btc17_100","bitcoin-v17","100 Bitcoin-only features (79 live / 21 roadmap, audit-corrected)","/api/bitcoin17"),
    ("btc17_denomination","bitcoin-v17","Sats-only denomination checker","/api/bitcoin17/denomination"),
    ("btc17_supply","bitcoin-v17","Supply/halving scale clock","/api/bitcoin17/supply"),
    ("btc17_scale","bitcoin-v17","Operator scaling planner","/api/bitcoin17/scale"),
    ("btc17_verify","bitcoin-v17","Manifest SHA-256 verification","/api/bitcoin17/verify"),
    ("btc17_no_middleman","bitcoin-v17","No-middleman sovereignty check","/api/bitcoin17/no-middleman"),
    ("btc17_ecosystem","bitcoin-v17","Bitcoin ecosystem stack map","/api/bitcoin17/ecosystem"),
    ("btc17_node","bitcoin-v17","Own Core+LND node gate","/api/bitcoin17"),
    ("btc17_open_source","bitcoin-v17","MIT open source for life charter","/api/bitcoin17"),
    ("btc17_futureproof","bitcoin-v17","Quantum/timelock future-proof roadmap","/api/bitcoin17"),
    ("count18_engine","counting-v18","Card counting + next-card prediction engine (exact composition math)","/api/count18"),
    ("count18_systems","counting-v18","Hi-Lo / KO / Omega II / Wong Halves running+true counts","/api/count18/analyze"),
    ("count18_predict","counting-v18","Exact next-card rank/suit/class probabilities","/api/count18/predict"),
    ("count18_dealer","counting-v18","Exact dealer final-total distribution recursion","/api/count18/dealer"),
    ("count18_ev","counting-v18","Exact stand/hit/double EV over remaining composition","/api/count18/ev"),
    ("count18_insurance","counting-v18","Exact insurance EV vs 1/3 break-even","/api/count18/insurance"),
    ("count18_deviations","counting-v18","Illustrious 18 + Fab Four deviation indices","/api/count18/deviations"),
    ("count18_kelly","counting-v18","Kelly bet ramp from true count (assumptions stated)","/api/count18/ramp"),
    ("count18_calibration","counting-v18","Brier/log-loss prediction calibration scoring","/api/count18/calibrate"),
    ("count18_training","counting-v18","Counting training drills + shoe-tracking tape","/api/count18/train"),
    ("count18_heatmap","counting-v18","Live heat map: next-card rank x suit + stand-EV total x upcard grids","/api/count18/heatmap"),
    ("count18_live_outcomes","counting-v18","Live % chance of every outcome/action/next card/dealer bust/BJ/side/rail","/api/count18/heatmap"),
    ("count18_live_ui","counting-v18","Real-time heatmap UI auto-refreshing in lobby for viewers/guests/players/bettors","lobby#count18"),
    # --- end v14 GUI-100 ---
    # --- v14.1 simple lobby + widgets (plain words, user-friendly) ---
    ("lobby_simple_hero", "lobby-v14.1", "Simple lobby front door: one hero, PLAY SOLO / PLAY TABLE", "lobby"),
    ("lobby_next_step", "lobby-v14.1", "One clear next step, always shown", "lobby"),
    ("lobby_first_time_guide", "lobby-v14.1", "First-time plain-words guidance, dismissible", "lobby"),
    ("lobby_widget_grid", "lobby-v14.1", "Advanced features as a widget dashboard grid", "lobby"),
    ("lobby_widget_drag_order", "lobby-v14.1", "Drag or move widgets up/down to reorder", "lobby"),
    ("lobby_widget_hide_show", "lobby-v14.1", "Hide widgets and bring them back from the tray", "lobby"),
    ("lobby_widget_sizes", "lobby-v14.1", "Widget sizes: normal / wide / full", "lobby"),
    ("lobby_widget_collapse", "lobby-v14.1", "Collapse widgets with labeled Show/Hide details", "lobby"),
    ("lobby_widget_layout_persist", "lobby-v14.1", "Widget layout persisted on device (localStorage)", "lobby"),
    ("lobby_widget_live_data", "lobby-v14.1", "Widgets show live data from existing APIs", "lobby"),
    ("lobby_widget_plain_words", "lobby-v14.1", "Plain-words widget titles, jargon explained", "lobby"),
    ("lobby_widget_labeled_buttons", "lobby-v14.1", "Every control labeled, no mystery icons", "lobby"),
    ("lobby_widget_thumb_targets", "lobby-v14.1", "Big thumb targets on every lobby control", "lobby"),
    ("lobby_widget_responsive", "lobby-v14.1", "Mobile stack, iPad 2-col, desktop 3-col dashboard", "lobby"),
]
FEATURE_REGISTRY += [
    ("spec19_100", "spectator-v19", "100 spectator features (84 live / 16 roadmap, honest)", "/api/spectator19"),
    ("spec19_delayed_view", "spectator-v19", "Delayed hole-card-hidden spectator snapshot", "/api/spectator19/view"),
    ("spec19_anti_collusion", "spectator-v19", "Anti-collusion redaction + aggregate rail", "/api/spectator19/audit"),
    ("spec19_replay", "spectator-v19", "Settled hand replay timeline + proof", "/api/spectator19/replay"),
    ("spec19_replays", "spectator-v19", "Recent settled replay list", "/api/spectator19/replays"),
    ("spec19_share_card", "spectator-v19", "Sats-only replay share card", "/api/spectator19/replay"),
    ("spec19_etiquette", "spectator-v19", "Rail etiquette prompts, exits open", "/api/spectator19/etiquette"),
    ("spec19_accessibility", "spectator-v19", "Narration, colour+number, keyboard rail", "lobby#spectator19"),
    ("spec19_lobby_preview", "spectator-v19", "Lobby spectator preview", "lobby#spectator19"),
    ("spec19_table_rail", "spectator-v19", "Table spectator rail panel", "table#spectator19"),
    ("op20_rehearsal_kit", "operator-v20", "Sovereign operator rehearsal kit (signet/testnet)", "/api/operator20"),
    ("op20_simulated_drill", "operator-v20", "Simulated SCB/seed restore drill, honestly labelled", "/api/operator20/drill"),
    ("op20_network_guard", "operator-v20", "Rehearsal network guard (mainnet refused)", "/api/operator20/network"),
    ("op20_macaroon_scope", "operator-v20", "Least-privilege macaroon permission check", "/api/operator20/macaroon"),
    ("op20_kill_switch", "operator-v20", "Real-sats kill switch (both gates required)", "/api/operator20"),
    ("op20_reconcile", "operator-v20", "Ledger vs cashier reconciliation, zero drift", "/api/operator20/reconcile"),
    ("op20_announcement", "operator-v20", "Unsigned Nostr rehearsal announcement draft", "/api/operator20/announcement"),
    ("op20_watchtower", "operator-v20", "Watchtower rehearsal step documented", "docs/V20-OPERATOR-REHEARSAL.md"),
    ("op20_monitoring", "operator-v20", "Monitoring/alerts + incident runbook", "docs/V20-OPERATOR-REHEARSAL.md"),
    ("op20_no_secrets", "operator-v20", "No secrets in git/issues; hashes only", "docs/V20-OPERATOR-REHEARSAL.md"),
]
FEATURE_REGISTRY.append(("quality_audit_score","platform","Operator Quality Audit + Health + Uptime Score","/api/audit"))
assert len(FEATURE_REGISTRY) >= 100, len(FEATURE_REGISTRY)
assert len({f[0] for f in FEATURE_REGISTRY}) == len(FEATURE_REGISTRY)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Structured JSON request log (feature: structured_logs).
        # On when STRUCTURED_LOG=1 or stdout is a terminal; quiet when
        # piped (tests/CI) so a full pipe can never stall the table.
        if os.environ.get("STRUCTURED_LOG") == "1" or \
                sys.stdout.isatty():
            # Fixed-shape log only: no IP, path, query or headers logged
            # (CodeQL clear-text logging; tokens can ride in URLs).
            _code = args[-1] if args and str(args[-1]).isdigit() else 0
            print(json.dumps({"ts": int(time.time()),
                              "event": "http", "code": int(_code)}),
                  flush=True)

    def send_response(self, code, message=None):
        _REQUEST_COUNT[0] += 1
        self._request_id = secrets.token_hex(8)
        self._status = code
        super().send_response(code, message)

    def end_headers(self):
        # Security + request-id + rate-limit headers on every response.
        self.send_header("X-Request-Id", getattr(self, "_request_id", "-"))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        # frame-ancestors: own origin + the GitHub Pages website may embed
        # the playable fake-sats table; nobody else.
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; img-src 'self' data:; "
                         "style-src 'self' 'unsafe-inline'; "
                         "script-src 'self' 'unsafe-inline'; "
                         "connect-src 'self' ws: wss:; "
                         "frame-ancestors 'self' "
                         "https://basementjarvisunleashed-a11y.github.io")
        self.send_header("X-RateLimit-Limit", "600")
        self.send_header("X-RateLimit-Window", "60")
        super().end_headers()

    def send_bytes(self, body, content_type, status=200, filename=None):
        # Header values are allowlist-sanitised: no CR/LF, quotes or
        # separators can reach a response header (response splitting).
        safe_type = "".join(ch for ch in str(content_type)
                            if ch.isalnum() or ch in "/.+;-= ")
        self.send_response(status)
        self.send_header("Content-Type", safe_type or "application/octet-stream")
        self.send_header("Content-Length", str(len(body)))
        if filename:
            safe_name = "".join(ch for ch in str(filename)
                                if ch.isalnum() or ch in "._-")[:80] \
                or "download"
            self.send_header("Content-Disposition",
                             f'attachment; filename="{safe_name}"')
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, obj, status=200):
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for cookie in getattr(self, "_pending_cookies", []):
            if "\r" in cookie or "\n" in cookie or \
                    not cookie.startswith(("hgx_session=", "hgx_guest=")) or \
                    "HttpOnly" not in cookie or "Secure" not in cookie:
                continue  # never emit an unvalidated cookie header
            self.send_header("Set-Cookie", cookie)
        self._pending_cookies = []
        self.end_headers()
        self.wfile.write(body)

    def queue_auth_cookies(self, result):
        # Any result carrying a fresh token also sets it as an
        # HttpOnly cookie, so browsers never store tokens in
        # localStorage. Non-browser API clients may still use the
        # token from the JSON body / headers.
        if not isinstance(result, dict):
            return
        pending = getattr(self, "_pending_cookies", [])
        if result.get("session_token"):
            pending.append(_auth_cookie(
                self, "hgx_session", result["session_token"],
                30 * 24 * 3600))
            pending.append(_auth_cookie(self, "hgx_guest", "", 0))
        elif result.get("guest_token"):
            pending.append(_auth_cookie(
                self, "hgx_guest", result["guest_token"],
                180 * 24 * 3600))
        self._pending_cookies = pending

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
                             "/api/tournament", "/api/odds",
                             "/api/stats/history",
                             "/api/stats/replay", "/api/nostr") and \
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
                elif path == "/api/rail16":
                    q=parse_qs(urlparse(self.path).query)
                    self.send_json(rail16_lib.features(q.get("category",[None])[0],q.get("status",[None])[0]))
                elif path.startswith("/api/rail16/"):
                    q=parse_qs(urlparse(self.path).query); g=lambda k,d="":q.get(k,[d])[0]
                    sub=path.rsplit("/",1)[-1]
                    with db() as c:
                        rows=[dict(r) for r in c.execute("SELECT bettor,status,amount,payout,pick,ts,currency,seat_index FROM rail_bets ORDER BY id DESC LIMIT 500").fetchall()]; me=current_player(self,c)
                    if sub=="odds": self.send_json(rail16_lib.odds(int(g("stake","100"))))
                    elif sub=="leaderboard": self.send_json(rail16_lib.leaderboard(rows,g("kind","rail"),bettor=me))
                    elif sub=="watcher": self.send_json(rail16_lib.watcher(rows,int(g("rounds","0")),bettor=me))
                    elif sub=="party": self.send_json(rail16_lib.party(g("host","guest")))
                    elif sub=="sentiment": self.send_json(rail16_lib.sentiment(rows))
                    else: self.send_json({"error":"unknown rail16 endpoint"},404)
                elif path == "/api/bitcoin17":
                    q=parse_qs(urlparse(self.path).query)
                    self.send_json(bitcoin17_lib.features(q.get("category",[None])[0],q.get("status",[None])[0]))
                elif path.startswith("/api/bitcoin17/"):
                    q=parse_qs(urlparse(self.path).query); g=lambda k,d="":q.get(k,[d])[0]
                    sub=path.rsplit("/",1)[-1]
                    if sub=="denomination": self.send_json(bitcoin17_lib.denomination(g("text")))
                    elif sub=="supply": self.send_json(bitcoin17_lib.supply(int(g("height","980501"))))
                    elif sub=="scale": self.send_json(bitcoin17_lib.scale_plan(int(g("players","100"))))
                    elif sub=="verify": self.send_json(bitcoin17_lib.verify_manifest({"sample":g("text","21sats")}))
                    elif sub=="no-middleman": self.send_json(bitcoin17_lib.no_middleman({k:g(k) in ("1","true") for k in ("own_core","own_lnd","own_keys","own_table","open_source")}))
                    elif sub=="ecosystem": self.send_json(bitcoin17_lib.ecosystem())
                    else: self.send_json({"error":"unknown bitcoin17 endpoint"},404)
                elif path == "/api/count18":
                    self.send_json(counting18_lib.features())
                elif path.startswith("/api/count18/"):
                    q=parse_qs(urlparse(self.path).query); g=lambda k,d="":q.get(k,[d])[0]
                    sub=path.rsplit("/",1)[-1]
                    try:
                        seen=g("seen"); decks=int(g("decks","6"))
                        hand=[h for h in g("hand").replace(",", " ").split() if h] or None
                        up=g("dealer") or None
                        if sub=="analyze": self.send_json(counting18_lib.analyze(seen,decks,hand,up,int(g("bankroll","210000"))))
                        elif sub=="counts": self.send_json(counting18_lib.counts(seen,decks))
                        elif sub=="predict": self.send_json(counting18_lib.predict_next(seen,decks))
                        elif sub=="dealer": self.send_json(counting18_lib.dealer_distribution(seen,decks,up or "6",g("h17") in ("1","true")))
                        elif sub=="ev": self.send_json(counting18_lib.ev(seen,decks,tuple(hand or ("10","6")),up or "10"))
                        elif sub=="insurance": self.send_json(counting18_lib.insurance(seen,decks))
                        elif sub=="deviations": self.send_json(counting18_lib.deviations(float(g("tc","0")),hand,up))
                        elif sub=="ramp": self.send_json(counting18_lib.bet_ramp(float(g("tc","0")),int(g("bankroll","210000"))))
                        elif sub=="calibrate": self.send_json(counting18_lib.self_calibration(int(g("seed","21")),decks,int(g("draws","200"))))
                        elif sub=="train": self.send_json(counting18_lib.train(int(g("seed","21")),decks,int(g("cards","12"))))
                        elif sub=="tape": self.send_json(counting18_lib.shoe_history(seen,decks))
                        elif sub=="heatmap": self.send_json(counting18_lib.heatmap(seen,decks,hand,up))
                        elif sub=="segments": self.send_json(counting18_lib.segment_analysis(seen,decks,int(g("segment","26"))))
                        elif sub=="ace-sequence": self.send_json(counting18_lib.ace_sequence(g("keys"),int(g("since","0")),decks,int(g("seen_aces","0"))))
                        else: self.send_json({"error":"unknown count18 endpoint"},404)
                    except (ValueError,TypeError) as e:
                        self.send_json({"error":str(e)},400)
                elif path == "/api/spectator19":
                    q=parse_qs(urlparse(self.path).query)
                    self.send_json(spectator19_lib.features(q.get("category",[None])[0],q.get("status",[None])[0]))
                elif path.startswith("/api/spectator19/"):
                    q=parse_qs(urlparse(self.path).query); g=lambda k,d="":q.get(k,[d])[0]
                    sub=path.rsplit("/",1)[-1]
                    try:
                        with db() as c:
                            me=current_player(self,c)
                            if sub=="view": self.send_json(spectator19_view(c,me))
                            elif sub=="replays": self.send_json(spectator19_replays(c,int(g("limit","20"))))
                            elif sub=="replay": self.send_json(spectator19_replay(c,g("hand_id"),me))
                            elif sub=="etiquette": self.send_json({"etiquette":spectator19_lib.ETIQUETTE})
                            elif sub=="audit": self.send_json(spectator19_audit(c,me))
                            else: self.send_json({"error":"unknown spectator19 endpoint"},404)
                    except (ValueError,TypeError) as e:
                        self.send_json({"error":str(e)},400)
                elif path == "/api/operator20" or path.startswith("/api/operator20/"):
                    q=parse_qs(urlparse(self.path).query); g=lambda k,d="":q.get(k,[d])[0]
                    sub=path.rsplit("/",1)[-1] if "/" in path[1:] else ""
                    try:
                        if path == "/api/operator20":
                            self.send_json(operator20_lib.status(ALLOW_REAL_SATS, False))
                        elif sub=="drill": self.send_json(operator20_lib.simulated_drill())
                        elif sub=="network": self.send_json(operator20_lib.check_network(g("name","signet")))
                        elif sub=="macaroon": self.send_json(operator20_lib.check_macaroon_perms(g("perms").split(",") if g("perms") else []))
                        elif sub=="reconcile": self.send_json(operator20_lib.reconcile(g("ledger","0"),g("cashier","0")))
                        elif sub=="announcement": self.send_json(operator20_lib.announcement_payload(g("table","21 Sats"),g("network","signet"),g("height","0")))
                        else: self.send_json({"error":"unknown operator20 endpoint"},404)
                    except (ValueError,TypeError) as e:
                        self.send_json({"error":str(e)},400)
                elif path == "/api/features":
                    with db() as c:
                        result = features_matrix(c)
                        c.commit()
                    self.send_json(result)
                elif path == "/api/sovereign":
                    self.send_json(sovereign_lib.features(
                        parse_qs(urlparse(self.path).query).get("category",[None])[0],
                        parse_qs(urlparse(self.path).query).get("status",[None])[0]))
                elif path.startswith("/api/sovereign/"):
                    q = parse_qs(urlparse(self.path).query)
                    g = lambda k,d="": q.get(k,[d])[0]
                    flags = {k: g(k) in ("1","true","yes") for k in
                             ("own_core","own_lnd","own_nostr_keys","own_relay",
                              "watchtower","fedimint_guardian","btcpay","tor",
                              "backups","own_node","no_kyc","cashu_fedimint",
                              "address_hygiene")}
                    sub = path.rsplit("/",1)[-1]
                    if sub == "ladder": self.send_json(sovereign_lib.ladder())
                    elif sub == "score": self.send_json(sovereign_lib.score(flags))
                    elif sub == "privacy": self.send_json(sovereign_lib.privacy(flags))
                    elif sub == "timelock": self.send_json(sovereign_lib.timelock(
                        g("blocks") or None, g("days") or None, g("height") or None))
                    elif sub == "channel-plan": self.send_json(sovereign_lib.channel_plan(
                        int(g("capacity","150000")), float(g("fee_sat_vb","2"))))
                    elif sub == "fees": self.send_json(sovereign_lib.fees(int(g("vbytes","170"))))
                    elif sub == "clock": self.send_json(sovereign_lib.clock(int(g("height","980501"))))
                    elif sub == "address": self.send_json(sovereign_lib.address(g("address")))
                    elif sub == "invoice": self.send_json(sovereign_lib.invoice(g("invoice")))
                    elif sub == "checklist": self.send_json(sovereign_lib.checklist(g("name","backup")))
                    elif sub == "manifest": self.send_json(sovereign_lib.manifest(
                        {"table":"genesis","version":VERSION}))
                    elif sub == "verify-chain":
                        raw=g("entries")
                        if raw:
                            try: self.send_json(sovereign_lib.verify_chain_payload(raw))
                            except ValueError as e: self.send_json({"error":str(e)},400)
                        else:
                            with db() as c: self.send_json(verify_chains(c))
                    else: self.send_json({"error":"unknown sovereign endpoint"}, 404)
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

                elif path in ("/gui", "/gui.html"):
                    # v14 GUI-100 era: additive alternative table surface.
                    # Same HttpOnly-cookie auth, same /api/* contract as
                    # /blackjack; does not replace the arcade index.html.
                    body = STATIC_GUI.read_bytes()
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
                        b'viewBox="0 0 512 512"><defs><radialGradient id="g" '
                        b'cx="35%" cy="28%" r="85%"><stop offset="0%" '
                        b'stop-color="#ffd9a0"/><stop offset="52%" '
                        b'stop-color="#f7931a"/><stop offset="100%" '
                        b'stop-color="#b96a08"/></radialGradient></defs>'
                        b'<rect width="512" height="512" rx="112" '
                        b'fill="#0b0b0e"/><circle cx="256" cy="256" r="176" '
                        b'fill="url(#g)"/><circle cx="256" cy="256" r="176" '
                        b'fill="none" stroke="#ffd9a0" stroke-width="10" '
                        b'opacity=".65"/><text x="256" y="348" font-size="252" '
                        b'font-weight="900" text-anchor="middle" fill="#ffffff" '
                        b'font-family="Arial" transform="rotate(-8 256 256)">'
                        b'&#8383;</text></svg>', "image/svg+xml")
                elif path in ("/icon-180.png", "/icon-192.png",
                              "/icon-512.png", "/icon-maskable-512.png",
                              "/favicon-32.png", "/apple-touch-icon.png"):
                    _digits = "".join(
                        ch for ch in path if ch.isdigit())
                    size = {"180": 180, "192": 192, "512": 512,
                            "32": 32}.get(_digits, 180)
                    self.send_bytes(_coin_png(
                        size, size, maskable="maskable" in path),
                        "image/png")
                elif path.startswith("/splash/") and \
                        path.endswith(".png"):
                    _dims = path[len("/splash/"):-len(".png")] \
                        .split("x")
                    if len(_dims) != 2 or not all(
                            d.isdigit() and len(d) <= 5 for d in _dims):
                        raise ValueError("unknown splash size")
                    _w, _h = int(_dims[0]), int(_dims[1])
                    if (_w, _h) not in SPLASH_SIZES and \
                            (_h, _w) not in SPLASH_SIZES:
                        raise ValueError("unknown splash size")
                    self.send_bytes(_coin_png(_w, _h), "image/png")
                elif path == "/api/ios":
                    self.send_json(ios_info())
                elif path == "/api/push/vapid":
                    with db() as c:
                        _d, pub = vapid_keys(c)
                    self.send_json({"public_key": _b64u(pub),
                                    "note": "installed app + HTTPS only"})
                elif path == "/manifest.webmanifest":

                    self.send_json({
                        "name": "HGX Arcade - 21 Sats Bitcoin Games",
                        "short_name": "HGX Arcade",
                        "description": "NIP + Bitcoin games on the dealer "
                        "laptop: Lightning, Cashu, Fedimint, Nostr, "
                        "SHA-256 proof.",
                        "id": "/", "start_url": "/", "scope": "/",
                        "display": "standalone", "orientation": "any",
                        "lang": "en", "dir": "ltr",
                        "categories": ["games", "entertainment", "finance"],
                        "background_color": "#060607",
                        "theme_color": "#0b0b0e",
                        "icons": [
                            {"src": "/icon-192.png", "sizes": "192x192",
                             "type": "image/png", "purpose": "any"},
                            {"src": "/icon-512.png", "sizes": "512x512",
                             "type": "image/png", "purpose": "any"},
                            {"src": "/icon-maskable-512.png",
                             "sizes": "512x512", "type": "image/png",
                             "purpose": "maskable"},
                            {"src": "/favicon.svg", "sizes": "any",
                             "type": "image/svg+xml", "purpose": "any"}],
                        "shortcuts": [
                            {"name": "Play solo vs dealer",
                             "url": "/blackjack?solo=1"},
                            {"name": "Games lobby", "url": "/"},
                            {"name": "Wallet / cashier",
                             "url": "/blackjack#cashier"}]})
                elif path == "/sw.js":
                    self.send_bytes(
                        ("const C='hgx-arcade-v13';"
                         "const SHELL=['/','/blackjack','/offline',"
                         "'/icon-180.png','/icon-192.png','/favicon.svg',"
                         "'/manifest.webmanifest'];"
                         "self.addEventListener('install',e=>{e.waitUntil("
                         "caches.open(C).then(c=>c.addAll(SHELL))"
                         ".then(()=>self.skipWaiting()))});"
                         "self.addEventListener('activate',e=>{e.waitUntil("
                         "caches.keys().then(ks=>Promise.all(ks.filter("
                         "k=>k!==C).map(k=>caches.delete(k))))"
                         ".then(()=>self.clients.claim()))});"
                         "self.addEventListener('fetch',e=>{"
                         "const u=new URL(e.request.url);"
                         "if(e.request.method!=='GET')return;"
                         "if(u.pathname.startsWith('/api/'))return;"
                         "e.respondWith(caches.match(e.request).then(hit=>{"
                         "const net=fetch(e.request).then(r=>{"
                         "if(r.ok){const cp=r.clone();caches.open(C)"
                         ".then(c=>c.put(e.request,cp));}return r;})"
                         ".catch(()=>hit||caches.match('/offline'));"
                         "return hit||net;}))});"
                         "self.addEventListener('push',e=>{let d={};"
                         "try{d=e.data.json()}catch(_){d={body:e.data&&"
                         "e.data.text()}}e.waitUntil(self.registration."
                         "showNotification(d.title||'HGX Arcade',"
                         "{body:d.body||'',icon:'/icon-192.png',"
                         "badge:'/icon-192.png',data:{url:d.url||"
                         "'/blackjack'}}))});"
                         "self.addEventListener('notificationclick',e=>{"
                         "e.notification.close();e.waitUntil(clients."
                         "matchAll({type:'window'}).then(cs=>{"
                         "const u=e.notification.data.url;"
                         "for(const c of cs){if('focus'in c){c.navigate(u);"
                         "return c.focus();}}return clients.openWindow(u);"
                         "}))});").encode(),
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
                        "version": VERSION, "release": RELEASE_VERSION, "beta": False, "table_name": TABLE_NAME,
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
                        "version": VERSION, "release": RELEASE_VERSION, "beta": False,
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
                        "table_config": state["table_config"],
                        "feature_registry_count": len(FEATURE_REGISTRY),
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
                elif path == "/api/audit":
                    with db() as c:
                        self.send_json(quality_audit(c))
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
                elif path == "/api/nostr":
                    with db() as c:
                        self.send_json(nostr_compliance(c))
                elif path == "/api/nostr/profile":
                    q = parse_qs(urlparse(self.path).query)
                    with db() as c:
                        result = nostr_profile(c, q.get("pubkey", q.get("npub", [""]))[0],
                                               refresh=q.get("refresh", [""])[0] == "1")
                        c.commit()
                    self.send_json(result)
                elif path == "/api/nostr/badges":
                    with db() as c:
                        self.send_json(nostr_badges(c, current_player(self, c)))
                elif path == "/api/nostr/registry/discover":
                    with db() as c:
                        result = nostr_registry_discover(c); c.commit()
                    self.send_json(result)
                elif path == "/api/nostr/login/nip46/status":
                    q = parse_qs(urlparse(self.path).query)
                    _st = nip46_status(q.get("pending_id", [""])[0])
                    if isinstance(_st.get("result"), dict):
                        self.queue_auth_cookies(_st["result"])
                    self.send_json(_st)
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
                elif path == "/api/odds":
                    self.send_json(side_bet_odds())
                elif path == "/api/stats/history":
                    q = parse_qs(urlparse(self.path).query)
                    with db() as c:
                        self.send_json(stats_history(
                            c, current_player(self, c),
                            q.get("limit", ["200"])[0]))
                elif path == "/api/stats/replay":
                    q = parse_qs(urlparse(self.path).query)
                    with db() as c:
                        self.send_json(stats_replay(
                            c, q.get("hand_id", [None])[0]))
                elif path == "/api/proof/drawer":
                    with db() as c:
                        self.send_json(proof_drawer(
                            c, current_player(self, c)))
                elif path == "/api/responsible":
                    with db() as c:
                        self.send_json(responsible_dashboard(
                            c, current_player(self, c)))
                elif path == "/api/vip":
                    with db() as c:
                        self.send_json(vip_view(
                            c, current_player(self, c)))
                elif path == "/api/solo/autoplay/status":
                    with db() as c:
                        self.send_json({"autoplay": _autoplay_status(
                            c, current_player(self, c))})
                elif path == "/api/infinite":
                    with db() as c:
                        self.send_json({"infinite": infinite_public(
                            c, current_player(self, c))})
                elif path == "/api/table-config":
                    with db() as c:
                        self.send_json({"table_config": table_config(c)})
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
                if session_signer(self, c) == "readonly" and path not in (
                        "/api/nostr/logout", "/api/nostr/profile"):
                    raise PermissionError(
                        "read-only npub cannot move money or play; "
                        "log in with a signer (NIP-07/46/55)")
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
                    if _cookie(self, "hgx_session") and \
                            player != GUEST and \
                            not str(player).startswith("guest:"):
                        result = {"authenticated": True,
                                  "player": player,
                                  "balances": balances(c, player)}
                    elif _cookie(self, "hgx_guest") and \
                            str(player).startswith("guest:"):
                        result = {"guest_token":
                                  _cookie(self, "hgx_guest"),
                                  "player": player, "existing": True,
                                  "balances": balances(c, player)}
                    else:
                        result = create_guest_token(c)
                elif path == "/api/session/handoff":
                    result = session_handoff_create(c, player)
                elif path == "/api/session/redeem":
                    result = session_handoff_redeem(c, body.get("code"))
                elif path == "/api/push/subscribe":
                    result = push_subscribe(c, player,
                                            body.get("subscription"))
                elif path == "/api/push/unsubscribe":
                    ep = str(body.get("endpoint") or "")
                    c.execute("DELETE FROM kv WHERE key=?",
                              ("push_sub:" + hashlib.sha256(
                                  ep.encode()).hexdigest(),))
                    result = {"ok": True}
                elif path == "/api/push/test":
                    result = push_notify(c, player, "HGX Arcade",
                                         "Push is working, sir.")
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
                        self.headers.get("X-Guest-Token", "") or
                        _cookie(self, "hgx_guest"))
                elif path == "/api/nostr/logout":
                    token = self.headers.get("X-Session-Token", "") or \
                        _cookie(self, "hgx_session")
                    self._pending_cookies = [_auth_cookie(
                        self, "hgx_session", "", 0)]
                    c.execute("DELETE FROM sessions WHERE token_hash=?",
                              (hashlib.sha256(token.encode()).hexdigest(),))
                    result = {"ok": True}
                elif path == "/api/seat":
                    take_seat(c, body.get("bet"), body.get("currency", "play"),
                              player, body.get("side_pairs", 0),
                              body.get("side_21_3", 0),
                              side_bets=body.get("side_bets"))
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
                         body.get("side_pairs", 0), body.get("side_21_3", 0),
                         side_bets=body.get("side_bets"))
                    result = public_state(c, player)
                elif path == "/api/chat":
                    result = post_chat(c, body.get("text"), player)
                    try:
                        result["nostr"] = nostr_chat_publish(
                            c, body.get("text", ""), _short_label(player, c))
                    except Exception as e:
                        result["nostr"] = {"published": False, "error": str(e)[:120]}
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
                    # bet omitted/null = REBET; hands=[bets] = 1-5
                    # hands; rebet_multiplier=2 = 2x REBET
                    solo_deal(c, body.get("bet"),
                              body.get("currency", "play"), player,
                              body.get("side_pairs", 0),
                              body.get("side_21_3", 0),
                              side_bets=body.get("side_bets"),
                              hands=body.get("hands"),
                              rebet_multiplier=body.get(
                                  "rebet_multiplier", 1))
                    result = public_state(c, player)
                elif path == "/api/solo/action":
                    solo_action(c, body.get("action", ""), player)
                    result = public_state(c, player)
                elif path == "/api/deal-now":
                    result = deal_now(c, player,
                                      dealer=dealer_ok(self))
                    result["state"] = public_state(c, player)
                elif path == "/api/timeout-decision":
                    result = honest_decision(
                        c, force=bool(body.get("force"))
                        and dealer_ok(self))
                    result["state"] = public_state(c, player)
                elif path == "/api/pre-decision":
                    result = queue_pre_decision(
                        c, body.get("action"), player,
                        clear=bool(body.get("clear")))
                elif path == "/api/auto-settings":
                    result = set_auto_settings(c, body, player)
                    apply_auto_decisions(c)
                    result["state"] = public_state(c, player)
                elif path == "/api/client-seed":
                    result = set_client_seed(c, body.get("seed"), player)
                elif path == "/api/infinite/bet":
                    result = {"infinite": infinite_bet(
                        c, body.get("bet"), body.get("currency", "play"),
                        player, body.get("side_pairs", 0),
                        body.get("side_21_3", 0),
                        side_bets=body.get("side_bets"))}
                elif path == "/api/infinite/deal":
                    result = {"infinite": infinite_deal(
                        c, player, dealer=dealer_ok(self))}
                elif path == "/api/infinite/decide":
                    result = {"infinite": infinite_decide(
                        c, body.get("action", ""), player)}
                elif path == "/api/infinite/timeout":
                    result = infinite_timeout(
                        c, force=bool(body.get("force"))
                        and dealer_ok(self))
                elif path == "/api/dealer/table-config":
                    require_dealer(self)
                    result = set_table_config(
                        c, tier=body.get("tier"),
                        variant=body.get("variant"))
                elif path == "/api/dealer/promo/fund":
                    require_dealer(self)
                    result = promo_fund(c, body.get("amount"),
                                        body.get("currency", "play"))
                elif path == "/api/responsible/limits":
                    result = set_responsible_limits(
                        c, body.get("limits") or body, player)
                elif path == "/api/responsible/timeout":
                    result = set_timeout(c, hours=body.get("hours"),
                                         days=body.get("days"),
                                         player=player)
                elif path == "/api/responsible/reality-ack":
                    result = reality_ack(
                        c, player, interval_min=body.get("interval_min"))
                elif path == "/api/responsible/session-reset":
                    result = session_reset(c, player)
                elif path == "/api/vip/claim":
                    result = vip_claim(c, body.get("currency", "play"),
                                       player)
                elif path == "/api/solo/autoplay/start":
                    result = autoplay_start(c, body, player)
                elif path == "/api/solo/autoplay/stop":
                    result = autoplay_stop(c, player)
                elif path == "/api/nostr/login/readonly":
                    result = nostr_readonly_login(c, body.get("npub") or body.get("pubkey"))
                elif path == "/api/nostr/login/nip46":
                    result = nip46_start(c, body.get("bunker_uri") or body.get("uri"),
                                         body.get("guest_token", "") or
                                         _cookie(self, "hgx_guest"))
                elif path == "/api/nostr/login/nip55":
                    result = nip55_intent(c, body.get("callback", ""))
                elif path == "/api/nostr/dm-invite":
                    result = nostr_dm_invite(c, body.get("to") or body.get("npub"),
                                             body.get("invite_code", ""),
                                             body.get("message", ""))
                elif path == "/api/nostr/badges/publish":
                    result = publish_badges(c, player)
                elif path == "/api/nostr/standings/publish":
                    result = publish_standings_event(c, body.get("window", "week"),
                                                     body.get("currency", "play"))
                elif path == "/api/nostr/proof/publish":
                    result = publish_proof_event(c)
                elif path == "/api/nostr/registry/publish":
                    require_dealer(self)
                    result = nostr_registry_publish(c)
                elif path == "/api/nostr/queue/flush":
                    result = flush_nostr_queue(c)
                elif path == "/api/nostr/chat":
                    result = nostr_chat_publish(c, body.get("text", ""),
                                                _short_label(player, c))
                elif path == "/api/nostr/zap":
                    result = nostr_zap(c, body.get("to") or body.get("npub"),
                                       body.get("amount"), body.get("lud16", ""),
                                       body.get("comment", ""), player)
                elif path == "/api/nostr/nutzap":
                    result = nostr_nutzap(c, body.get("to") or body.get("npub"),
                                          body.get("proofs"), body.get("mint_url", ""),
                                          body.get("comment", ""))
                elif path == "/api/nostr/presence":
                    result = nostr_presence(c, body.get("event"))
                elif path == "/api/nostr/event":
                    result = nostr_submit_signed(c, body.get("event"))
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
            self.queue_auth_cookies(result)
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
    print("21 Sats listening (lobby=/ table=/blackjack)", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
