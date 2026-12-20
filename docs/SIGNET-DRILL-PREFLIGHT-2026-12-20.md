# SIGNET DRILL PRE-FLIGHT — 2026-12-20 (Pass 4)

Prep only per docs/ISSUE14-SIGNET-DRILL-RUNBOOK.md. Signet only, no
mainnet, no secrets. Issue #14 closes ONLY on live drill proof — this
pass does not close it.

## §2 pre-flight results (this machine, 2026-12-20 UTC)

| Check | Result |
|---|---|
| Table health /api/operator20 | ok — kill_switch.locked true, real_sats_allowed false |
| Network guard mainnet | ok — ok false, mainnet_refused_for_rehearsal true |
| Network guard signet | ok — ok true |
| Drill ports 38332-38335, 10010-10012, 8081-8083, 9736-9738, 9911 | all free (not listening) |
| Drill dirs E:\Bitcoin-Stack\Signet-Drill\{core,lnd-a,lnd-b,lnd-c,evidence} | created |
| Configs staged runbook-exact | core/bitcoin.conf (§3), lnd-a (§4), lnd-b (§4 + watchtower), lnd-c (§10) |
| Tor SOCKS 9050 | DOWN — no tor service installed/running. BLOCKER |
| bitcoind / bitcoin-cli / lnd / lncli binaries | NOT FOUND on PATH or under E:\Bitcoin-Stack. BLOCKER |

## Blockers before the live drill

1. Install Tor; verify SOCKS 9050 up (runbook: Core runs Tor-only,
   `onlynet=onion`; never silently fall back to clearnet).
2. Install Bitcoin Core + LND binaries; record versions for §11.
3. Signet faucet reachable (external dependency; if down, record
   blocker on Issue #14 — never substitute mainnet/mutinynet).

## §0 abort conditions (unchanged)

- Any chain other than signet → ABORT.
- Deposit/address not tb1 → ABORT.
- Mainnet anything → forbidden, gated separately.

## Evidence

§11 template to be filled on Issue #14 at live drill time. Staged
configs contain no secrets (no cookies, no seeds, no invoices).
