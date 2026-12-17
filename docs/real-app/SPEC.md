# HGX Arcade — Real App Engineering Specification

**Phase 0: specification only. No app code is authorized by this document.**
Status: DRAFT for HgX approval · Date: 2026-12-16 · Supersedes: v1–v15 demo ("vibe-coded", frozen)

Thesis (unchanged): incentivize everyone to run their own Bitcoin node + LND +
Nostr. Self-sovereign degeneracy / betting / gambling. The game is the
incentive; the operator's own stack is the product. Everything else is cut
until the core loop works in HgX's hands, provably, under load.

---

## 1. Honest audit of the current demo

Audited 2026-12-16 from `lightning-blackjack-repo/` staging + live endpoints.
Claims below are only what was measured or read in code. Everything else the
demo claimed is treated as **unproven**.

### 1.1 What measurably exists

| Item | Evidence |
|---|---|
| Lobby + table pages answer | `hgx.tailde0a74.ts.net` 200 (~0.5s), GitHub Pages 200 (~0.55s) |
| Health endpoint answers | `/api/health` ok, version 14, proof chains 18 hands / 39 payments |
| Server compiles | `python3 -m py_compile server.py nostr.py` OK |
| Code volume | `server.py` 10,314 lines / 476KB, 398 functions, ~132 `/api/*` routes; `nostr.py` 731; frontends are single HTML files (39KB table, 20KB lobby, 47KB website) with inline untyped JS |
| Tests exist | 8 files, 3,800 lines; suite reported 166 green, with 1 known flaky shared-state test |
| Self-host packaging exists | Dockerfile (python:3.12-slim), compose (localhost bind, read-only FS), `install.sh` |
| Real sats default off | `ALLOW_REAL_SATS=0` default; server-side gate added in perfect pass |

### 1.2 Critical finding — secret key is public

**`data/nostr_table_key.json` is present in the public GitHub repo**
(anonymous raw fetch returns 200; listed in the recursive tree). The table's
Nostr secret key must be considered compromised. Anyone can sign as the
table: fake standings, fake proofs, impersonation.

Required remediation (before any real-sats or trust claim):
1. Rotate the table keypair on the Acer; publish rotation signed by new key
   (old key signature proves nothing now).
2. Remove the file from repo HEAD **and purge git history** (history rewrite
   + force-push, or fresh repo). HEAD removal alone is insufficient.
3. Add `.gitignore` + CI secret-scanning gate so `data/`, `*.db`, `*key*`,
   `config/cashier.json` can never be committed again.
4. Audit how it was pushed: the snapshot-sync manifest
   (`lightning-blackjack-repo.muse-github-snapshot-sync.json`) lists
   `data/nostr_table_key.json` — the sync tooling included it. Scrub-audit
   claims in prior reports were wrong on this point.

The local staging `data/blackjack.db` (954KB) is **not** on GitHub (404) —
verified. No user screenshots in repo tree — verified.

### 1.3 Why it cannot scale / does not work as a product

1. **Monolith, global state.** One 10k-line file, one global `GAME` dict, one
   `threading.RLock` around requests. Every player action serializes behind
   every other. One table per process. No horizontal scaling path.
2. **Stdlib HTTP server.** `ThreadingHTTPServer`: no HTTP/2, no WebSockets,
   polling frontends (`setInterval` + fetch). Turn timers, chat, seat state
   all ride polling — laggy, racy, battery-hungry on iPhone.
3. **SQLite, ad-hoc schema.** New connection per call, `ALTER TABLE ADD
   COLUMN` at runtime instead of migrations, no foreign-key discipline
   audited, no backup/restore story. Fine for a demo; money ledger on it
   with concurrent writers is not.
4. **Untyped everything.** Python without type checking, inline JS without
   types, no API schema. 132 routes with no contract — frontend and backend
   drift silently, which is exactly how "none of the buttons work" shipped
   (frozen round, wrong stats scope, overwritten toast — 2026-12-16 bugfix).
5. **Feature-count theatre.** Registry claims 287 features. Most are routes,
   strings, or mock paths (Cashu/Fedimint/zaps liquidity-blocked; missions
   claim, Settings/Portraits modals, widget customize admitted unfinished).
   A registry count is not a working product. HgX's verdict stands.
6. **Money paths unproven.** LNbits cashier wired, but zero real-sats
   deposit → bet → settle → withdraw cycles have ever run (0 LND channels).
   Mock LNbits exists in the same codebase as production paths.
