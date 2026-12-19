#!/usr/bin/env python3
"""21 Sats / HGX Arcade - 100 self-sovereign features.

Honest status: "live" = code or shipped platform capability exists today;
"roadmap" = designed, documented, NOT live. Nothing roadmap is claimed live.
Stdlib only. Real logic: sovereignty score, ladder, timelock/channel/fee
planners, address/invoice parsing, halving/supply maths, hash-chain verify,
backup/privacy checklists, export manifest hashing.
"""
import hashlib, hmac, json, math, re

# (id, category, name, status, where/how)
FEATURES = [
 # Node (1-10)
 ("sov01_own_core","node","Run your own Bitcoin Core, verified by node-check","live","/api/dealer/node-check"),
 ("sov02_own_mempool","node","Own mempool explorer + fee estimates","live","/api/fees + lobby"),
 ("sov03_block_named_games","node","Games named by your node's block height","live","health game slug"),
 ("sov04_tor_first","node","Tor-first networking, onion table address","live","Genesis onion"),
 ("sov05_node_health_score","node","Node health/uptime quality score","live","/api/audit"),
 ("sov06_halving_clock","node","Halving + supply clock from block height","live","/api/sovereign/clock"),
 ("sov07_fee_budget_planner","node","Fee budget planner (sat/vB scenarios)","live","/api/sovereign/fees"),
 ("sov08_pruned_node_guide","node","Pruned-node self-host guide","roadmap","docs/SELF-HOST.md"),
 ("sov09_satellite_backup","node","Blockstream Satellite / radio backup path","roadmap","docs/FUTURE-PROOF.md"),
 ("sov10_mesh_transport","node","Mesh/offline transport for tables","roadmap","docs/FUTURE-PROOF.md"),
 # LND / Lightning (11-20)
 ("sov11_own_lnd","lightning","Own LND gates real sats (server-side lock)","live","ALLOW_REAL_SATS + node-check"),
 ("sov12_channel_planner","lightning","Channel planner: reserve+minimum+fee maths","live","/api/sovereign/channel-plan"),
 ("sov13_watchtower","lightning","Watchtower client/server guidance","live","docs/SELF-HOST.md"),
 ("sov14_btcpay_own","lightning","Own BTCPay Server merchant rail, watch-only","live","docs/SELF-HOST.md"),
 ("sov15_lnbits_cashier","lightning","Self-hosted LNbits cashier wallet","live","cashier config"),
 ("sov16_hold_invoice_escrow","lightning","Hold-invoice bet escrow with expiry refund","roadmap","docs/TIMELOCKS.md"),
 ("sov17_inbound_liquidity","lightning","Inbound liquidity planner (loop/pool/peer)","live","/api/sovereign/channel-plan"),
 ("sov18_channel_backup","lightning","Static channel backup (SCB) checklist","live","/api/sovereign/checklist"),
 ("sov19_bolt11_parse","lightning","BOLT11 invoice amount/network parser","live","/api/sovereign/invoice"),
 ("sov20_bolt12_offers","lightning","BOLT12 offers for table deposits","roadmap","docs/FUTURE-PROOF.md"),
 # Keys / custody (21-30)
 ("sov21_seed_never_asked","custody","Seed never asked, never recorded - policy in code/docs","live","README + runbook"),
 ("sov22_watch_only_xpub","custody","Watch-only xpub accounting, no spending keys online","live","BTCPay setup"),
 ("sov23_multisig_treasury","custody","2-of-3 multisig donation treasury design","roadmap","docs/DONATIONS.md"),
 ("sov24_timelock_vault","custody","Timelock vault (CLTV/CSV) design + calculator","live","/api/sovereign/timelock"),
 ("sov25_inheritance_plan","custody","Inheritance timelock plan template","roadmap","docs/TIMELOCKS.md"),
 ("sov26_address_type_check","custody","Address type + network checker","live","/api/sovereign/address"),
 ("sov27_psbt_flow","custody","PSBT cold-signing flow for treasury","roadmap","docs/FUTURE-PROOF.md"),
 ("sov28_hardware_signer","custody","Hardware signer support (Coldcard/Jade)","roadmap","docs/FUTURE-PROOF.md"),
 ("sov29_backup_checklist","custody","Backup checklist: seed/SCB/config/proof","live","/api/sovereign/checklist"),
 ("sov30_key_rotation","custody","Key rotation runbook (proven 2026-12-16)","live","docs/SECURITY-INCIDENT-2026-12-16.md"),
 # Nostr identity (31-40)
 ("sov31_nip07_login","nostr","NIP-07 signer login, keys stay in extension","live","lobby identity"),
 ("sov32_nip46_bunker","nostr","NIP-46 bunker remote signer (mobile)","live","/api/nostr/login/nip46"),
 ("sov33_guest_to_npub","nostr","Guest to npub migration, record carried","live","table identity"),
 ("sov34_signed_standings","nostr","Signed standings/proof events on relays","live","/api/nostr/standings/publish"),
 ("sov35_own_relay","nostr","Run your own strfry relay","live","docs/SELF-HOST.md"),
 ("sov36_nip58_badges","nostr","Portable NIP-58 badges, reputation you own","live","/api/nostr/badges"),
 ("sov37_dm_invites","nostr","Gift-wrapped DM table invites (NIP-17/59)","live","/api/nostr/dm-invite"),
 ("sov38_zaps","nostr","NIP-57 zaps, honest settlement gate","live","/api/nostr/zap"),
 ("sov39_nutzaps","nostr","NIP-61 nutzap Cashu tips","live","/api/nostr/nutzap"),
 ("sov40_nip05_identity","nostr","NIP-05 verified identity display","live","/api/nostr/profile"),
 # Proof / fairness (41-50)
 ("sov41_committed_shoe","proof","SHA-256 committed shoe, reveal after","live","/api/proof"),
 ("sov42_hash_chains","proof","Hand + payment hash chains","live","/api/proof/verify-chain"),
 ("sov43_chain_verifier","proof","Standalone hash-chain verifier API","live","/api/sovereign/verify-chain"),
 ("sov44_client_seed","proof","Editable client seed entropy","live","/api/client-seed"),
 ("sov45_proof_bundle","proof","Downloadable proof bundle","live","proof tab"),
 ("sov46_published_rtp","proof","Published side-bet RTP/edge, computed","live","/api/odds"),
 ("sov47_open_source_audit","proof","Open-source audit + quality score","live","/api/audit + docs/AUDIT.md"),
 ("sov48_reproducible_builds","proof","Reproducible release builds","roadmap","docs/PACKAGING.md"),
 ("sov49_signed_releases","proof","Signed releases + checksums","roadmap","release workflow"),
 ("sov50_dlc_settlement","proof","DLC-settled side bets","roadmap","docs/FUTURE-PROOF.md"),
 # Privacy (51-60)
 ("sov51_no_kyc","privacy","No KYC, no account, guest play","live","lobby guest"),
 ("sov52_no_tracking","privacy","No third-party trackers/analytics","live","CSP + own assets"),
 ("sov53_onion_access","privacy","Onion access, IP hidden both ways","live","Genesis onion"),
 ("sov54_privacy_grade","privacy","Privacy grade calculator for operators","live","/api/sovereign/privacy"),
 ("sov55_cashu_ecash","privacy","Cashu ecash bearer tips/deposits","live","mint integration, liquidity-gated"),
 ("sov56_fedimint","privacy","Own Fedimint federation (guardians)","live","founding wizard + docs"),
 ("sov57_coinjoin_guide","privacy","CoinJoin / payjoin deposit guidance","roadmap","docs/FUTURE-PROOF.md"),
 ("sov58_silent_payments","privacy","Silent payments (BIP-352) donations","roadmap","docs/FUTURE-PROOF.md"),
 ("sov59_local_first_data","privacy","Local-first prefs/notes, export anytime","live","table tools + export"),
 ("sov60_data_export_delete","privacy","Export/delete your data","live","/api/export/*"),
 # Self-host platform (61-70)
 ("sov61_one_command_install","selfhost","One-command install, play sats first","live","install.sh"),
 ("sov62_docker_image","selfhost","Docker image + compose stack","live","GHCR + docker-compose.yml"),
 ("sov63_exe_zip_builds","selfhost","EXE/ZIP/macOS/Linux/extension builds","live","GitHub Releases"),
 ("sov64_pwa_app","selfhost","Installable PWA iPhone/iPad/Android","live","manifest + SW"),
 ("sov65_steam_deck","selfhost","Steam Deck layout + Add-to-Steam","live","docs/PACKAGING.md"),
 ("sov66_controllers","selfhost","Logitech/PS/Xbox/Switch/Deck controllers","live","gamepad mapping"),
 ("sov67_offline_play","selfhost","Offline play page + service worker","live","/offline"),
 ("sov68_config_export","selfhost","Config export, secrets redacted","live","/api/dealer/config"),
 ("sov69_backup_export","selfhost","Database backup export (dealer)","live","/api/dealer/backup"),
 ("sov70_health_badge","selfhost","Embeddable health badge SVG","live","/badge.svg"),
 # Community / social capital (71-80)
 ("sov71_operator_score","community","Operator quality/health/uptime score","live","/api/audit"),
 ("sov72_registry_ranking","community","Lobby registry ranked by score","live","lobby registry"),
 ("sov73_sovereignty_ladder","community","Sovereignty ladder Guest to Builder","live","/api/sovereign/ladder"),
 ("sov74_sovereignty_score","community","Personal sovereignty score calculator","live","/api/sovereign/score"),
 ("sov75_bug_bounty","community","Bug bounty in sats, safe harbour","live","docs/BUG-BOUNTY.md"),
 ("sov76_donations_dev","community","Donations to development only, public log","live","docs/DONATIONS.md"),
 ("sov77_code_of_conduct","community","Safe-conduct code for tables/chat","live","CODE_OF_CONDUCT.md"),
 ("sov78_safe_growth","community","Safe community growth rules","live","docs/COMMUNITY.md"),
 ("sov79_contributor_recognition","community","Contributor/sponsor recognition, opt-in","live","docs/SOCIAL-CAPITAL.md"),
 ("sov80_federated_lobbies","community","Federated lobbies, any table a registry","live","registry announce/discover"),
 # Safety / responsible play (81-90)
 ("sov81_limits","safety","Deposit/loss/wager limits","live","/api/responsible/*"),
 ("sov82_self_exclusion","safety","Time-out + self-exclusion, exits never blocked","live","/api/responsible/timeout"),
 ("sov83_reality_check","safety","Reality check + session timer","live","/api/responsible"),
 ("sov84_help_lines","safety","Gambling help lines in-game (Ontario/988)","live","docs/RESPONSIBLE-PLAY.md + lobby"),
 ("sov85_real_sats_gate","safety","Real sats server-side gate until proof cycle","live","ALLOW_REAL_SATS=0"),
 ("sov86_bet_caps","safety","Bet/deposit/withdraw caps","live","table config"),
 ("sov87_bet_timer","safety","Bet timer, honest auto-decision","live","table timer"),
 ("sov88_anti_collusion","safety","Anti-collusion conduct + audit log","live","/api/dealer/audit"),
 ("sov89_rate_limits","safety","Rate limits + security headers","live","API responses"),
 ("sov90_secret_scanning","safety","CI secret scanning (gitleaks)","roadmap","workflow pending auth push"),
 # Future-proof (91-100)
 ("sov91_quantum_roadmap","future","Quantum roadmap, honest not-proof claims","live","docs/QUANTUM.md"),
 ("sov92_address_hygiene","future","Address hygiene / no-reuse guidance","live","/api/sovereign/address"),
 ("sov93_miniscript","future","Miniscript policy templates","roadmap","docs/FUTURE-PROOF.md"),
 ("sov94_ark","future","Ark off-chain table balances","roadmap","docs/FUTURE-PROOF.md"),
 ("sov95_taproot_assets","future","Taproot Assets prize tokens","roadmap","docs/FUTURE-PROOF.md"),
 ("sov96_rgb","future","RGB client-side validation prizes","roadmap","docs/FUTURE-PROOF.md"),
 ("sov97_bitvm","future","BitVM dispute resolution research","roadmap","docs/FUTURE-PROOF.md"),
 ("sov98_covenants_watch","future","Covenants (CTV/APO) watch + design","roadmap","docs/TIMELOCKS.md"),
 ("sov99_export_manifest","future","Export manifest hashing (sign with your own key)","live","/api/sovereign/manifest"),
 ("sov100_thesis_manifesto","future","Thesis manifesto: incentivize node+LND+Nostr","live","README hero"),
]
assert len(FEATURES) == 100, len(FEATURES)
assert [int(re.match(r"sov(\d+)_", f[0]).group(1)) for f in FEATURES] == list(range(1, 101)), "sov numbering must be 01..100"

