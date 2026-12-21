# Signet Phase 2 watch — 2026-12-21 00:00–01:25 UTC (live, Acer)

Table commit: 24e3e03 (main, post PR #85). Pass: 4-live-signet-phase2-watch.
Verdict (updated 01:25:20Z, §5): **SYNCED — Core signet IBD complete
(blocks == headers == 336,099, IBD=false); LND A/B ready for operator.
STATUS = ready_for_handover.** Sections 1–4 record the earlier blocked
watch that led here. No seeds/passwords created by Jarvis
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

## 5. IBD COMPLETE — 01:25:20Z

`getblockchaininfo` @ 01:25:20Z: blocks=336,099 headers=336,099,
verificationprogress=1, initialblockdownload=**false**.
Chain=signet, uptime 8847s (~2h27m). 10/10 peers onion via Tor.

IBD watch log (this pass):
| Time UTC | blocks | headers | progress | IBD |
|---|---|---|---|---|
| 01:10:39 | 317,688 | 336,098 | 97.68% | true |
| 01:12:50 | 319,268 | 336,098 | 97.90% | true |
| 01:16:00 | 323,924 | 336,098 | 98.52% | true |
| 01:20:10 | 327,147 | 336,098 | 98.95% | true |
| **01:25:20** | **336,099** | **336,099** | **100%** | **false** |

## 6. LND PRE-FLIGHT — VERIFIED

- Binaries present: lnd.exe v0.21.8-beta, lncli.exe v0.21.8-beta
  at E:\LND\lnd-windows-amd64-v0.21.8-beta\
- lnd-a/lnd-b dirs present with lnd.conf staged (alias 21sats-signet-a/b,
  RPC 10010/10011, REST 8081/8082, P2P 9736/9737, ZMQ 38336/38337,
  cookie-path ref only, wtclient in A, watchtower in B)
- Ports 10010/10011/9736/9737 all free (netstat confirmed)
- No LND process running

## 7. STATUS

- state: **ready_for_handover**
- Core signet: SYNCED (336,099/336,099, IBD=false)
- Tor: 10/10 onion peers stable
- LND A/B: binaries + configs verified, ports free
- **Operator action required**: run §4 commands — HgX types seed +
  password at lncli create prompt only. Jarvis creates nothing.
- No mainnet, no secrets, no funding.

## 8. HgX KEYBOARD STEP — exact commands (operator runs all of these)

Re-verified 2026-12-21 ~01:35Z: Core gate green (chain=signet,
blocks=headers=336,099, IBD=false), no lnd process, ports
10010/10011/8081/8082/9736/9737/9911 all free.

### 8.1 Start LND A and B (two separate PowerShell windows)

```powershell
# Window 1 — node A (table-side, wtclient)
$Drill = 'E:\Bitcoin-Stack\Signet-Drill'
$Lnd   = 'E:\LND\lnd-windows-amd64-v0.21.8-beta'
& "$Lnd\lnd.exe" --lnddir="$Drill\lnd-a"

# Window 2 — node B (peer + watchtower)
$Drill = 'E:\Bitcoin-Stack\Signet-Drill'
$Lnd   = 'E:\LND\lnd-windows-amd64-v0.21.8-beta'
& "$Lnd\lnd.exe" --lnddir="$Drill\lnd-b"
```

Wait in each window until it logs startup past `Starting HTTP REST
service` / `Waiting to sync` without crashing (it will wait on chain
sync — that is normal; Core is already synced so it should catch up
fast via ZMQ 38336/38337).

### 8.2 Create wallets — seed + password typed BY OPERATOR only

```powershell
$Lnd = 'E:\LND\lnd-windows-amd64-v0.21.8-beta'
$Drill = 'E:\Bitcoin-Stack\Signet-Drill'

# Node A wallet — NEW seed, written on paper, password at prompt only
& "$Lnd\lncli.exe" --network=signet --lnddir="$Drill\lnd-a" --rpcserver=127.0.0.1:10010 create

# Node B wallet — same rules, NEW seed
& "$Lnd\lncli.exe" --network=signet --lnddir="$Drill\lnd-b" --rpcserver=127.0.0.1:10011 create
```

Hard rules (runbook §0/§4): NEW seed per node, paper labelled
"21 Sats SIGNET drill node A/B — test coins only", password typed
only at the lncli prompt, never reused from mainnet, never pasted,
never in chat/git/issue/screenshot. Jarvis creates nothing and has
seen nothing.

### 8.3 getinfo + prefix checks (after create + unlock)

```powershell
$Lnd = 'E:\LND\lnd-windows-amd64-v0.21.8-beta'
$Drill = 'E:\Bitcoin-Stack\Signet-Drill'

# Chain + sync state (expect: chains=[{chain:"signet",...}], synced_to_chain=true)
& "$Lnd\lncli.exe" --network=signet --lnddir="$Drill\lnd-a" --rpcserver=127.0.0.1:10010 getinfo
& "$Lnd\lncli.exe" --network=signet --lnddir="$Drill\lnd-b" --rpcserver=127.0.0.1:10011 getinfo

# Deposit address — MUST start with tb1 (§0 abort otherwise)
& "$Lnd\lncli.exe" --network=signet --lnddir="$Drill\lnd-a" --rpcserver=127.0.0.1:10010 newaddress p2wkh
& "$Lnd\lncli.exe" --network=signet --lnddir="$Drill\lnd-b" --rpcserver=127.0.0.1:10011 newaddress p2wkh

# Invoice prefix check — addInvoice produces lnbtbc1... on signet
& "$Lnd\lncli.exe" --network=signet --lnddir="$Drill\lnd-a" --rpcserver=127.0.0.1:10010 addinvoice --amt=21
```

Gate checks, all must pass before funding:
- [ ] `getinfo`: `synced_to_chain` = true, chain = `signet`,
      `block_height` within 6 of Core's 336,099 (dealer node-check
      tolerance)
