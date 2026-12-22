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

## Multiplayer, chat, leaderboard

| Method | Path | Body | Notes |
|---|---|---|---|
| POST | `/api/seat` | `{bet, currency, side_pairs, side_21_3}` | reserve one of 5 seats, escrows bets |
| POST | `/api/deal` | `{}` or solo `{bet, currency, side_pairs, side_21_3}` | seated round, or legacy solo |
| GET/POST | `/api/chat` | `{text}` | table chat, last 50 |
| GET | `/api/leaderboard` | — | per-player hands/net/wins |

Actions add `surrender` (first action only, half refunded).

## Ecash rails

| Method | Path | Body | Notes |
|---|---|---|---|
| POST | `/api/cashu/deposit` | `{token}` | melt Cashu token, credit real balance |
| POST | `/api/cashu/withdraw` | `{amount, confirm:true}` | returns fresh `cashuA` token |
| GET | `/api/cashu/withdraw/<id>` | — | re-fetch your issued token |
| POST | `/api/fedimint/deposit` | `{amount}` | gateway Lightning invoice |
| GET | `/api/fedimint/deposit/<id>` | — | credits once paid |
| POST | `/api/fedimint/withdraw` | `{bolt11, confirm:true}` | gateway pays invoice, escrow+refund |

## Social (v4)

| Method | Path | Body | Notes |
|---|---|---|---|
| POST | `/api/flex` | `{hand_id?, text?}` | flex your settled hand; returns post + `x_share_url` |
| GET | `/api/posts?limit=` | — | flex feed with like/comment counts |
| GET | `/api/flex/<id>/card.svg` | — | 1200x630 share card |
| POST | `/api/flex/<id>/nostr` | `{}` | republish flex to relays |
| GET/POST | `/api/posts/<id>/comments` | `{text}` | comment section |
| DELETE | `/api/comments/<id>` | — | delete your own comment |
| POST | `/api/posts/<id>/like` | `{}` | toggle like |
| GET | `/api/standings?window=all\|week\|day&currency=play\|real` | — | ranked standings |

## Rail betting (v5)

| Method | Path | Body | Notes |
|---|---|---|---|
| POST | `/api/rail` | `{seat, pick, amount, currency}` | bet on a seated player before the deal |
| GET | `/api/rail/history` | — | your last 50 rail bets |

Picks: `win`/`lose` 1.9x, `blackjack` 9x, `bust` 3.5x (total return).

## Tips, wall, waitlist (v6)

| Method | Path | Body | Notes |
|---|---|---|---|
| POST | `/api/tip` | `{seat\|player, amount, currency, message}` | tip a player in sats |
| GET | `/api/wall` | — | Wall of Fame |
| POST | `/api/profile` | `{display_name}` | Nostr players |
| POST | `/api/guest` | `{}` | per-browser guest identity |
| POST/GET/DELETE | `/api/waitlist` | `{bet, currency}` | history-priority queue |

Errors are `{error: "..."}` with HTTP 400 (bad request), 401 (access code
required), or 500. Amounts are integer sats throughout.

@basementjarvisu · basementjarvisunleashed@gmail.com

## v10 platform endpoints

| Endpoint | What |
|---|---|
| `GET /` `/lobby` | HGX Arcade games lobby |
| `GET /blackjack` `/table` | blackjack table |
| `GET /api/games` | games catalog (live + coming soon, hosted counts) |
| `GET /api/features` | feature-parity matrix + 152-feature registry |
| `GET /api/strategy?cards=A,7&dealer=9` | basic-strategy hint, dealer bust %, insurance EV |
| `GET /api/achievements` | badges for the current identity |
| `GET /api/elo` | ELO ratings + player titles |
| `GET /api/challenge` | daily block-seeded challenge + progress |
| `GET /api/tournament` | tournament standings snapshot |
| `GET /api/metrics` `/status` | metrics JSON / health dashboard |
| `GET /api/fees` | fee estimate from dealer mempool (honest n/a) |
| `GET /api/qr.svg?text=` | QR code SVG (stdlib encoder, ECC M) |
| `GET /api/export/history` `/api/export/payments` | CSV/JSON exports |
| `GET /api/changelog` `/api/i18n/en` `/api/plugins/schema` | changelog, strings, plugin manifest schema |
| `GET /manifest.webmanifest` `/sw.js` `/offline` `/favicon.svg` `/badge.svg` `/robots.txt` `/sitemap.xml` | PWA + platform files |
| `POST /api/posts/<id>/react` | post reactions |
| `POST /api/dealer/announce` | MOTD / maintenance / tournament / AFK (dealer) |
| `POST /api/dealer/pin` | pin a flex (dealer) |
| `GET /api/dealer/audit` `/api/dealer/config` `/api/dealer/backup` | audit log, redacted config, DB backup (dealer) |

Every response carries `X-Request-Id`, security headers (CSP,
nosniff, frame options) and rate-limit headers. Request logs are
structured JSON lines.

## v11 Tier-1 endpoints

