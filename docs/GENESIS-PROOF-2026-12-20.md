# GENESIS PROOF — 2026-12-20 (Pass 3)

Live evidence, collected against the running table on 127.0.0.1:2121.
Stack state stated plainly: the game runs NATIVELY (Docker daemon is
down on this machine; the table itself is up). Tor SOCKS 9050 is down,
so onion reachability could not be probed — recorded, not faked.

## Endpoints (all live HTTP, this pass)

| Endpoint | Result |
|---|---|
| GET /gui | 200, 60,348 B |
| GET / (lobby) | 200 |
| GET /api/games | 200 |
| GET /api/leaderboard | 200 |
| GET /api/count18/heatmap | 200 |
| GET /api/history | 200, hash-chained ledger (entry_hash per row) |
| POST /api/guest | 200 — token + player issued, play 21,000 sats |
| POST /api/faucet | 200 |
| POST /api/withdraw (no confirm) | 400 `withdrawal needs confirm=true` |
| POST /api/withdraw (confirm, test invoice) | 400 `LNbits cashier is not configured yet` — exit NOT gated, honest error |
| GET /api/operator20 | kill_switch.locked true, real_sats_allowed false |
| GET /api/operator20/network?name=mainnet | ok false, mainnet_refused_for_rehearsal true |
| GET /api/operator20/network?name=signet | ok true |

## /api/health at proof time

- ok true · version 19 · release 19.0.0 · phase done · uptime 15,301 s
- Game: Block 980,976 · Round 14, shoe c70da1471148abc4
- Block hash 0000000000000000000066c3cff044e599151b1c5d5647ab3d22d174c2bd185a
- Proof chains: 74 hands (head 5d64e331…c3b33) · 209 payments (head e5d652ff…9cab)
- Spectators 1 · private_table true · access anyone

## Real-sats law (unchanged, verified)

- dealer_node: {pass: false, real_sats_allowed: false} — real sats LOCKED.
- Only way real sats run: dealer Bitcoin Core (RPC verified) + LND
  (direct REST verified) locally. No exceptions. Exits never gated.
- Deposits locked until funded + inbound + 2,100-sat proof.
- cashier_configured false — no mock LNbits, honest.
- No secrets anywhere in this document.

## Genesis / onion

- registry.genesis_url: http://2fjt3w2qmdkerrmssfd6sicix3gnnaq4vhz7du7sry4j3wz2bj4yitid.onion
- registry.genesis: false, genesis_badge: null — Genesis badge/deploy is
  Jarvis's publish step, not yet set by the table.
- Onion probe: FAILED (Tor 9050 not listening on this machine). Plain
  statement: onion evidence is PENDING Tor, not claimed.

## Honest gaps

1. Docker daemon down — table runs natively instead; Genesis container
   deploy pending.
2. Tor down — onion reachability unproven this pass.
3. Genesis badge not yet set in registry (Jarvis publish step).
