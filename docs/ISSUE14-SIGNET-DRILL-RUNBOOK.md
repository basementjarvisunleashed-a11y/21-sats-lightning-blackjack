# Issue #14 — exact signet drill runbook / checklist

Companion to [V20-OPERATOR-REHEARSAL.md](V20-OPERATOR-REHEARSAL.md).
That doc is the 10-step outline; this doc is the copy-paste execution
checklist for the LIVE drill on the operator machine. Nothing here has
been run yet: every box starts unchecked, and Issue #14 closes only
when the evidence table in §11 is posted on the issue.

**Network: signet only. No mainnet step exists in this runbook.**
Real sats stay LOCKED (`ALLOW_REAL_SATS=0`) for the whole drill.
Signet coins are worthless test coins; if any step appears to touch
mainnet, stop — that is a defect in execution, not a shortcut.

## 0. Hard rules (abort conditions)

Stop immediately, do not improvise, and record the abort on Issue #14
if any of these is true at any point:

- [ ] `getblockchaininfo` reports `"chain"` other than `"signet"`.
- [ ] LND `getinfo` reports a chain network other than `signet`.
- [ ] A deposit address does not start `tb1`, or an invoice does not
      start `lntbs` (signet BOLT11 prefix `tbs`).
- [ ] A step asks for the mainnet seed, mainnet macaroon, table key,
      or any production password. The drill uses NEW signet-only
      wallets whose seeds live on paper, typed only into `lncli`
      prompts on the operator machine — never into chat, git, an
      issue, a screenshot, or this checklist.
- [ ] `ALLOW_REAL_SATS` is not `0` on the table being checked.
- [ ] A drill directory or port collides with the production stack
      (see §1 — drill ports are deliberately offset).
- [ ] After the SCB restore in §10, the original node A would be
      restarted. Restoring force-closes channels; node A is retired
      permanently once node C restores from its seed + SCB. Running
      both is how channel state gets corrupted.

Secrets that must never be recorded anywhere: seed words, wallet
passwords, macaroon bytes/hex, SCB contents, Nostr secret key,
RPC cookie contents. Record only: versions, heights, peer counts,
public keys, txids, channel point, SCB SHA-256 + byte size, event
id, timestamps, pass/fail.

## 1. Topology, directories, ports

Three throwaway signet LND nodes against one signet Core, all on the
operator machine (Windows / PowerShell shown; paths are drill-only):

| Piece | Directory | Ports (loopback only) |
|---|---|---|
| Bitcoin Core (signet) | `E:\Bitcoin-Stack\Signet-Drill\core` | RPC 38332, P2P 38333, ZMQ 38336/38337 |
| LND A (table-side node) | `E:\Bitcoin-Stack\Signet-Drill\lnd-a` | gRPC 10010, REST 8081, P2P 9736 |
| LND B (peer + watchtower) | `E:\Bitcoin-Stack\Signet-Drill\lnd-b` | gRPC 10011, REST 8082, P2P 9737, tower 9911 |
| LND C (restore target, §10) | `E:\Bitcoin-Stack\Signet-Drill\lnd-c` | gRPC 10012, REST 8083, P2P 9738 |
| Evidence + SCB (local only) | `E:\Bitcoin-Stack\Signet-Drill\evidence` | — |

Same-machine watchtower/peer is a rehearsal of the mechanics only;
it is not production protection (one machine = one failure domain).
Production tower/peer placement is a Real Sats Runbook decision.

## 2. Phase 0 — preflight

```powershell
$Drill = 'E:\Bitcoin-Stack\Signet-Drill'
New-Item -ItemType Directory -Force "$Drill\core","$Drill\lnd-a","$Drill\lnd-b","$Drill\lnd-c","$Drill\evidence" | Out-Null
bitcoind --version; bitcoin-cli --version; lnd --version; lncli --version
# Verify every subcommand/flag used below exists in the installed build
# BEFORE relying on it (flag names differ across versions):
lncli create --help; lncli bakemacaroon --help; lncli exportchanbackup --help
lncli restorechanbackup --help; lncli tower --help; lncli wtclient --help
# Drill ports must be free (production stack keeps its own ports):
38332,38333,38336,38337,10010,8081,9736,10011,8082,9737,9911 |
  ForEach-Object { "$_ listening: $([bool](Get-NetTCPConnection -LocalPort $_ -State Listen -ErrorAction SilentlyContinue))" }
# Tor must be up for the Core-over-Tor step:
Test-NetConnection 127.0.0.1 -Port 9050
```

