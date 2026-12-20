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


## Update — Tor/binaries ready, signet Core syncing (2026-12-20 evening ET)

Earlier the same evening, Jarvis verified on the Acer that the two
blockers above were a PATH/sandbox miss, not missing software, and
started Tor + signet Core: Tor SOCKS 9050 up persistent (detached
via WMI; an SSH-session start dies on disconnect), onion Tor 9150
also up; Core v31.0.0 and LND/lncli 0.21.8-beta at the runbook
paths; drill ports free before start; table guard locked; signet
Core running Tor-only with 6 outbound onion peers and headers
presyncing (presynced_headers 18000 at first check). Two runbook
defects were found and fixed in the staged configs (backups kept
as `*.pre-*-fix.bak` on the Acer): `listen=1` required with
`onlynet=onion` + `listenonion=1`, and ZMQ moved 38334/38335 ->
38336/38337 because 38334 is Core's signet onion bind port.
Peer/IBD figures are superseded by §2-LIVE below.

## §2-LIVE Acer re-preflight (2026-12-20 ~23:07 UTC) — supersedes 21:32 run

The 21:32 run recorded "Tor down / binaries missing" — that was the
sandbox container, NOT the Acer. Live Acer results:

| Check | Result |
|---|---|
| Tor | RUNNING (service, tor.exe). torrc: SocksPort 9050, ControlPort 9051, CookieAuth 1, DataDir E:\Tor\Data. End-to-end proof: drill Core peers all via proxy 127.0.0.1:9050. Started earlier; this pass started nothing |
| bitcoind/bitcoin-cli | E:\Bitcoin\daemon\ v31.0.0 ✓ (runbook §1 path verified) |
| lnd/lncli | E:\LND\lnd-windows-amd64-v0.21.8-beta\ v0.21.8-beta ✓ |
| Drill Core | ALREADY RUNNING (PID 5252, started 22:58:09Z by operator, not by this pass). datadir E:\Bitcoin-Stack\Signet-Drill\core\signet. chain=signet ✓. IBD true — blockheader pre-sync 266,000/~336k ≈ 79% @ 23:06:57Z. 10 connections, all via Tor. RPC 38332 (loopback), P2P 38333 |
| LND a/b/c | NOT started. Ports 10010-12 / 8081-83 / 9736-38 / 9911 all free ✓. Configs staged §4/§10, no secrets (cookie-path refs only; cookie contents never logged) |
| Table guard | /api/operator20: kill_switch locked=true, real_sats_allowed=false, dealer_node_pass=false ✓ (ALLOW_REAL_SATS=0 satisfied). mainnet refused ✓ / signet ok ✓ |
| Prod collision | No prod bitcoind/lnd/docker running ✓. Drill ports held only by drill Core (expected mid-drill) |

### Deviations (written, never silent — §0/§3 rule)
1. Staged bitcoin.conf + lnd-a/b/c.conf use ZMQ 38336/38337; runbook §3
   table says 38334/38335. Running node matches the STAGED config (log
   "Config file arg: zmqpubrawblock=...38336"). Resolve before Phase 2:
   update runbook table OR record written deviation on Issue #14.
2. 22:58:01Z start attempt with old ZMQ 38334/38335 config failed to
   bind ("Failed to listen on any port", evidence/core-out.txt); running
   instance loaded 8s later with staged config. An orphan 127.0.0.1:38334
   listener remains — verify before Phase 2 (only one bitcoind process).

**Resolution (publish update after PR #84 merged 331f88a):**
deviation 1 is resolved — `ISSUE14-SIGNET-DRILL-RUNBOOK.md` now
uses ZMQ 38336/38337 throughout and includes `listen=1` with the
verified-on-Acer note. Deviation 2 (orphan 127.0.0.1:38334
listener) remains open and must be verified before Phase 2.

### Abort conditions §0 — verified this pass
- chain != signet → abort: N/A, chain=signet confirmed via RPC ✓
- ALLOW_REAL_SATS != 0 → abort: satisfied (locked, false) ✓
- mainnet seed/secret staged → abort: none staged; grep of configs clean ✓
- drill dir/port collision with prod → abort: no prod stack running ✓
- LND getinfo chain / tb1-lntbs prefix / SCB restore checks: N/A until
  Phase 2+ (not run this pass)

### Faucet plan (§5 — NO funding this pass)
External dependency = signet faucet (signetfaucet.com), the ONLY one.
At drill funding time: target ≥300k sats; fallback channel-balance-50k;
min 50k; record faucet txid + amount + UTC in §11. Faucet down → record
blocker on Issue #14; NEVER substitute network (mutinynet is not a
substitute). No funding executed; no mainnet; no secrets.

### Verdict
READY for Phase 1 completion (await IBD: blocks==headers, peers ≥3, then
record height/hash/peers/times in §11). Phase 2 blocked on: LND start
decision + faucet funding. Issue #14 stays OPEN — closes only on live
drill proof.
