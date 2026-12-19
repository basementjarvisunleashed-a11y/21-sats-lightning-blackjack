#!/usr/bin/env python3
"""v20 sovereign operator rehearsal kit (Issue #14).

Honest scope: this is the rehearsal harness + simulated drill. It does NOT
claim a real signet/testnet Core+LND sync happened. The live drill runs on
the operator's own machine (docs/V20-OPERATOR-REHEARSAL.md); until its
evidence is recorded, real sats stay locked. No secrets are read, stored,
or returned: macaroon checks inspect permission NAMES only, SCB checks
hash the file, never its contents in output.
"""
import hashlib, json, os, re

NETWORKS = ("signet", "testnet", "regtest")
# Least-privilege: a table cashier needs invoices + payments read; it must
# never hold admin/onchain write. Names only, never macaroon bytes.
FORBIDDEN_PERMS = {"admin", "onchain:write", "offchain:write",
                   "wallet:write", "signer:generate", "macaroon:generate"}
ALLOWED_PERMS = {"invoices:read", "invoices:write", "offchain:read",
                 "info:read", "address:read", "peers:read", "channels:read"}

def check_network(name):
    n = str(name or "").strip().lower()
    return {"network": n, "ok": n in NETWORKS,
            "mainnet_refused_for_rehearsal": n == "mainnet",
            "note": "Rehearsal is signet/testnet/regtest only; mainnet is "
                    "the real-sats runbook, gated separately."}

def check_macaroon_perms(perms):
    """perms: iterable of permission name strings (never macaroon bytes)."""
    got = {str(p).strip().lower() for p in (perms or [])}
    bad = sorted(got & FORBIDDEN_PERMS)
    unknown = sorted(got - ALLOWED_PERMS - FORBIDDEN_PERMS)
    return {"ok": not bad and not unknown, "forbidden_present": bad,
            "unknown_present": unknown,
            "least_privilege": not bad,
            "note": "Admin/onchain-write macaroons must never reach the table."}

def scb_fingerprint(path):
    """Hash an SCB file for the drill record; contents never returned."""
    if not path or not os.path.isfile(path):
        return {"ok": False, "present": False,
                "note": "No SCB file at operator-supplied path."}
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return {"ok": True, "present": True, "sha256": h.hexdigest(),
            "bytes": os.path.getsize(path)}

def kill_switch(real_sats_allowed, dealer_node_pass):
    """Real sats require BOTH gates; either closed = locked."""
    return {"real_sats_allowed": bool(real_sats_allowed),
            "dealer_node_pass": bool(dealer_node_pass),
            "locked": not (real_sats_allowed and dealer_node_pass),
            "note": "ALLOW_REAL_SATS=0 or node-check fail locks real sats; "
                    "play sats and withdrawals are never blocked."}

def reconcile(ledger_sats, cashier_sats):
    try:
        drift = int(ledger_sats) - int(cashier_sats)
    except (TypeError, ValueError):
        return {"ok": False, "error": "integer sats required"}
    return {"ok": drift == 0, "drift_sats": drift,
            "note": "Zero drift required before any real-sats gate lifts."}

def announcement_payload(table_name, network, block_height):
    """Unsigned Nostr announcement draft; signing stays in operator signer."""
    name = "".join(ch for ch in str(table_name or "21 Sats")
                   if ch.isalnum() or ch in " _-")[:60]
    net = check_network(network)
    try:
        height = max(0, int(block_height))
    except (TypeError, ValueError):
        height = 0
    content = (f"{name} operator rehearsal on {net['network'] or 'signet'} "
               f"at block {height}. Play sats only; real sats locked. "
               f"Your keys. Your node. Your table.")
    return {"kind": 1, "content": content, "signed": False,
            "note": "Draft only - sign with NIP-07/46, never paste a secret key."}

def simulated_drill():
    """Deterministic simulated restore drill (fixture data, labelled)."""
    steps = [
        ("seed_restore", "simulated", "Seed words never entered here; "
         "operator restores in LND directly on signet."),
        ("scb_restore", "simulated", "Fixture SCB hash recorded; real drill "
         "uses lncli restorechanbackup on the operator machine."),
        ("macaroon_scope", "checked", check_macaroon_perms(
            ["invoices:read", "invoices:write", "info:read"])["ok"]),
        ("watchtower", "documented", "Watchtower client config in runbook; "
         "live tower check is an operator-machine step."),
        ("kill_switch", "checked", kill_switch(False, True)["locked"]),
        ("reconciliation", "checked", reconcile(21000, 21000)["ok"]),
        ("nostr_announcement", "drafted",
         announcement_payload("21 Sats", "signet", 0)["signed"] is False),
        ("monitoring_alerts", "documented",
         "Health/audit endpoints + incident runbook; alert routing is "
         "operator-configured, tested in the live drill."),
    ]
    return {"drill": "simulated", "live_signet_run_claimed": False,
            "steps": [{"step": s, "mode": m, "detail": str(d)}
                      for s, m, d in steps],
            "remaining_gate": "Run docs/V20-OPERATOR-REHEARSAL.md on the "
                              "operator machine with signet Core+LND and "
                              "record evidence on Issue #14."}

def status(real_sats_allowed=False, dealer_node_pass=False):
    return {"version": "20-rehearsal-kit", "issue": 14,
            "kill_switch": kill_switch(real_sats_allowed, dealer_node_pass),
            "drill": simulated_drill(),
            "endpoints": ["/api/operator20", "/api/operator20/drill",
                          "/api/operator20/network",
                          "/api/operator20/macaroon",
                          "/api/operator20/reconcile",
                          "/api/operator20/announcement"]}