GENESIS_HASH = "0" * 64
_HEX64 = re.compile(r"^[0-9a-fA-F]{64}$")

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

def _num(value, name, lo=None, hi=None):
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a number")
    try:
        out = float(value.strip()) if isinstance(value, str) else float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a number") from None
    if not math.isfinite(out):
        raise ValueError(f"{name} must be finite")
    if lo is not None and out < lo:
        raise ValueError(f"{name} must be >= {lo}")
    if hi is not None and out > hi:
        raise ValueError(f"{name} must be <= {hi}")
    return out

def _flags(flags):
    if flags is None:
        return {}
    if not isinstance(flags, dict):
        raise ValueError("flags must be a dict")
    return flags

def summary():
    live = sum(1 for f in FEATURES if f[3] == "live")
    cats = {}
    for f in FEATURES: cats[f[1]] = cats.get(f[1], 0) + 1
    return {"total": 100, "live": live, "roadmap": 100 - live, "categories": cats,
            "thesis": "Self-sovereign degeneracy. Self-sovereign betting. "
                      "Self-sovereign gambling. Incentivize everyone to run "
                      "their own Bitcoin node + LND + Nostr."}

def features(category=None, status=None):
    if status is not None and status not in ("live", "roadmap"):
        raise ValueError("status must be 'live' or 'roadmap'")
    cats = {f[1] for f in FEATURES}
    if category is not None and category not in cats:
        raise ValueError(f"unknown category {category!r}; available: {sorted(cats)}")
    out = [{"id": i, "category": c, "name": n, "status": s, "where": w}
           for i, c, n, s, w in FEATURES
           if (not category or c == category) and (not status or s == status)]
    return {**summary(), "features": out}