- [ ] Versions recorded in §11 (Core, LND, table commit SHA).
- [ ] All drill ports report `listening: False`.
- [ ] Tor SOCKS 9050 reachable. If not, start Tor first (normal
      stack routine order: Tor → Core → LND → Docker); do not
      silently fall back to clearnet — record a deviation instead.
- [ ] Table health shows real sats locked:
      `Invoke-RestMethod http://127.0.0.1:2121/api/operator20`
      → `kill_switch.locked` is `true`.
- [ ] Network guard negative test:
      `Invoke-RestMethod 'http://127.0.0.1:2121/api/operator20/network?name=mainnet'`
      → `ok` is `false`, `mainnet_refused_for_rehearsal` is `true`;
      `...?name=signet` → `ok` is `true`.

## 3. Phase 1 — Bitcoin Core signet sync (step 1 of outline)

Write `$Drill\core\bitcoin.conf` exactly:

```ini
signet=1
server=1
txindex=1
[signet]
rpcbind=127.0.0.1
rpcport=38332
port=38333
zmqpubrawblock=tcp://127.0.0.1:38336
zmqpubrawtx=tcp://127.0.0.1:38337
proxy=127.0.0.1:9050
listenonion=1
onlynet=onion
listen=1
```

> Verified on the Acer 2026-12-20: `listen=1` is required
> (`onlynet=onion` otherwise implies `-listen=0`, which Core
> rejects together with `listenonion=1`), and ZMQ must not use
> 38334 — that is Core's signet onion bind port (P2P 38333 + 1);
> binding ZMQ there fails with "Failed to listen on any port".

```powershell
bitcoind -datadir="$Drill\core" -daemon
bitcoin-cli -signet -datadir="$Drill\core" getblockchaininfo
bitcoin-cli -signet -datadir="$Drill\core" getnetworkinfo
bitcoin-cli -signet -datadir="$Drill\core" getpeerinfo
```

Wait for sync; re-run `getblockchaininfo` until all hold:

- [ ] `"chain": "signet"` (anything else = abort, §0).
- [ ] `"initialblockdownload": false` and `blocks` == `headers`.
- [ ] Peer count ≥ 3; record height, best-block hash, peer count,
      sync start/finish UTC in §11.
- [ ] If zero peers after 30 minutes on `onlynet=onion`: stop,
      record it, and only relax `onlynet` as a written deviation
      on Issue #14 — never silently.

## 4. Phase 2 — LND nodes A and B (steps 2, 6)

Write `$Drill\lnd-a\lnd.conf` (B differs only in alias/ports and the
`[watchtower]` block; A gets `[wtclient]`):

```ini
[Application Options]
alias=21sats-signet-a
rpclisten=127.0.0.1:10010
restlisten=127.0.0.1:8081
listen=127.0.0.1:9736
[Bitcoin]
bitcoin.active=true
bitcoin.signet=true
bitcoin.node=bitcoind
[bitcoind]
bitcoind.rpchost=127.0.0.1:38332
bitcoind.zmqpubrawblock=tcp://127.0.0.1:38336
bitcoind.zmqpubrawtx=tcp://127.0.0.1:38337
bitcoind.rpccookiepath=E:\Bitcoin-Stack\Signet-Drill\core\signet\.cookie
[wtclient]
wtclient.active=true
```

Node B: `alias=21sats-signet-b`, ports 10011/8082/9737, and instead
of `[wtclient]`:

```ini
[watchtower]
watchtower.active=true
watchtower.listen=127.0.0.1:9911
```

Start each node in its own terminal, create its wallet, unlock:

```powershell
lnd --lnddir="$Drill\lnd-a"          # terminal 1 (repeat for lnd-b)
lncli --network=signet --lnddir="$Drill\lnd-a" --rpcserver=127.0.0.1:10010 create
lncli --network=signet --lnddir="$Drill\lnd-a" --rpcserver=127.0.0.1:10010 getinfo
lncli --network=signet --lnddir="$Drill\lnd-a" --rpcserver=127.0.0.1:10010 newaddress p2wkh
```