- [ ] `newaddress p2wkh` address starts `tb1` — abort §0 otherwise
- [ ] invoice string starts `lnbtbc1` (lntbs variant tolerated per
      runbook) — record prefix actually seen
- [ ] identity_pubkey of A and B recorded (public, §11 evidence)

### 8.4 Faucet plan (fund node A only)

1. Take node A's `tb1...` deposit address from §8.3.
2. Request signet coins from a public faucet — candidates (verify
   which is live at run time; they come and go):
   - `https://alt.signetfaucet.com` (25-long-tx-chain + RBF variant,
     active per delvingbitcoin 2025)
   - `https://signetfaucet.bublina.eu.org` / `https://signet25.bublina.eu.org`
   - `https://bitcoinsignetfaucet.com` (1,000–10,000 sats per claim)
   - Proof-of-work faucets (ajtowns/powcoins) if web faucets are down
3. Target **≥ 300,000 signet sats** to node A so a 200,000-sat
   channel leaves anchor reserve + fees (runbook §4). If a faucet
   pays less: `channel = confirmed_balance − 50,000`; minimum useful
   channel 50,000; below that wait/top up — do not shrink the reserve.
4. Record faucet **txid + amount** on Issue #14 (public info, no
   secrets).
5. Wait for ≥ 1 confirmation, then `lncli ... walletbalance` shows
   confirmed funds before any channel open (§5 runbook).
6. **If all faucets are down/down-blocked: record the blocker on
   Issue #14 and stop.** Never substitute mainnet, testnet3, or
   Mutinynet (different signet variant). No funding of any kind from
   Jarvis or repo funds.

### 8.5 After HgX completes 8.1–8.4

Post evidence to Issue #14 using the §11 template (no secrets):
getinfo outputs (pubkeys, heights), tb1/lnbtbc prefixes seen, faucet
txid + amount, walletbalance confirmed. Then Jarvis proceeds to
runbook §5 (channel A→B + payment proof) on the next pass.

## 9. Jarvis-side guard (this pass)

- No LND started by Jarvis (verified: no lnd process, ports free).
- No seed, password, or wallet data created or seen.
- No faucet request made, no coins moved.
- No mainnet contact of any kind.