LADDER = [
 ("Guest", "Play fake sats, no account", 0),
 ("Verifier", "Check proof chains + committed shoe yourself", 10),
 ("Player", "Own Nostr keys (NIP-07/46), portable record/badges", 25),
 ("Node runner", "Own Bitcoin Core + mempool, verify everything", 50),
 ("Dealer", "Own LND + table, host sovereign games, earn hosting", 75),
 ("Guardian", "Watchtower + Fedimint guardian + BTCPay", 90),
 ("Builder", "Fork, audit, bounty-hunt, ship open source", 100),
]
def ladder():
    return {"rungs": [{"name": n, "how": h, "score": s} for n, h, s in LADDER]}

WEIGHTS = {"own_core":25,"own_lnd":20,"own_nostr_keys":15,"own_relay":5,
           "watchtower":10,"fedimint_guardian":10,"btcpay":5,"tor":5,
           "backups":5}
def score(flags):
    flags = _flags(flags)
    got = sum(w for k, w in WEIGHTS.items() if flags.get(k))
    rung = [n for n, h, s in LADDER if got >= s][-1]
    nxt = next(({"name": n, "how": h, "score": s} for n, h, s in LADDER if got < s), None)
    return {"score": got, "max": 100, "rung": rung, "next": nxt,
            "missing": [k for k in WEIGHTS if not flags.get(k)], "weights": dict(WEIGHTS)}

