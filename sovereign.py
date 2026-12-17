#!/usr/bin/env python3
"""21 Sats / HGX Arcade - 100 self-sovereign features.

Honest status: "live" = code or shipped platform capability exists today;
"roadmap" = designed, documented, NOT live. Nothing roadmap is claimed live.
Stdlib only. Real logic: sovereignty score, ladder, timelock/channel/fee
planners, address/invoice parsing, halving/supply maths, hash-chain verify,
backup/privacy checklists, export manifest hashing.
"""
import hashlib, json, re, time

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
 ("sov99_export_manifest","future","Signed export manifest hashing","live","/api/sovereign/manifest"),
 ("sov100_thesis_manifesto","future","Thesis manifesto: incentivize node+LND+Nostr","live","README hero"),
]
assert len(FEATURES) == 100, len(FEATURES)

def summary():
    live = sum(1 for f in FEATURES if f[3] == "live")
    cats = {}
    for f in FEATURES: cats[f[1]] = cats.get(f[1], 0) + 1
    return {"total": 100, "live": live, "roadmap": 100 - live, "categories": cats,
            "thesis": "Self-sovereign degeneracy. Self-sovereign betting. "
                      "Self-sovereign gambling. Incentivize everyone to run "
                      "their own Bitcoin node + LND + Nostr."}

def features(category=None, status=None):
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
    got = sum(w for k, w in WEIGHTS.items() if flags.get(k))
    rung = [n for n, h, s in LADDER if got >= s][-1]
    nxt = next(({"name": n, "how": h, "score": s} for n, h, s in LADDER if got < s), None)
    return {"score": got, "max": 100, "rung": rung, "next": nxt,
            "missing": [k for k in WEIGHTS if not flags.get(k)], "weights": WEIGHTS}

def timelock(blocks=None, days=None, height=None):
    if days is not None: blocks = int(float(days) * 144)
    blocks = int(blocks or 0)
    return {"blocks": blocks, "approx_days": round(blocks / 144, 2),
            "approx_hours": round(blocks / 6, 1),
            "unlock_height": (int(height) + blocks) if height else None,
            "note": "CLTV absolute height / CSV relative blocks; ~10 min/block estimate."}

def channel_plan(capacity_sats, fee_sat_vb=2, vbytes=170):
    cap = int(capacity_sats); reserve = 10000; minimum = 20000
    fee = int(float(fee_sat_vb) * int(vbytes))
    need = cap + reserve + fee
    return {"capacity_sats": cap, "anchor_reserve_sats": reserve,
            "estimated_fee_sats": fee, "total_needed_sats": need,
            "minimum_channel_sats": minimum,
            "inbound_note": "Outbound = capacity at open; inbound needs peer/loop/pool or spend first."}

def fees(vbytes=170):
    return {"vbytes": int(vbytes), "scenarios": [
        {"sat_vb": r, "fee_sats": int(r * int(vbytes))} for r in (1, 2, 5, 10, 25, 50)],
        "note": "Use your own mempool estimate; never trust a third party."}

def clock(height):
    h = int(height); halving = 210000; era = h // halving
    nxt = (era + 1) * halving; subsidy = 50 / (2 ** era)
    supply = sum(210000 * 50 / (2 ** e) for e in range(era)) + (h % halving) * subsidy
    return {"height": h, "era": era, "subsidy_btc": subsidy,
            "next_halving_height": nxt, "blocks_to_halving": nxt - h,
            "approx_days_to_halving": round((nxt - h) / 144, 1),
            "supply_btc_approx": round(supply, 2), "max_supply_btc": 21000000}

def address(addr):
    a = (addr or "").strip(); low = a.lower()
    kind = ("taproot (P2TR)" if low.startswith("bc1p") else
            "segwit v0 (P2WPKH/P2WSH)" if low.startswith("bc1q") else
            "nested segwit (P2SH)" if a.startswith("3") else
            "legacy (P2PKH)" if a.startswith("1") else
            "testnet/signet" if low.startswith(("tb1", "m", "n", "2")) else "unknown")
    return {"address": a, "type": kind, "mainnet": low.startswith(("bc1",)) or a[:1] in "13",
            "hygiene": "Never reuse addresses; fresh address per deposit; verify on your own node."}

def invoice(inv):
    s = (inv or "").strip().lower()
    m = re.match(r"ln(bc|tb|bcrt)(\d+)?([munp])?1", s)
    if not m: return {"valid_prefix": False, "note": "Not a BOLT11 invoice prefix."}
    mult = {"m": 100000, "u": 100, "n": 0.1, "p": 0.0001, None: 100000000}
    amount = int(int(m.group(2)) * mult[m.group(3)]) if m.group(2) else None
    return {"valid_prefix": True, "network": {"bc":"mainnet","tb":"testnet","bcrt":"regtest"}[m.group(1)],
            "amount_sats": amount, "note": "Verify amount + destination in your own wallet before paying."}

def privacy(flags):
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
    return {"name": name, "items": CHECKLISTS.get(name, []),
            "available": list(CHECKLISTS)}

def verify_chain(entries):
    """Entries: [{data, prev, hash}] hash = sha256(prev+data)."""
    prev = "0" * 64; ok = True; bad = None
    for i, e in enumerate(entries or []):
        expect = hashlib.sha256((prev + str(e.get("data", ""))).encode()).hexdigest()
        if e.get("prev", prev) != prev or e.get("hash") != expect:
            ok, bad = False, i; break
        prev = e["hash"]
    return {"ok": ok, "count": len(entries or []), "head": prev if ok else None,
            "first_bad_index": bad}

def manifest(items):
    blob = json.dumps(items or {}, sort_keys=True).encode()
    return {"sha256": hashlib.sha256(blob).hexdigest(), "items": items,
            "note": "Hash this manifest, sign it with your Nostr key, publish anywhere."}