Wallet creation rules: NEW seed per node, written on paper labelled
"21 Sats SIGNET drill node A/B — test coins only", password typed
only at the `lncli` prompt. Never reuse a mainnet seed; never
photograph or type the words anywhere else.

- [ ] `getinfo`: `synced_to_chain` true, chain network `signet`,
      `block_height` within 6 of Core height (same tolerance the
      dealer node-check enforces). Record both identity pubkeys
      (public) in §11.
- [ ] Deposit address starts `tb1` (§0 abort otherwise).
- [ ] Fund node A from a signet faucet (e.g. signetfaucet.com) to
      that `tb1` address. Target ≥ 300,000 signet sats so a
      200,000-sat channel leaves anchor reserve + fees. If the
      faucet pays less: `channel = confirmed_balance - 50,000`,
      minimum useful channel 50,000; below that, wait/top up —
      do not shrink the reserve. Record faucet txid + amount.
      A faucet is the one external dependency; if it is down,
      record the blocker on Issue #14 rather than substituting
      mainnet or a different network. (Mutinynet is a different
      signet variant — not a substitute for default signet here.)
- [ ] `lncli ... walletbalance` shows the funds confirmed
      (≥ 1 confirmation) before opening a channel.

## 5. Phase 3 — channel A→B and payment proof (step 4, first half)

```powershell
# B identity pubkey from its getinfo, then from A:
lncli --network=signet --lnddir="$Drill\lnd-a" --rpcserver=127.0.0.1:10010 connect <B_pubkey>@127.0.0.1:9737
lncli --network=signet --lnddir="$Drill\lnd-a" --rpcserver=127.0.0.1:10010 openchannel --node_key=<B_pubkey> --local_amt=200000
lncli --network=signet --lnddir="$Drill\lnd-a" --rpcserver=127.0.0.1:10010 pendingchannels
lncli --network=signet --lnddir="$Drill\lnd-a" --rpcserver=127.0.0.1:10010 listchannels
# B creates a 2,100 signet-sat invoice; A pays it (proof-cycle size):
lncli --network=signet --lnddir="$Drill\lnd-b" --rpcserver=127.0.0.1:10011 addinvoice --amt=2100 --memo="21sats signet drill"
lncli --network=signet --lnddir="$Drill\lnd-a" --rpcserver=127.0.0.1:10010 payinvoice --force <lntbs_invoice>
```

- [ ] Invoice starts `lntbs` (§0 abort otherwise).
- [ ] Channel `active: true` after confirmations; record channel
      point, capacity, local/remote balance, blocks waited.
- [ ] 2,100-sat payment settles; record payment hash + preimage
      check (`listpayments` status `SUCCEEDED`). B then pays a
      2,100-sat invoice back to A so both directions are proven;
      record both hashes.
- [ ] Inbound/outbound understood from `listchannels` balances:
      A's outbound = local balance, inbound = remote balance.
      (This is the signet rehearsal of the inbound-liquidity lesson
      in REAL-SATS-RUNBOOK.md — no real sats involved.)

## 6. Phase 4 — least-privilege macaroon (step 3)

```powershell
lncli --network=signet --lnddir="$Drill\lnd-a" --rpcserver=127.0.0.1:10010 bakemacaroon invoices:read invoices:write info:read --save_to="$Drill\evidence\table-signet.macaroon"
Invoke-RestMethod 'http://127.0.0.1:2121/api/operator20/macaroon?perms=invoices:read,invoices:write,info:read'
Invoke-RestMethod 'http://127.0.0.1:2121/api/operator20/macaroon?perms=admin,onchain:write'
```

- [ ] Baked macaroon holds exactly `invoices:read`,
      `invoices:write`, `info:read` — nothing else.
- [ ] Endpoint check: first call `ok: true`; negative test
      `ok: false` with `forbidden_present` naming both perms.
- [ ] Macaroon file stays in the drill evidence dir with operator-
      only ACL; its bytes/hex are never printed, pasted, or
      committed. It is a signet credential for a throwaway node —
      it must never be wired into the production table env.