def timelock(blocks=None, days=None, height=None):
    if blocks is None and days is None:
        raise ValueError("give blocks or days")
    from_days = None
    if days is not None:
        d = _num(days, "days")
        if d <= 0:
            raise ValueError("days must be > 0")
        # Ceil: never unlock earlier than the requested duration.
        from_days = math.ceil(d * 144)
    if blocks is not None:
        blocks = _int(blocks, "blocks", 1, 500_000_000)
        if from_days is not None and from_days != blocks:
            raise ValueError(f"blocks={blocks} and days disagree ({from_days} blocks)")
    else:
        blocks = from_days
    unlock = None
    if height is not None:
        h = _int(height, "height", 0, 499_999_999)  # >=500M is a CLTV timestamp, not a height
        unlock = h + blocks
    warnings = []
    if blocks > 65535:
        warnings.append("exceeds BIP68 CSV relative-lock maximum of 65535 blocks; use CLTV absolute height")
    return {"blocks": blocks, "approx_days": round(blocks / 144, 2),
            "approx_hours": round(blocks / 6, 1),
            "unlock_height": unlock, "csv_compatible": blocks <= 65535,
            "warnings": warnings,
            "note": "CLTV absolute height / CSV relative blocks; ~10 min/block estimate."}

def channel_plan(capacity_sats, fee_sat_vb=2, vbytes=170):
    cap = _int(capacity_sats, "capacity_sats", 1, 21_000_000 * 100_000_000)
    rate = _num(fee_sat_vb, "fee_sat_vb")
    if rate <= 0 or rate > 100_000:
        raise ValueError("fee_sat_vb must be > 0 and <= 100000")
    vb = _int(vbytes, "vbytes", 1, 1_000_000)
    reserve = 10000; minimum = 20000
    fee = math.ceil(rate * vb)
    warnings = []
    if cap < minimum:
        warnings.append(f"capacity below LND minimum channel size of {minimum} sats")
    return {"capacity_sats": cap, "anchor_reserve_sats": reserve,
            "estimated_fee_sats": fee, "total_needed_sats": cap + reserve + fee,
            "minimum_channel_sats": minimum, "meets_minimum": cap >= minimum,
            "warnings": warnings,
            "inbound_note": "Outbound = capacity at open; inbound needs peer/loop/pool or spend first."}