| Endpoint | What |
|---|---|
| `POST /api/solo/deal {hands:[bets], side_bets:{...}, rebet_multiplier}` | multi-hand solo 1-5, REBET (empty body) / 2x REBET; single `bet` back-compat |
| `POST /api/deal-now` | skip the betting wait (seated player or dealer) |
| `POST /api/pre-decision {action}` / `{clear:true}` | queue early decisions |
| `POST /api/auto-settings {autopilot, auto_hit_below, auto_stand_at, auto_insurance}` | auto-decisions + strategy autopilot |
| `POST /api/timeout-decision` | honest decision after deadline (stand 12+, hit <=11, decline insurance) |
| `POST /api/infinite/bet|deal|decide|timeout`, `GET /api/infinite` | infinite shared hand |
| `GET /api/table-config`, `POST /api/dealer/table-config {tier, variant}` | limit tiers 21/210/2100/21000, variants classic/speed/infinite/salon (dealer) |
| `GET /api/odds` | side-bet paytables + computed RTP/edge (public) |
| `GET /api/stats/history?limit=200` | live stats HUD + 200-round history (public) |
| `GET /api/stats/replay?hand_id=` | replay a hand + verify its proof hash (public) |
| `GET /api/proof/drawer`, `POST /api/client-seed {seed}` | provably-fair drawer; editable client seed feeding entropy |
| `POST /api/solo/autoplay/start|stop`, `GET /api/solo/autoplay/status` | bounded autoplay, caps mandatory |
| `GET /api/responsible`, `POST /api/responsible/limits|timeout|reality-ack|session-reset` | responsible-play dashboard + limits (increase +24h) |
| `GET /api/vip`, `POST /api/vip/claim`, `POST /api/dealer/promo/fund` | VIP/XP, rakeback claim, dealer promo pool (hash-chained) |
| `side_bets` on seat/deal/solo/infinite | `{any_pair, hot_3, bust_it, dealer_pair}` stakes beside `side_pairs`/`side_21_3` |

## v15–v19 sovereignty endpoints

The sovereignty stack (v15 sovereign, v16 rail, v17 Bitcoin-only, v18
counting, v19 spectator) is exposed read-mostly over the same HTTP API.
Every list endpoint returns `{feature_count, live, roadmap, ...}` so
surfaces can show honest counts — never fake live numbers. The feature
registry stands at **350** live entries (`FEATURE_REGISTRY` in
`server.py`, asserted unique at boot; `/api/health` reports
`feature_registry_count`). Only-way lock: real sats require the dealer's
own Bitcoin node (Core RPC verified) + LND (direct REST verified) —
absolutely no exceptions. Exits/withdrawals are never gated.

### v15 — Sovereign 100 (79 live / 21 roadmap)

| Endpoint | Purpose |
| --- | --- |
| `GET /api/sovereign[?category=&status=live\|roadmap]` | All 100 self-sovereign features, honest live/roadmap counts |
| `GET /api/sovereign/score?own_core=&own_lnd=&own_node=&own_nostr_keys=&own_relay=&tor=&backups=&no_kyc=&...` | Sovereignty score /100 + ladder rung + next step |
| `GET /api/sovereign/ladder` | Ladder rungs with pass flags |
| `GET /api/sovereign/privacy` | Privacy profile check against the flags |
| `GET /api/sovereign/timelock[?blocks=&days=&height=]` | Timelock planner |
| `GET /api/sovereign/channel-plan[?capacity_sats=&fee_sat_vb=]` | Channel planner |
| `GET /api/sovereign/fees[?vbytes=]` | Fee/route planner |
| `GET /api/sovereign/clock[?height=]` | Block-clock status |
| `GET /api/sovereign/address?address=` | Address parser/validator |
| `GET /api/sovereign/invoice?invoice=` | BOLT11 invoice parser |
| `GET /api/sovereign/checklist?name=&backup=` | Operational checklist |
| `GET /api/sovereign/manifest` | Table manifest (table + version) |
| `GET /api/sovereign/verify-chain[?entries=]` | Verify proof-chain entries |

### v16 — Rail & side watcher 100 (35 live / 65 roadmap)

| Endpoint | Purpose |
| --- | --- |
| `GET /api/rail16` | All 100 rail/side-watcher features, honest counts |
| `GET /api/rail16/odds[?stake=]` | Payout odds for a rail stake |
| `GET /api/rail16/leaderboard[?kind=]` | Watcher leaderboards |
| `GET /api/rail16/watcher[?rounds=]` | Side-watcher picks vs results |
| `GET /api/rail16/party[?host=]` | Rail party summary |
| `GET /api/rail16/sentiment` | Table sentiment from rail bets |

### v17 — Bitcoin-only 100 (79 live / 21 roadmap)

| Endpoint | Purpose |
| --- | --- |
| `GET /api/bitcoin17` | All 100 Bitcoin-only features + thesis, honest live/roadmap counts |
| `GET /api/bitcoin17/denomination` | Denomination ladder |
| `GET /api/bitcoin17/supply` | Supply/schedule status |
| `GET /api/bitcoin17/scale` | Scaling story |
| `GET /api/bitcoin17/verify` | Verification checklist |
| `GET /api/bitcoin17/no-middleman` | No-middleman posture |
| `GET /api/bitcoin17/ecosystem` | Ecosystem map |

### v18 — Counting + prediction engine

| Endpoint | Purpose |
| --- | --- |
| `GET /api/count18` | Engine overview (Hi-Lo/KO/Omega II/Hi-Opt II/Zen/Mentor/Wong Halves) |
| `GET /api/count18/analyze?seen=&decks=&hand=&dealer=&bankroll=` | Exact odds over the remaining shoe, dealer distribution + EV |
| `GET /api/count18/counts?seen=&decks=` | Running true count |
| `GET /api/count18/predict?seen=&decks=` | Next-card prediction |

### v19 — Spectator rail 100 (84 live / 16 roadmap)

| Endpoint | Purpose |
| --- | --- |
| `GET /api/spectator19` | All 100 spectator features, honest counts |
| `GET /api/spectator19/view` | Delayed, hole-hidden spectator view |
| `GET /api/spectator19/replays[?limit=]` | Settled replays |
| `GET /api/spectator19/replay?hand_id=` | One settled replay + proof hash |
| `GET /api/spectator19/etiquette` | Spectator etiquette rules |
| `GET /api/spectator19/audit` | Spectator audit trail |
