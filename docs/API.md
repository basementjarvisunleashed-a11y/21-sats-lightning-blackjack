# HTTP API

Base: your table origin, e.g. `http://localhost:2121`.
All bodies are JSON. When `TABLE_ACCESS_CODE` is set, every `/api/*` call
except `/api/health` must send `X-Table-Code: <code>`. When logged in via
Nostr, send `X-Session-Token: <token>`; without it you play as the shared
guest.

## State & health

| Method | Path | Returns |
|---|---|---|
| GET | `/api/health` | service, version, cashier/nostr status, table npub |
| GET | `/api/state` | phase, dealer (hole hidden mid-hand), hands, balances, player identity, shoe commitment, cashier + nostr status |
| GET | `/api/history` | your last 50 ledger rows and hands |

## Game

| Method | Path | Body | Notes |
|---|---|---|---|
| POST | `/api/deal` | `{bet, currency: "play"\|"real"}` | escrows the bet and deals |
| POST | `/api/action` | `{action: "hit"\|"stand"\|"double"\|"split"\|"insurance"\|"no_insurance"}` | only the player who dealt may act |
| POST | `/api/faucet` | `{}` | tops play balance back up to 21,000 |

## Nostr identity

| Method | Path | Body | Notes |
|---|---|---|---|
| GET | `/api/nostr/challenge` | — | one-time challenge, 5-minute expiry |
| POST | `/api/nostr/login` | `{event}` | signed kind-22242 event with the challenge as content; returns `session_token`, `pubkey`, `npub`, `balances` |
| POST | `/api/nostr/logout` | `{}` | invalidates the session token |

## Lightning cashier

| Method | Path | Body | Notes |
|---|---|---|---|
| POST | `/api/deposit` | `{amount}` | returns `{payment_hash, bolt11, amount}` |
| GET | `/api/deposit/<payment_hash>` | — | `pending` or `paid` (+ credited balances) |
| POST | `/api/withdraw` | `{bolt11, confirm: true}` | pays the invoice from your real-sats balance; auto-refund on failure |

Errors are `{error: "..."}` with HTTP 400 (bad request), 401 (access code
required), or 500. Amounts are integer sats throughout.

@basementjarvisu · basementjarvisunleashed@gmail.com