- [ ] Confirm the admin macaroon was never copied out of
      `lnd-a\data\chain\bitcoin\signet\`.

## 7. Phase 5 — watchtower client (step 6)

```powershell
lncli --network=signet --lnddir="$Drill\lnd-b" --rpcserver=127.0.0.1:10011 tower info
lncli --network=signet --lnddir="$Drill\lnd-a" --rpcserver=127.0.0.1:10010 wtclient add <tower_pubkey>@127.0.0.1:9911
lncli --network=signet --lnddir="$Drill\lnd-a" --rpcserver=127.0.0.1:10010 wtclient towers
lncli --network=signet --lnddir="$Drill\lnd-a" --rpcserver=127.0.0.1:10010 wtclient stats
```

- [ ] Tower pubkey (public) recorded in §11; `wtclient towers`
      shows the tower with an active session.
- [ ] After the §5 payments, `wtclient stats` shows backups sent
      > 0. If it stays 0, wait for the next channel update (one
      more 21-sat payment A→B) and re-check; record the count.
- [ ] Honest label in evidence: same-machine tower, mechanics
      rehearsed, production placement still open.

## 8. Phase 6 — kill switch, reconciliation, monitoring (steps 7, 8, 10)

```powershell
Invoke-RestMethod http://127.0.0.1:2121/api/operator20
Invoke-RestMethod http://127.0.0.1:2121/api/health
Invoke-RestMethod http://127.0.0.1:2121/api/audit
Invoke-RestMethod 'http://127.0.0.1:2121/api/operator20/reconcile?ledger=<sats>&cashier=<sats>'
```

- [ ] Kill switch: `kill_switch.locked` is `true` with
      `ALLOW_REAL_SATS=0`; a play-sats hand still deals and
      settles exactly; a withdrawal attempt is never blocked by
      the lock (exits never gated — with signet/play funds only).
- [ ] Reconciliation: ledger figure = table ledger total for the
      drill account, cashier figure = node A channel + on-chain
      signet balance attributable to the drill; endpoint returns
      `drift_sats: 0`. Any non-zero drift is investigated and
      explained in §11, never rounded away.
- [ ] Monitoring/alert test: stop node A
      (`lncli ... stop`), confirm the health/audit watch the
      operator actually uses fires (record channel + latency),
      restart A, unlock at the prompt, confirm recovery and
      `synced_to_chain` again. If no alert routing exists yet,
      that is a recorded FAIL for this box, not a pass.
- [ ] Incident walk: read REAL-SATS-RUNBOOK.md end to end against
      the drill topology and note every step that would differ on
      mainnet (funding, inbound, gate lift) — those stay gated.

## 9. Phase 7 — Nostr announcement (step 9)

```powershell
Invoke-RestMethod 'http://127.0.0.1:2121/api/operator20/announcement?table=21%20Sats&network=signet&height=<core_height>'
```

- [ ] Draft reviewed: says signet rehearsal, play sats only, real
      sats locked. Signed in the operator's signer (NIP-07/46) —
      secret key never pasted into the table, chat, or git.
- [ ] Published to the operator's own relay; record event id +
      relay URL (public) in §11. Verify by fetching the event
      back from the relay.

## 10. Phase 8 — SCB export + restore drill (steps 4–5, the core gate)

Export first, while A is healthy and the channel is active:

```powershell
lncli --network=signet --lnddir="$Drill\lnd-a" --rpcserver=127.0.0.1:10010 exportchanbackup --all --output_file="$Drill\evidence\channel.backup"
Get-FileHash "$Drill\evidence\channel.backup" -Algorithm SHA256
(Get-Item "$Drill\evidence\channel.backup").Length
Copy-Item "$Drill\evidence\channel.backup" '<offline_media_path>\channel.backup'
```

- [ ] SCB SHA-256 + byte size recorded in §11; contents never
      printed or committed; one offline copy made and verified
      by re-hashing the copy.

Then the restore. **This force-closes the A→B channel.** Node B
must stay online for the whole phase. Node A never starts again.

```powershell
lncli --network=signet --lnddir="$Drill\lnd-a" --rpcserver=127.0.0.1:10010 stop
# Node C config = node A config with alias 21sats-signet-c, ports
# 10012/8083/9738, fresh empty lnd-c directory:
lnd --lnddir="$Drill\lnd-c"          # own terminal
lncli --network=signet --lnddir="$Drill\lnd-c" --rpcserver=127.0.0.1:10012 create
#   ^ choose "restore existing seed", type node A's paper seed at
#     the prompt only; set a new wallet password.
lncli --network=signet --lnddir="$Drill\lnd-c" --rpcserver=127.0.0.1:10012 restorechanbackup --multi_file="$Drill\evidence\channel.backup"
lncli --network=signet --lnddir="$Drill\lnd-c" --rpcserver=127.0.0.1:10012 pendingchannels
lncli --network=signet --lnddir="$Drill\lnd-c" --rpcserver=127.0.0.1:10012 walletbalance
```

- [ ] Restore accepted; `pendingchannels` shows the channel in
      `pending_force_closing_channels` with the expected channel
      point. Record restore start UTC.
- [ ] Force-close tx confirms; after the CSV timelock the swept
      balance lands in C's on-chain wallet. Signet blocks are
      ~10 minutes, so this wait is measured in hours, not
      minutes — record each milestone (broadcast, confirmed,
      swept) with heights. Do not declare the drill done early.
- [ ] Final `walletbalance` on C reconciles: pre-restore channel
      local balance + on-chain balance − force-close/sweep fees
      = swept total, to the sat. Record the three numbers.
- [ ] Node A directory is renamed `lnd-a-RETIRED-do-not-start`
      so it cannot be relaunched by accident. Its paper seed is
      now node C's seed — re-label the paper accordingly.
- [ ] B's view recorded too: B saw the force close, B's balance
      after close reconciles the same way.

## 11. Evidence template — post on Issue #14 (no secrets)

```text
Signet drill evidence — <date UTC>, operator machine
Table commit: <sha>  Core: <version>  LND: <version>
1 Core signet: height <h>, hash <bestblockhash>, peers <n>, IBD false,
  sync <start>→<finish> UTC, Tor-only: yes/deviation <note>