def fees(vbytes=170):
    vb = _int(vbytes, "vbytes", 1, 1_000_000)
    return {"vbytes": vb, "scenarios": [
        {"sat_vb": r, "fee_sats": r * vb} for r in (1, 2, 5, 10, 25, 50)],
        "note": "Use your own mempool estimate; never trust a third party."}

def clock(height):
    h = _int(height, "height", 0, 100_000_000)
    halving = 210000; era = h // halving
    nxt = (era + 1) * halving
    subsidy_sats = (5_000_000_000 >> era) if era < 33 else 0
    # Exact issued supply including the block at height h itself.
    issued_sats = sum(halving * (5_000_000_000 >> e) for e in range(min(era, 33)))
    issued_sats += (h % halving + 1) * subsidy_sats
    return {"height": h, "era": era, "subsidy_btc": subsidy_sats / 100_000_000,
            "subsidy_sats": subsidy_sats,
            "next_halving_height": nxt, "blocks_to_halving": nxt - h,
            "approx_days_to_halving": round((nxt - h) / 144, 1),
            "supply_sats": issued_sats,
            "supply_btc_approx": round(issued_sats / 100_000_000, 8),
            "max_supply_btc": 21000000}

# --- address / invoice validation (checksum-verified, stdlib only) ---
_BECH32 = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
def _bech32_polymod(values):
    gen = [0x3b6a57b2, 0x26508e6d, 0x1ea119fa, 0x3d4233dd, 0x2a1462b3]
    chk = 1
    for v in values:
        b = chk >> 25
        chk = (chk & 0x1ffffff) << 5 ^ v
        for i in range(5):
            if (b >> i) & 1:
                chk ^= gen[i]
    return chk

def _bech32_check(hrp, data):
    """data: list of 5-bit ints including 6-char checksum. Returns const or None."""
    expanded = [ord(c) >> 5 for c in hrp] + [0] + [ord(c) & 31 for c in hrp]
    const = _bech32_polymod(expanded + data)
    return const if const in (1, 0x2bc830a3) else None