7. **Auth is thin.** Guest/session tokens in `localStorage` (XSS = account
   takeover), NIP-07 login present but extension-less iOS Safari path
   (NIP-46) unproven end-to-end in HgX's hands.
8. **No load, chaos, or reconciliation testing.** No numbers exist for
   concurrent players, action latency, or ledger-vs-LND balance agreement.
   The "quality score 55.1" is a formula over self-reported inputs, not
   telemetry.
9. **Ops is one laptop, manual.** Funnel/onion die with the machine/session;
   Pages workflow run failed while site served stale deploy. No alerting,
   no SLO, no rollback.
10. **Docs outran code.** 18 doc files describing platform ambitions
    (watchtower, Fedimint founding, BTCPay) that are guidance text, not
    running, tested integrations.

### 1.4 What is worth keeping (concepts, not code)

- Server-authoritative game state; hole card never sent mid-hand.
- Committed shoe (SHA-256) + reveal; hash-chained hands/payments;
  block-height round naming. Sound proof design — reimplement properly.
- Play/real sats separation; real sats gated by dealer node check;
  exits never gated. Correct principles.
- Nostr identity-first; table as a Nostr identity publishing signed results.
- Self-host-first: operator's Core/LND/BTCPay/watchtower/Fedimint.
- Design standard (Steam lobby / championship table) as *visual* target —
  after the core works, not before.

Everything else is frozen. The demo stays up as a demo, labelled BETA,
real sats off, until replaced.

---

## 2. Product scope — MVP core loop ONLY

The real app v1 does exactly this, flawlessly:

```
Lobby (list tables, own record, balance)
  → Join solo or table seat
  → Bet (chips, timer visible)
  → Deal (animated, hole card hidden)
  → Act (hit / stand / double / split / surrender / insurance)
  → Settle (payout math shown, proof published)
  → Record + balance updated, rebet in one tap
```

In scope: guest play-sats identity, Nostr login (NIP-07 + NIP-46), one game
(blackjack, classic ruleset), solo + 5-seat tables, play sats, real sats
behind operator gate, proof verification page, operator health page.

**Explicitly cut from v1** (return only via roadmap, one at a time, each
with tests): side bets, rail betting, tournaments/Sit-N-Go/World Tour,
missions, VIP/Prime, rankings podium, inbox, portraits, widgets,
achievements, flex posts, chat beyond table quick-chat, Cashu, Fedimint
gameplay, zaps, autoplay/autopilot, multi-game catalog, i18n, Capacitor
native shell. If it is not in the core loop, it does not ship.

Success criterion: HgX plays 20 hands on iPhone, iPad, and desktop with
zero dead buttons, zero wrong balances, zero wrong records — then load
test numbers (§8) are met. Only then is "works" claimed.

---

## 3. Architecture

### 3.1 Stack decision

