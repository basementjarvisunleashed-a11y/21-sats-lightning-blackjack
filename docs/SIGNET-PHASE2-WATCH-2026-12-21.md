# Signet Phase 2 watch — 2026-12-21 00:00–00:11 UTC (live, Acer)

Table commit: 24e3e03 (main, post PR #85). Pass: 4-live-signet-phase2-watch.
Verdict: **NOT synced — Phase 2 prep done, but Core IBD is the blocker.
STATUS = blocked (with ETA).** No seeds/passwords created by Jarvis
(operator task by design). No mainnet. No secrets recorded.

## 1. Core signet IBD — live RPC evidence

| Time UTC | blocks | headers | progress | IBD |
|---|---|---|---|---|
| 00:03:31 | 196,242 | 336,092 | 12.60% | true |
| 00:06:41 | 203,128 | 336,092 | 17.29% | true |
| 00:11:11 | 219,030 | 336,092 | 19.00% | true |

- chain=signet ✓, Core v31.0.0, txindex=1, debug.log advancing
  (UpdateTip live at 00:06:41Z).
- **Rate measured**: 00:09:24→00:10:25 UTC, 214,182→217,525 =
  **~3,288 blocks/min** sustained (Tor-only IBD, 10 onion peers).
- **ETA to headers==336,092 & IBD=false**: ~118,567 blocks remain at
  00:09 UTC → **≈ 36 min → ~00:47 UTC ±10** (signet tip can move;
  headers 336,092 stable across window).
- blocks==headers gate: **FALSE** (196k–219k of 336,092). Not ready.

## 2. Orphan 38334 listener — RESOLVED (was deviation 2)

`netstat`: 127.0.0.1:38334 LISTENING **owned by PID 5252** — the same
drill bitcoind that owns 38332/38333/38336/38337. 38334 is Core's
signet **onion bind port** (`listenonion=1` → P2P 38333+1), so this is
expected, not an orphan:
- Hidden service: khytek6fk3y6equjsmcjlxbvn6tv527zrm6vv6tk7wcj6ijj5qpuxfad.onion:38333 (getnetworkinfo localaddresses).
- onion_v3_private_key present in datadir ✓.
- Only ONE bitcoind.exe on the machine (PID 5252, 609→780 MB working set).
**Deviation 2 closed: no orphan process; port is the onion listener.**

## 3. Tor peers — verified

- 10 peers, **10/10 network=onion** (getpeerinfo), subver
  /Satoshi:31.0.0/, addrbind 127.0.0.1:57xxx via SOCKS proxy
  127.0.0.1:9050 (tor.exe PID 1616 LISTEN).
- First peer connected 1797807520 ≈ 2026-12-20T22:58:40Z — up since
  the Core start; connections stable, bytessent/recv advancing.
- ≥3 peers gate ✓ (10). onlynet=onion held throughout; no clearnet.

## 4. LND A/B start commands — PREPARED (operator runs these)

Configs staged and char-checked against runbook §4 (ZMQ 38336/38337,
cookie-path ref only — cookie contents never read/logged). Ports
10010-11 / 8081-82 / 9736-37 / 9911 all free. Binary
E:\LND\lnd-windows-amd64-v0.21.8-beta\lnd.exe v0.21.8-beta.

**Gate: run ONLY after §1 shows IBD=false and blocks==headers.**

```powershell
$Drill = 'E:\Bitcoin-Stack\Signet-Drill'
$Lnd   = 'E:\LND\lnd-windows-amd64-v0.21.8-beta'

# Terminal 1 — node A (table-side, wtclient)
& "$Lnd\lnd.exe" --lnddir="$Drill\lnd-a"
# Terminal 2 — node B (peer + watchtower)
& "$Lnd\lnd.exe" --lnddir="$Drill\lnd-b"

# After each node logs "Waiting to sync" / chain=signet confirmed:
# seed + password are typed BY THE OPERATOR at the lncli prompt only.
# Never pasted, never in chat/git/issue/screenshot (runbook §0).
& "$Lnd\lncli.exe" --network=signet --lnddir="$Drill\lnd-a" --rpcserver=127.0.0.1:10010 create
& "$Lnd\lncli.exe" --network=signet --lnddir="$Drill\lnd-a" --rpcserver=127.0.0.1:10010 getinfo
& "$Lnd\lncli.exe" --network=signet --lnddir="$Drill\lnd-b" --rpcserver=127.0.0.1:10011 create
& "$Lnd\lncli.exe" --network=signet --lnddir="$Drill\lnd-b" --rpcserver=127.0.0.1:10011 getinfo
```

Checks before `create`: getinfo chain=signet; deposit addr prefix tb1;
invoice prefix lnbtbc/lntbs. Abort §0 applies unchanged.

## 5. STATUS

- state: **blocked** (exact blocker: Core IBD 19.0% @ 00:11:11Z,
  ETA ~00:47 UTC ±10). Re-watch: `getblockchaininfo` until
  initialblockdownload=false && blocks==headers, then hand off to
  §4 commands above.
- Everything else in Phase 2 prep: done and verified this pass.
