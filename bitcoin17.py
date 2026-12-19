#!/usr/bin/env python3
"""21 Sats v17 - 100 Bitcoin-only features. live=code/policy exists; roadmap=designed not live.

Live/roadmap labels are kept consistent with sovereign.py: pruned-node path,
multisig/inheritance designs are roadmap in both modules.
"""
import hashlib, hmac, math, re
FEATURES=[
 ("btc17_001",'bitcoin-only','Sats-only denomination everywhere','live',"/api/bitcoin17"),
 ("btc17_002",'bitcoin-only','No fiat balances or pricing','live',"/api/bitcoin17"),
 ("btc17_003",'bitcoin-only','No altcoin deposits','live',"/api/bitcoin17"),
 ("btc17_004",'bitcoin-only','No stablecoin rails','live',"/api/bitcoin17"),
 ("btc17_005",'bitcoin-only','Play sats clearly separated from real sats','live',"/api/bitcoin17"),
 ("btc17_006",'bitcoin-only','21,000 free play sats welcome','live',"/api/bitcoin17"),
 ("btc17_007",'bitcoin-only','Bet limits denominated in sats','live',"/api/bitcoin17"),
 ("btc17_008",'bitcoin-only','Jackpot denominated in sats','live',"/api/bitcoin17"),
 ("btc17_009",'bitcoin-only','Tips in sats','live',"/api/bitcoin17"),
 ("btc17_010",'bitcoin-only','Donations to development in sats','live',"/api/bitcoin17"),
 ("btc17_011",'node','Dealer runs own Bitcoin Core','live',"/api/bitcoin17"),
 ("btc17_012",'node','Core sync gate for real sats','live',"/api/bitcoin17"),
 ("btc17_013",'node','Block-height named games','live',"/api/bitcoin17"),
 ("btc17_014",'node','Mempool tip in proof','live',"/api/bitcoin17"),
 ("btc17_015",'node','Own mempool explorer link','live',"/api/bitcoin17"),
 ("btc17_016",'node','Tor-only Core peering option','roadmap',"/api/bitcoin17"),
 ("btc17_017",'node','Pruned-node operator path','roadmap',"/api/bitcoin17"),
 ("btc17_018",'node','Full-node verification of deposits','live',"/api/bitcoin17"),
 ("btc17_019",'node','Node health in operator score','live',"/api/bitcoin17"),
 ("btc17_020",'node','One-command install, play sats first (node stack is operator-run)','live',"/api/bitcoin17"),
 ("btc17_021",'lightning-scale','Dealer runs own LND','live',"/api/bitcoin17"),
 ("btc17_022",'lightning-scale','Lightning deposit invoices','live',"/api/bitcoin17"),
 ("btc17_023",'lightning-scale','Lightning withdrawals never gated','live',"/api/bitcoin17"),
 ("btc17_024",'lightning-scale','Channel planner reserve/min/fee','live',"/api/bitcoin17"),
 ("btc17_025",'lightning-scale','Inbound liquidity planner','live',"/api/bitcoin17"),
 ("btc17_026",'lightning-scale','Watchtower client guidance','live',"/api/bitcoin17"),
 ("btc17_027",'lightning-scale','Watchtower server guidance','live',"/api/bitcoin17"),
 ("btc17_028",'lightning-scale','Hold-invoice escrow design','roadmap',"/api/bitcoin17"),
 ("btc17_029",'lightning-scale','BOLT11 invoice parser','live',"/api/bitcoin17"),
 ("btc17_030",'lightning-scale','BOLT12 offers','roadmap',"/api/bitcoin17"),
 ("btc17_031",'custody','Seed never asked or recorded','live',"/api/bitcoin17"),
 ("btc17_032",'custody','Watch-only xpub BTCPay','live',"/api/bitcoin17"),
 ("btc17_033",'custody','Sparrow cold wallet path','live',"/api/bitcoin17"),
 ("btc17_034",'custody','Multisig treasury design','roadmap',"/api/bitcoin17"),
 ("btc17_035",'custody','Timelock CLTV/CSV calculator','live',"/api/bitcoin17"),
 ("btc17_036",'custody','Inheritance timelock design','roadmap',"/api/bitcoin17"),
 ("btc17_037",'custody','PSBT signing flow','roadmap',"/api/bitcoin17"),
 ("btc17_038",'custody','Hardware signer support','roadmap',"/api/bitcoin17"),
 ("btc17_039",'custody','Cashu mint self-host','live',"/api/bitcoin17"),
 ("btc17_040",'custody','Fedimint federation self-host','live',"/api/bitcoin17"),
 ("btc17_041",'verification','Committed shoe SHA-256','live',"/api/bitcoin17"),
 ("btc17_042",'verification','Hash-chained hands','live',"/api/bitcoin17"),
 ("btc17_043",'verification','Hash-chained payments','live',"/api/bitcoin17"),
 ("btc17_044",'verification','Signed settlements on Nostr','live',"/api/bitcoin17"),
 ("btc17_045",'verification','Proof verify endpoint','live',"/api/bitcoin17"),
 ("btc17_046",'verification','Export manifest hashing','live',"/api/bitcoin17"),
 ("btc17_047",'verification','Registry signed heartbeat','live',"/api/bitcoin17"),
 ("btc17_048",'verification','Standings signed snapshots','live',"/api/bitcoin17"),
 ("btc17_049",'verification','Open odds/RTP tables','live',"/api/bitcoin17"),
 ("btc17_050",'verification','Reproducible builds','roadmap',"/api/bitcoin17"),
 ("btc17_051",'open-source-forever','MIT license','live',"/api/bitcoin17"),
 ("btc17_052",'open-source-forever','Public repo from day one','live',"/api/bitcoin17"),
 ("btc17_053",'open-source-forever','Every version accessible','live',"/api/bitcoin17"),
 ("btc17_054",'open-source-forever','Fork-your-own-table rights','live',"/api/bitcoin17"),
 ("btc17_055",'open-source-forever','No proprietary dependencies core','live',"/api/bitcoin17"),
 ("btc17_056",'open-source-forever','Stdlib-only server core','live',"/api/bitcoin17"),
 ("btc17_057",'open-source-forever','Self-host install script','live',"/api/bitcoin17"),
 ("btc17_058",'open-source-forever','Docker image public','live',"/api/bitcoin17"),
 ("btc17_059",'open-source-forever','Release binaries all platforms','live',"/api/bitcoin17"),
 ("btc17_060",'open-source-forever','Signed releases','roadmap',"/api/bitcoin17"),
 ("btc17_061",'no-middleman','No central registry','live',"/api/bitcoin17"),
 ("btc17_062",'no-middleman','Any table runs a registry','live',"/api/bitcoin17"),
 ("btc17_063",'no-middleman','No account required guest play','live',"/api/bitcoin17"),
 ("btc17_064",'no-middleman','Nostr keys as identity','live',"/api/bitcoin17"),
 ("btc17_065",'no-middleman','No KYC for play sats','live',"/api/bitcoin17"),
 ("btc17_066",'no-middleman','Direct Lightning settlement','live',"/api/bitcoin17"),
 ("btc17_067",'no-middleman','Operator is the house','live',"/api/bitcoin17"),
 ("btc17_068",'no-middleman','No platform rake extraction','live',"/api/bitcoin17"),
 ("btc17_069",'no-middleman','Peer table discovery','live',"/api/bitcoin17"),
 ("btc17_070",'no-middleman','Censorship-resistant onion access','live',"/api/bitcoin17"),
 ("btc17_071",'ecosystem','BTCPay Server integration','live',"/api/bitcoin17"),
 ("btc17_072",'ecosystem','LNbits cashier integration','live',"/api/bitcoin17"),
 ("btc17_073",'ecosystem','RTL node management','live',"/api/bitcoin17"),
 ("btc17_074",'ecosystem','Cashu ecash rail','live',"/api/bitcoin17"),
 ("btc17_075",'ecosystem','Fedimint gateway rail','live',"/api/bitcoin17"),
 ("btc17_076",'ecosystem','Nostr relay self-host','live',"/api/bitcoin17"),
 ("btc17_077",'ecosystem','Strfry relay in stack','live',"/api/bitcoin17"),
 ("btc17_078",'ecosystem','Bisq/Sparrow companion docs','roadmap',"/api/bitcoin17"),
 ("btc17_079",'ecosystem','DLC settlement','roadmap',"/api/bitcoin17"),
 ("btc17_080",'ecosystem','Ark protocol rail','roadmap',"/api/bitcoin17"),
 ("btc17_081",'scaling','Stateless spectator rail','live',"/api/bitcoin17"),
 ("btc17_082",'scaling','Registry federation scaling','live',"/api/bitcoin17"),
 ("btc17_083",'scaling','Table sharding by operator','live',"/api/bitcoin17"),
 ("btc17_084",'scaling','Load-test targets published','roadmap',"/api/bitcoin17"),
 ("btc17_085",'scaling','Health/uptime operator score','live',"/api/bitcoin17"),
 ("btc17_086",'scaling','Quality audit score','live',"/api/bitcoin17"),
 ("btc17_087",'scaling','Horizontal operator growth','live',"/api/bitcoin17"),
 ("btc17_088",'scaling','Lightning routing scale path','live',"/api/bitcoin17"),
 ("btc17_089",'scaling','Channel capacity planner','live',"/api/bitcoin17"),
 ("btc17_090",'scaling','Prediction-market scale','roadmap',"/api/bitcoin17"),
 ("btc17_091",'futureproof','Quantum honest roadmap','live',"/api/bitcoin17"),
 ("btc17_092",'futureproof','Address hygiene checker','live',"/api/bitcoin17"),
 ("btc17_093",'futureproof','Silent payments','roadmap',"/api/bitcoin17"),
 ("btc17_094",'futureproof','Miniscript policies','roadmap',"/api/bitcoin17"),
 ("btc17_095",'futureproof','Covenant vaults','roadmap',"/api/bitcoin17"),
 ("btc17_096",'futureproof','BitVM verification','roadmap',"/api/bitcoin17"),
 ("btc17_097",'futureproof','RGB assets refusal policy','live',"/api/bitcoin17"),
 ("btc17_098",'futureproof','Satellite/mesh node path','roadmap',"/api/bitcoin17"),
 ("btc17_099",'futureproof','Post-quantum migration triggers','roadmap',"/api/bitcoin17"),
 ("btc17_100",'futureproof','100-year open-source charter','live',"/api/bitcoin17"),
]