| Layer | Choice | Why |
|---|---|---|
| Frontend | TypeScript + React + Vite, PWA (installable iPhone/iPad/desktop) | Typed, componentized, one codebase; PWA avoids App Store gambling-licensing wall for real sats |
| Backend | Go (single static binary) | Typed, real concurrency, trivial self-host deploy, strong LND gRPC client, no runtime deps on operator laptop |
| Database | PostgreSQL 16 (compose) | Concurrent writers, real migrations, constraints, backups; SQLite rejected for money ledger |
| Realtime | WebSocket (server push) | Turn timers/seat state without polling; HTTP only for commands/queries |
| API contract | OpenAPI 3.1, generated TS + Go types | Contract-first; drift breaks CI, not users |
| Migrations | goose (versioned SQL, up/down) | Schema history reviewable; no runtime ALTER |
| Money rail | LND (operator's) via gRPC; BTCPay Server adapter optional | Operator sovereignty; LNbits dropped (extra custodial layer) |
| Identity | Nostr: NIP-07, NIP-46 bunker, guest device key | No passwords, no email, keys stay user's |
| Proof | Commit-reveal shoe + hash-chained ledger + Nostr-signed settlements | Anyone verifies without trusting operator |
| Deploy | Docker Compose (app + Postgres + Caddy) on operator machine | One command; works behind Tor onion / Tailscale funnel / clearnet TLS |
| Observability | Structured logs, Prometheus metrics, `/healthz` + `/readyz` | Telemetry, not self-reported scores |

Rejected: keeping Python monolith (concurrency/typing), Node backend
(acceptable, but Go binary simplifies self-host + LND), native iOS first
(App Store 5.3.4 real-money licensing), SQLite (money concurrency),
microservices (one operator, one binary — modular monolith inside).

### 3.2 Backend modules (one binary, hard boundaries)

```
cmd/arcade            entrypoint, config, wiring
internal/game         pure blackjack engine: state machine, rules, payouts
                      NO I/O, NO clock, deterministic given shoe+actions
internal/table        table/seat/turn orchestration, timers, action validation
internal/ledger       double-entry accounts, holds, settlement, reconciliation
internal/identity     guest keys, NIP-07/46 verification, sessions
internal/lightning    LND adapter (invoices, payments, channel/node status)
internal/btcpay       BTCPay adapter (optional deposit rail, watch-only)
internal/proof        shoe commitments, hash chains, Nostr event signing
internal/nostr        relay client (publish settlements, registry heartbeat)
internal/api          HTTP handlers + WebSocket hub, generated from OpenAPI
internal/store        Postgres repositories, migrations
internal/health       node/LND/uptime telemetry, score computation
```

Rules: `game` imports nothing internal. Money moves only through
`ledger`. Every state-changing command is idempotent (client-supplied
`command_id`, stored, replay returns original result). All amounts integer
sats; no floats anywhere near money.

### 3.3 Realtime model

- One WebSocket per client; server pushes table snapshots with monotonic
  `seq`. Client renders latest `seq`, ignores stale.
- Commands over HTTP POST (idempotent), result + snapshot returned;
  WS is notification, HTTP is truth. Reconnect = refetch snapshot.
- Turn/bet timers server-owned; expiry action is a server command
  (stand ≥12 / hit ≤11 / decline insurance), logged like any action.
- Solo tables are just tables with one seat and no timer pressure
  (configurable, default off) — one code path, not two engines.

### 3.4 Frontend structure

```
src/app        routing: /lobby /table/:id /proof/:handId /operator
src/features   lobby, table, cashier, identity, proof
src/components design-system primitives (Button, Modal, Chip, Card)
src/api        generated client from OpenAPI; WS client with seq handling
src/state      server-state cache (TanStack Query); NO game state in client
```

Client never computes payouts, balances, or legality — it renders server
snapshots and sends intents. PWA: manifest, service worker (app shell
offline; game requires connection, stated plainly), safe-area layout,
48px targets, one-thumb portrait iPhone, split iPad, desktop.

---

## 4. Data model (Postgres, migrations from day one)

Core tables (abridged; full DDL in migration 0001):

- `players(id, kind[guest|nostr], pubkey UNIQUE NULL, display_name, created_at)`
- `sessions(id, player_id, token_hash, expires_at, revoked_at)` — tokens
  hashed at rest; httpOnly cookie where possible, else bearer with short TTL
- `tables(id, operator_id, ruleset jsonb, min_bet, max_bet, seats, status)`
- `rounds(id, table_id, seq, block_height, block_hash, shoe_commitment,
  client_seed, status, started_at, settled_at)`
- `seats(round_id, seat_no, player_id, status)` PK(round_id, seat_no)
- `hands(id, round_id, seat_no, cards jsonb, bet_sats, actions jsonb,
  outcome, net_sats, proof_hash, prev_hash)` — hash-chained per table
- `accounts(id, owner_type[player|table_bank|fees|escrow], owner_id,
  currency[play|real], balance_sats CHECK >= 0)` UNIQUE(owner, currency)
- `ledger_entries(id, account_id, delta_sats, reason, ref_type, ref_id,
  idempotency_key UNIQUE, prev_hash, entry_hash, created_at)` — append-only,
  double-entry: every movement is ≥2 entries summing to zero per currency
- `deposits(id, player_id, rail[lnd|btcpay], invoice, payment_hash UNIQUE,
  amount_sats, status, settled_at)`
- `withdrawals(id, player_id, bolt11, payment_hash UNIQUE, amount_sats,
  fee_sats, status, failure_reason)`
- `commands(idempotency_key PK, player_id, kind, request_hash, response jsonb)`
- `operator_status(id, checked_at, core_height, core_synced, lnd_synced,
  channels_active, inbound_sats, outbound_sats, watchtower_ok, version)`
- `audit_events(id, actor, action, detail jsonb, created_at)` — operator
  actions (gate flips, config) always logged

Invariants enforced by DB, not hope: non-negative balances, unique payment
hashes, unique idempotency keys, FK integrity, ledger zero-sum checked by
reconciliation job (§8).

---

## 5. API contract (OpenAPI-first, versioned `/api/v1`)

Commands (POST, `Idempotency-Key` header required):
`POST /tables/{id}/join|leave|bet|deal|act` (act: hit/stand/double/split/
surrender/insurance), `POST /cashier/deposit|withdraw`,
`POST /identity/guest|nostr/challenge|nostr/verify`.

Queries (GET): `/lobby` (tables + own record/balance), `/tables/{id}`
(snapshot), `/players/me`, `/proof/hands/{id}`, `/proof/verify`,
`/operator/health`, `/healthz`, `/readyz`.

WebSocket: `GET /ws?table={id}` → `{seq, type: snapshot|timer|settled, data}`.

Contract rules: generated types both sides; breaking change = new version;
errors are structured `{code, message, retryable}`; no endpoint ships
without contract test. Target ≤ 25 endpoints for MVP (vs 132 today).

---

## 6. Identity & auth

- **Guest:** device-generated keypair (WebCrypto), server issues session.
  Play sats only. Upgrade path: link Nostr pubkey, balances migrate once,
  audited.
- **Nostr:** NIP-07 (extension) and NIP-46 (bunker, the iOS path) sign a
  server challenge (kind 22242-style, nonce + expiry, replay-rejected).
  Read-only npub = spectate only, never money.
- Sessions: short-lived access token + rotating refresh, hashed at rest,
  revocable. No tokens in `localStorage` for real-sats sessions
  (httpOnly cookie; PWA same-origin).
- Operator auth separate: local-only admin token + audit log; never
  reachable from public table routes.

---

## 7. Money flows (real sats)

Custody honesty: while sats sit in a table balance, the operator custodies
them. The design minimizes and exposes this; it does not pretend otherwise.

- **Deposit:** LND invoice (operator node) or BTCPay invoice → payment
  settled → ledger credit (idempotent on payment_hash) → balance.
  Invoice expiry, amount mismatch, duplicate webhook: all tested cases.
- **Bet:** ledger hold (player → escrow) before deal. No hold, no cards.
- **Settle:** escrow → player (winnings) / table_bank (losses) / fees,
  zero-sum, hash-chained, Nostr-signed settlement event published.
- **Withdraw:** balance debit hold → LND pay bolt11 (amount + fee cap
  checked) → success commits, failure refunds hold automatically.
  Withdrawals never gated by node-check score, only by actual liquidity,
  and failure reason is shown plainly.
- **Bankroll solvency:** table_bank must cover max possible payout of all
  seated bets × ruleset multiplier before deal; else bet rejected with
  reason. Operator cannot take bets they cannot pay.
- **Gates:** real sats OFF by default (`ALLOW_REAL_SATS=0`). Enabling
  requires: Core synced, LND synced, ≥1 active channel, bankroll funded,
  operator explicit config + audit event. Play and real ledgers fully
  separate currencies; no conversion path exists in code.
- **Caps (MVP):** bet 21–21,000 sats, deposit/withdraw ≤ 210,000/day/player
  default, operator-configurable downward only without restart audit.

BTCPay role: optional deposit rail + operator store accounting, watch-only
xpub, never seeds. Watchtower: LND watchtower client required for
real-sats gate (checked in health); hosting a watchtower for others is
operator-optional. Fedimint: out of MVP gameplay; operator may run own
federation beside the app; integration returns only via roadmap.

---

## 8. Proof & verification

- Shoe: server commits `SHA256(shoe_seed)` before betting closes; client
  seed contribution per round; reveal after settle; anyone recomputes
  card order. Deterministic shuffle algorithm specified in docs + test
  vectors.
- Hands + ledger: hash chains (`entry_hash = SHA256(prev_hash || canonical
  entry)`), canonicalization specified, verifier in repo + `/proof/verify`.
- Settlements signed by table Nostr key, published to operator relay +
  configured public relays; registry heartbeat (kind 30078) lists table,
  rules, health score inputs — signed, expiry-tagged.
- **Key management:** table key generated on operator machine, stored
  0600 outside repo/data-volume backups encrypted; CI secret scan;
  rotation procedure documented (learned the hard way, §1.2).

---

## 9. Threat model (abridged)

| Threat | Mitigation |
|---|---|
| Operator cheats shoe | Commit-reveal + client seed + public verifier |
| Player replays action/deposit | Idempotency keys, unique payment_hash, nonce challenges |
| Double-spend balance (race) | DB transactions, row locks, CHECK constraints, zero-sum ledger |
| Session theft (XSS) | httpOnly cookies, CSP, no inline JS, dependency pinning |
| Table key theft | 0600, outside repo, secret-scan CI, rotation runbook |
| LND macaroon overreach | Least-privilege macaroon (invoice/pay only), never admin |
| Sybil guest farming play sats | Play sats worthless by design; real requires Nostr + caps |
| DoS on home laptop | Rate limits, connection caps, Caddy/Tor front, graceful shed |
| Operator exit with balances | Caps, public ledger chain, withdraw-always, health transparency (residual trust stated plainly) |
| Dependency supply chain | Lockfiles, pinned images by digest, `govulncheck`/`npm audit` in CI |
| Legal/geo (gambling) | Operator responsibility documented; play-sats default; geo/age gates are operator config, not legal advice |

---

## 10. Test strategy — proof, not claims

- **Unit:** game engine exhaustive (all hand totals, splits, insurance,
  payout table), ledger zero-sum, proof canonicalization vectors.
  Coverage gate ≥ 90% on `game` + `ledger`.
- **Integration:** full core loop against real Postgres (testcontainers);
  LND via regtest + real LND in CI nightly; BTCPay sandbox; Nostr relay
  (strfry) publish/verify.
- **Contract:** OpenAPI conformance both sides; WS seq/reconnect tests.
- **Money reconciliation:** property test — random command sequences,
  invariant: sum(ledger)=0 per currency, balances = sum(entries),
  escrow empties after settle; nightly job compares ledger vs LND wallet
  balance, alert on drift ≠ 0.
- **Load:** k6 — 100 concurrent players / 20 tables, action p95 < 250ms
  on LAN-class hardware, bet-timer accuracy, reconnect storm. Numbers
  published in repo; no number, no claim.
- **E2E:** Playwright core loop desktop + iPhone/iPad viewports; the
  20-hands-zero-dead-buttons script is an automated test, not a vibe.
- **Chaos:** kill server mid-round, kill LND mid-withdraw, DB restart —
  recovery must refund holds or resume, never lose/duplicate sats.

## 11. CI gates (merge blocked unless all green)

Typecheck (Go vet + TS strict) · unit+integration tests · coverage gates ·
OpenAPI diff check · secret scan (gitleaks) · dependency vuln scan ·
container build + smoke test (compose up, core loop scripted) ·
load-test smoke (reduced) · docs build. Releases: signed tags, changelog,
SBOM. No direct pushes to main; PR + review (even solo: self-review with
checklist). Pages/website deploy from release tag only.

## 12. Deployment & operator platform

One command: `docker compose up` → app + Postgres + Caddy. Config via
`.env` (documented, validated at boot, fail loud). Operator brings:
Bitcoin Core (synced), LND (channels, watchtower client), optional BTCPay,
optional strfry relay, optional Fedimint guardian — each health-checked,
none silently assumed. Exposure modes documented: LAN, Tailscale funnel,
Tor onion, clearnet TLS — with honest trade-offs. Backups: pg_dump
schedule + restore drill documented and tested. Upgrade: migration-safe,
rollback = previous image + down-migration or restore.

Health/uptime telemetry (real, measured): core height/sync, LND sync,
channel count + inbound/outbound, watchtower status, app uptime, action
latency p50/p95, settlement success rate, reconciliation drift. Score =
published formula over measured inputs, inputs shown beside score.
Registry ranks tables by it. Self-reported-only inputs are labelled as such.

## 13. Migration plan from demo

1. Freeze demo; label BETA everywhere; real sats stay off.
2. Rotate table Nostr key; purge secret from git history (§1.2).
3. Build real app in new repo directory (`apps/arcade` or new repo —
   decision for HgX, §14); demo code is reference, not foundation.
4. Import nothing automatically: play balances/records do not migrate
   (stated to players plainly); proof chains archived read-only.
5. Cutover: Genesis table switches when MVP passes §2 criterion + load
   numbers; demo retired to `archive/` with README explaining why.

## 14. Decisions needed from HgX before Phase 1

1. New repo vs same repo (recommendation: new repo `hgx-arcade`, demo
   archived — clean history also solves secret purge).
2. Go backend acceptable (recommendation: yes, §3.1).
3. Real-sats custody caps for launch (recommendation: §7 defaults).
4. Licence MIT (unchanged) and public-from-day-one vs private until MVP.

No code until these are answered and this spec is approved.