def _convertbits(data, frm, to):
    acc = bits = 0; out = []
    for v in data:
        acc = (acc << frm) | v; bits += frm
        while bits >= to:
            bits -= to; out.append((acc >> bits) & ((1 << to) - 1))
    if bits >= frm or ((acc << (to - bits)) & ((1 << to) - 1)):
        return None
    return bytes(out)

_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
def _b58decode(s):
    n = 0
    for c in s:
        if c not in _B58:
            return None
        n = n * 58 + _B58.index(c)
    raw = n.to_bytes((n.bit_length() + 7) // 8, "big") if n else b""
    return b"\x00" * (len(s) - len(s.lstrip("1"))) + raw

def address(addr):
    hygiene = "Never reuse addresses; fresh address per deposit; verify on your own node."
    def bad(error):
        return {"address": addr.strip() if isinstance(addr, str) else addr,
                "valid": False, "type": "unknown", "network": None,
                "mainnet": False, "error": error, "hygiene": hygiene}
    if not isinstance(addr, str) or not addr.strip():
        return bad("empty or non-string address")
    a = addr.strip(); low = a.lower()
    if low.startswith(("bc1", "tb1", "bcrt1")):
        if a != low and a != a.upper():
            return bad("mixed-case bech32 address")
        if len(a) > 90:
            return bad("bech32 address too long")
        hrp, sep, data_part = low.rpartition("1")
        if hrp not in ("bc", "tb", "bcrt") or len(data_part) < 6:
            return bad("malformed bech32 address")
        if any(c not in _BECH32 for c in data_part):
            return bad("invalid bech32 character")
        data = [_BECH32.index(c) for c in data_part]
        const = _bech32_check(hrp, data)
        if const is None:
            return bad("bech32 checksum mismatch")
        version, program = data[0], _convertbits(data[1:-6], 5, 8)
        if program is None or not (2 <= len(program) <= 40):
            return bad("invalid witness program length")
        if version == 0:
            if const != 1 or len(program) not in (20, 32):
                return bad("invalid segwit v0 program (bech32, 20 or 32 bytes)")
            kind = "segwit v0 (P2WPKH)" if len(program) == 20 else "segwit v0 (P2WSH)"
        elif version == 1:
            if const != 0x2bc830a3 or len(program) != 32:
                return bad("invalid taproot program (bech32m, 32 bytes)")
            kind = "taproot (P2TR)"
        else:
            if const != 0x2bc830a3 or version > 16:
                return bad("invalid future witness version (bech32m required)")
            kind = f"segwit v{version} (future)"
        network = {"bc": "mainnet", "tb": "testnet", "bcrt": "regtest"}[hrp]
        return {"address": a, "valid": True, "type": kind, "network": network,
                "mainnet": network == "mainnet", "error": None, "hygiene": hygiene}
    raw = _b58decode(a)
    if raw is None or len(raw) != 25:
        return bad("not a valid base58check or bech32 address")
    payload, check = raw[:21], raw[21:]
    if hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4] != check:
        return bad("base58check checksum mismatch")
    kinds = {0x00: ("legacy (P2PKH)", "mainnet"), 0x05: ("nested segwit (P2SH)", "mainnet"),
             0x6f: ("legacy (P2PKH)", "testnet"), 0xc4: ("nested segwit (P2SH)", "testnet")}
    if payload[0] not in kinds:
        return bad(f"unknown base58 version byte 0x{payload[0]:02x}")
    kind, network = kinds[payload[0]]
    return {"address": a, "valid": True, "type": kind, "network": network,
            "mainnet": network == "mainnet", "error": None, "hygiene": hygiene}