assert len(FEATURES) == 100
assert [int(f[0].split("_")[1]) for f in FEATURES] == list(range(1, 101))

def _int(value, name, lo=None, hi=None):
    if isinstance(value, bool):
        raise ValueError(f"{name} must be an integer")
    if isinstance(value, int):
        out = value
    elif isinstance(value, float) and math.isfinite(value) and value.is_integer():
        out = int(value)
    elif isinstance(value, str) and re.fullmatch(r"[+-]?\d+", value.strip()):
        out = int(value.strip())
    else:
        raise ValueError(f"{name} must be an integer")
    if lo is not None and out < lo:
        raise ValueError(f"{name} must be >= {lo}")
    if hi is not None and out > hi:
        raise ValueError(f"{name} must be <= {hi}")
    return out

def features(cat=None, status=None):
    if status is not None and status not in ("live", "roadmap"):
        raise ValueError("status must be 'live' or 'roadmap'")
    cats = {x[1] for x in FEATURES}
    if cat is not None and cat not in cats:
        raise ValueError(f"unknown category {cat!r}; available: {sorted(cats)}")
    f = [{"id": i, "category": c, "name": n, "status": s, "where": w}
         for i, c, n, s, w in FEATURES
         if (not cat or c == cat) and (not status or s == status)]
    return {"version": 17, "total": len(FEATURES),
            "live": sum(1 for x in FEATURES if x[3] == "live"),
            "roadmap": sum(1 for x in FEATURES if x[3] == "roadmap"),
            "features": f,
            "thesis": "Only Bitcoin. Self-sovereign. Open source for life. "
                      "No middleman. All verified. Scales forever as Bitcoin scales."}