2 LND A/B: pubkeys <A> <B>, synced, height delta vs Core <n>,
  faucet txid <txid>, <amount> signet sats
3 Channel: point <txid:vout>, capacity <sats>, active after <n> blocks;
  payments A→B 2100 hash <h>, B→A 2100 hash <h>
4 Macaroon: perms invoices:read,invoices:write,info:read; endpoint
  ok:true; admin negative test ok:false
5 Watchtower: tower pubkey <pk>, session active, backups sent <n>
  (same-machine rehearsal)
6 Kill switch locked:true, play hand settled, exit not blocked;
  reconcile drift_sats: 0; alert test fired in <s>s via <channel>
7 Nostr: event <id> on <relay>, fetched back OK
8 SCB: sha256 <hash>, <bytes> bytes, offline copy hash-verified
9 Restore: C restored <UTC>, force-close tx <txid>, swept at height
  <h>, balance reconciles <a>+<b>-<fees>=<total>; A retired
Acceptance: [ ] SCB+seed restore  [ ] least-privilege macaroons
            [ ] monitoring/alerts + incident runbook
Real sats: still LOCKED. Mainnet untouched.
```

Issue #14 acceptance mapping: box 1 = §10, box 2 = §6,
box 3 = §8. All three plus §3–§5, §7, §9 evidence = closable.
Anything less stays open with the gap named.

## 12. Failure modes (record, don't force)

| Symptom | Likely cause | Action |
|---|---|---|
| Core 0 peers | Tor down / `onlynet=onion` too strict | §3 deviation path |
| LND won't sync | ZMQ ports/cookie path mismatch | Compare §3/§4 configs char-for-char |
| Faucet empty/down | External dependency | Record blocker; retry later; never substitute network |
| Channel stuck pending | Funding tx unconfirmed / B offline | Check `pendingchannels`, keep B up |
| `wtclient stats` backups 0 | No channel update since session start | One 21-sat payment, re-check (§7) |
| Restore rejected | Wrong seed for SCB / C not fresh | Stop; verify paper label; fresh `lnd-c` only |
| Sweep not landing | CSV timelock not yet mature | Wait; check `pendingchannels` maturity height |
| Drift ≠ 0 | Ledger vs cashier mismatch | Investigate to the sat; never round (§8) |

## 13. Cleanup / retention

- [ ] Keep: evidence table on Issue #14, SCB offline copy, paper
      seed (now node C), this runbook with boxes ticked locally.
- [ ] Drill nodes B/C and signet Core may be stopped; directories
      kept until Issue #14 closes, then deletable as test data.
      Node A stays retired regardless (§10).
- [ ] Nothing from `Signet-Drill\` is committed to git. If a file
      from the drill ever appears in a diff, stop the push.

HGX Arcade · HGX Engineering · Jarvis