def invoice(inv):
    """Structural BOLT11 validation: HRP, amount, bech32 checksum, length.

    Does NOT verify the signature or tagged fields; a wallet must do that.
    """
    note = "Verify amount + destination in your own wallet before paying."
    def bad(error, valid_prefix=False, network=None, msats=None):
        return {"valid": False, "valid_prefix": valid_prefix, "network": network,
                "amount_msats": msats,
                "amount_sats": (msats // 1000 if msats is not None and msats % 1000 == 0 else None),
                "checksum_valid": False, "signature_verified": False,
                "error": error, "note": note}
    if not isinstance(inv, str) or not inv.strip():
        return bad("empty or non-string invoice")
    s = inv.strip()
    if s.lower().startswith("lightning:"):
        s = s[len("lightning:"):]
    if s != s.lower() and s != s.upper():
        return bad("mixed-case invoice")
    s = s.lower()
    if len(s) > 4096:
        return bad("invoice too long")
    hrp, sep, data_part = s.rpartition("1")
    # Linear-time HRP parse, no regex on user input (CodeQL ReDoS).
    _net = _digits = _mult = None
    if hrp.startswith("ln"):
        _rest = hrp[2:]
        for _cand in ("bcrt", "tbs", "bc", "tb"):
            if _rest.startswith(_cand):
                _net, _rest = _cand, _rest[len(_cand):]
                break
        if _net is not None:
            if _rest and _rest[-1] in "munp":
                _mult, _rest = _rest[-1], _rest[:-1]
            if _rest.isdigit():
                _digits = _rest
            elif _rest:
                _net = None
    if not sep or _net is None:
        return bad("not a BOLT11 invoice prefix")
    network = {"bc": "mainnet", "tb": "testnet", "bcrt": "regtest", "tbs": "signet"}[_net]
    msats = None
    if _digits is not None:
        digits, mult = _digits, _mult
        if len(digits) > 1 and digits.startswith("0"):
            return bad("amount has leading zero", True, network)
        amount = int(digits)
        if amount == 0:
            return bad("amount is zero", True, network)
        # Exact millisatoshi maths: 1 BTC = 100_000_000_000 msat.
        per = {None: 100_000_000_000, "m": 100_000_000, "u": 100_000, "n": 100}
        if mult == "p":
            if amount % 10:
                return bad("pico amount must end in 0 (whole millisatoshis)", True, network)
            msats = amount // 10
        else:
            msats = amount * per[mult]
        if msats > 21_000_000 * 100_000_000_000:
            return bad("amount exceeds 21M BTC", True, network)
    # 7-char timestamp + tagged fields + 104-char signature + 6-char checksum.
    if len(data_part) < 117 or any(c not in _BECH32 for c in data_part):
        return bad("invoice data too short or invalid character", True, network, msats)
    data = [_BECH32.index(c) for c in data_part]
    if _bech32_check(hrp, data) != 1:
        return bad("bech32 checksum mismatch", True, network, msats)
    return {"valid": True, "valid_prefix": True, "network": network,
            "amount_msats": msats,
            "amount_sats": (msats // 1000 if msats is not None and msats % 1000 == 0 else None),
            "checksum_valid": True, "signature_verified": False,
            "error": None, "note": note}

def privacy(flags):
    flags = _flags(flags)
    pts = {"tor":30,"own_node":25,"no_kyc":15,"cashu_fedimint":15,"address_hygiene":15}
    got = sum(w for k, w in pts.items() if flags.get(k))
    grade = "A" if got >= 85 else "B" if got >= 65 else "C" if got >= 45 else "D" if got >= 25 else "F"
    return {"score": got, "grade": grade, "missing": [k for k in pts if not flags.get(k)]}

CHECKLISTS = {
 "backup": ["Seed on paper/metal, offline, never photographed",
            "LND static channel backup (SCB) copied off-laptop",
            "Table config + cashier config backed up (secrets encrypted)",
            "Proof chains exported", "Restore tested on spare machine"],
 "dealer": ["Core synced on own hardware", "LND synced, watchtower connected",
            "Real sats gate off until proof cycle passes",
            "Bet/deposit/withdraw caps set", "Responsible-play limits on",
            "Incident + key-rotation runbook read"],
 "player": ["Own Nostr keys in signer (never paste nsec)",
            "Verify proof before trusting a table",
            "Fresh address per deposit", "Limits set before playing"],
}
def checklist(name="backup"):
    if not isinstance(name, str) or name.strip().lower() not in CHECKLISTS:
        raise ValueError(f"unknown checklist {name!r}; available: {sorted(CHECKLISTS)}")
    key = name.strip().lower()
    return {"name": key, "items": list(CHECKLISTS[key]),
            "available": list(CHECKLISTS)}

def chain_entry(data, prev=GENESIS_HASH):
    if not isinstance(data, str):
        raise ValueError("data must be a string")
    if not isinstance(prev, str) or not _HEX64.match(prev):
        raise ValueError("prev must be a 64-char hex hash")
    prev = prev.lower()
    return {"data": data, "prev": prev,
            "hash": hashlib.sha256((prev + data).encode()).hexdigest()}

def build_chain(items):
    if not isinstance(items, (list, tuple)):
        raise ValueError("items must be a list of strings")
    entries, prev = [], GENESIS_HASH
    for item in items:
        entry = chain_entry(item, prev)
        entries.append(entry); prev = entry["hash"]
    return entries

def verify_chain(entries):
    """Verify [{data, prev, hash}] where hash = sha256(prev + data).

    Malformed or tampered chains return ok=False with first_bad_index and
    error; they never raise and never silently pass on missing fields.
    """
    def fail(count, index, error, checked=0):
        return {"ok": False, "count": count, "checked": checked, "head": None,
                "first_bad_index": index, "error": error}
    if not isinstance(entries, (list, tuple)):
        return fail(0, None, "entries must be a list of {data, prev, hash} objects")
    if len(entries) > 100_000:
        return fail(len(entries), None, "too many entries (max 100000)")
    prev = GENESIS_HASH
    for i, e in enumerate(entries):
        if not isinstance(e, dict):
            return fail(len(entries), i, "entry is not an object", i)
        missing = [k for k in ("data", "prev", "hash") if k not in e]
        if missing:
            return fail(len(entries), i, f"entry missing field(s): {', '.join(missing)}", i)
        if not isinstance(e["data"], str) or len(e["data"]) > 100_000:
            return fail(len(entries), i, "data must be a string (max 100000 chars)", i)
        for field in ("prev", "hash"):
            if not isinstance(e[field], str) or not _HEX64.match(e[field]):
                return fail(len(entries), i, f"{field} must be a 64-char hex hash", i)
        if e["prev"].lower() != prev:
            return fail(len(entries), i, "prev does not match previous hash", i)
        expect = hashlib.sha256((prev + e["data"]).encode()).hexdigest()
        if not hmac.compare_digest(e["hash"].lower(), expect):
            return fail(len(entries), i, "hash mismatch (data tampered or wrong hash)", i)
        prev = expect
    return {"ok": True, "count": len(entries), "checked": len(entries),
            "head": prev, "first_bad_index": None, "error": None}

def verify_chain_payload(payload):
    """Route-ready wrapper for GET/POST /api/sovereign/verify-chain.

    Accepts a list of entries, {"entries": [...]}, or a JSON string/bytes of
    either. Raises ValueError on malformed JSON/shape so the server route can
    answer 400; a well-formed but tampered chain returns ok=False (200).
    """
    if isinstance(payload, (bytes, bytearray)):
        payload = payload.decode("utf-8", "strict")
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except (ValueError, UnicodeDecodeError):
            raise ValueError("entries must be valid JSON") from None
    if isinstance(payload, dict):
        if "entries" not in payload:
            raise ValueError('expected {"entries": [{data, prev, hash}, ...]}')
        payload = payload["entries"]
    if not isinstance(payload, (list, tuple)):
        raise ValueError("entries must be a list of {data, prev, hash} objects")
    return verify_chain(list(payload))

def manifest(items, expected_sha256=None):
    if not isinstance(items, dict):
        raise ValueError("items must be a dict")
    try:
        blob = json.dumps(items, sort_keys=True, allow_nan=False).encode()
    except (TypeError, ValueError):
        raise ValueError("items must be JSON-serializable") from None
    digest = hashlib.sha256(blob).hexdigest()
    verified = None
    if expected_sha256 is not None:
        if not isinstance(expected_sha256, str) or not _HEX64.match(expected_sha256):
            raise ValueError("expected_sha256 must be a 64-char hex hash")
        verified = hmac.compare_digest(digest, expected_sha256.lower())
    return {"sha256": digest, "items": items, "verified": verified,
            "note": "Hash this manifest, sign it with your own Nostr key, publish anywhere. "
                    "This module hashes only; it does not sign."}