# Whole-word matching only: "cascade"/"decade"/"europe" must not flag
# cad/eur, while "10 USD", "dollars", "stablecoins" must.
_DENOM_TERMS = ("usd", "eur", "gbp", "cad", "aud", "jpy", "chf", "cny",
                "dollar", "euro", "pound", "yen", "fiat", "stablecoin",
                "altcoin", "ethereum", "eth", "usdt", "usdc", "dai", "tether")
_DENOM_SYMBOLS = {"$": "$", "€": "eur", "£": "gbp", "¥": "jpy"}
def denomination(text=""):
    if not isinstance(text, str):
        raise ValueError("text must be a string")
    if len(text) > 10000:
        raise ValueError("text too long")
    # Whole-word token match in linear time, no regex on user
    # input (CodeQL ReDoS).
    words = set()
    _cur = []
    for _ch in text.lower():
        if _ch.isalpha():
            _cur.append(_ch)
        elif _cur:
            words.add("".join(_cur)); _cur = []
    if _cur:
        words.add("".join(_cur))
    flagged = [w for w in _DENOM_TERMS
               if w in words or (w + "s") in words]
    for symbol, label in _DENOM_SYMBOLS.items():
        if symbol in text and label not in flagged:
            flagged.append(label)
    return {"bitcoin_only": not flagged, "flagged": flagged, "unit": "sats"}

def supply(height=980501):
    h = _int(height, "height", 0, 100_000_000)
    era = h // 210000
    reward_sats = (5_000_000_000 >> era) if era < 33 else 0
    # Exact issued supply including the block at height h itself;
    # agrees with sovereign.clock() at every height.
    issued_sats = sum(210000 * (5_000_000_000 >> e) for e in range(min(era, 33)))
    issued_sats += (h % 210000 + 1) * reward_sats
    return {"height": h, "era": era, "block_reward_btc": reward_sats / 100_000_000,
            "block_reward_sats": reward_sats, "issued_sats": issued_sats,
            "issued_btc_approx": round(issued_sats / 100_000_000, 8),
            "max_btc": 21000000, "next_halving_height": (era + 1) * 210000}

def scale_plan(players=100):
    players = _int(players, "players", 1, 1_000_000_000)
    tables = max(1, (players + 4) // 5)
    return {"players": players, "tables_needed": tables,
            "operators_needed": tables, "channels_per_operator": 3,
            "note": "Scale by more sovereign operators, not one central server."}

_HEX64 = re.compile(r"^[0-9a-fA-F]{64}$")
def verify_manifest(files, expected=None):
    """Hash files and, when expected hashes are given, compare against them.

    files: {name: str|bytes}. expected: {name: sha256-hex} or a previous
    verify_manifest()/manifest dict with a "files" mapping. Without expected
    nothing is verified: ok is None and verified is False.
    """
    if not isinstance(files, dict):
        raise ValueError("files must be a dict of name -> str|bytes")
    hashes = {}
    for name, content in files.items():
        if not isinstance(name, str) or not name:
            raise ValueError("file names must be non-empty strings")
        if isinstance(content, str):
            content = content.encode()
        elif not isinstance(content, (bytes, bytearray)):
            raise ValueError(f"content for {name!r} must be str or bytes")
        hashes[name] = hashlib.sha256(bytes(content)).hexdigest()
    if expected is None:
        return {"files": hashes, "algorithm": "sha256", "ok": None,
                "verified": False, "mismatches": [], "missing": [], "extra": [],
                "note": "Hashes computed only; pass expected hashes to verify."}
    if isinstance(expected, dict) and isinstance(expected.get("files"), dict):
        expected = expected["files"]
    if not isinstance(expected, dict):
        raise ValueError("expected must be a dict of name -> sha256 hex")
    wanted = {}
    for name, digest in expected.items():
        if not isinstance(digest, str) or not _HEX64.match(digest):
            raise ValueError(f"expected hash for {name!r} must be 64-char hex")
        wanted[name] = digest.lower()
    mismatches = sorted(k for k in hashes.keys() & wanted.keys()
                        if not hmac.compare_digest(hashes[k], wanted[k]))
    missing = sorted(wanted.keys() - hashes.keys())
    extra = sorted(hashes.keys() - wanted.keys())
    ok = not (mismatches or missing or extra)
    return {"files": hashes, "algorithm": "sha256", "ok": ok, "verified": ok,
            "mismatches": mismatches, "missing": missing, "extra": extra,
            "note": "Compared against expected SHA-256 hashes."}

def no_middleman(flags=None):
    if flags is None:
        flags = {}
    if not isinstance(flags, dict):
        raise ValueError("flags must be a dict")
    keys = ["own_core", "own_lnd", "own_keys", "own_table", "open_source"]
    return {"score": sum(1 for k in keys if flags.get(k)), "of": len(keys),
            "checks": {k: bool(flags.get(k)) for k in keys}}

def ecosystem():
    return {"stack": ["Bitcoin Core", "LND", "Tor", "BTCPay", "LNbits", "Cashu",
                      "Fedimint", "Nostr relay", "mempool", "Sparrow"],
            "middleman": "none", "license": "MIT"}
