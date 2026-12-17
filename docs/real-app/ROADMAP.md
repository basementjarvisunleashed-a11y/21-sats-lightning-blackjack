# HGX Arcade Real App — Roadmap

Phase-gated. A phase ends only when its exit proof exists. No phase is
skipped, no feature jumps the queue. Dates are deliberately absent —
proof gates, not calendar promises.

## Phase 0 — Spec (this document set)
- Honest audit of demo, architecture, data model, API, threat model,
  test/CI strategy, MVP scope. (`SPEC.md`)
- **Exit:** HgX approves spec + answers §14 decisions.
- **Immediate, independent of approval:** rotate compromised table Nostr
  key, purge `data/nostr_table_key.json` from git history, add secret-scan.

## Phase 1 — Core engine + ledger (no UI)
- Go module skeleton, CI gates live from first commit.
- `internal/game` pure engine + exhaustive unit tests.
- `internal/ledger` double-entry + property tests.
- Postgres schema migration 0001, repositories, integration tests.
- **Exit:** coverage gates green; random-sequence money invariants hold.

## Phase 2 — Table service + API + realtime
- OpenAPI contract, generated types, HTTP commands (idempotent),
  WebSocket snapshots with seq, server timers.
- Guest identity + NIP-07/NIP-46 auth, sessions.
- Proof: shoe commit-reveal, hash chains, verifier + test vectors.
- **Exit:** scripted core loop (join→bet→deal→act→settle→record) passes
  against real Postgres; contract tests green.

## Phase 3 — PWA frontend (core loop only)
- React/TS PWA: lobby, table, cashier (play sats), proof page, operator
  health. Installable iPhone/iPad/desktop, offline shell.
- Design standard applied to these screens only.
- **Exit:** Playwright E2E core loop on 3 viewports; HgX plays 20 hands
  per device, zero dead buttons/wrong balances/wrong records.

## Phase 4 — Real sats (operator-gated)
- LND adapter (regtest CI, mainnet operator), deposit/withdraw,
  bankroll solvency check, caps, reconciliation job + drift alert.
- BTCPay optional deposit rail. Watchtower check in health gate.
- Chaos tests: kill mid-round / mid-withdraw.
- **Exit:** 2,100-sat proof cycle on HgX's node (deposit→bet→settle→
  withdraw, ledger = LND balance, drift 0) before gate opens to anyone.

## Phase 5 — Load, health, registry
- k6 load suite, published numbers (100 players / 20 tables target).
- Telemetry + health/uptime score from measured inputs; Nostr registry
  heartbeat + signed settlements to relays.
- Self-host package: compose, config validation, backup/restore drill,
  exposure guides (LAN/funnel/onion/clearnet).
- **Exit:** load numbers in repo; fresh-machine install by following docs
  only, timed; restore drill passes.

## Phase 6 — Cutover
- Genesis table moves to real app; demo archived read-only with honest
  README; website/GitHub rewritten to match reality (no feature registry,
  no counts without proof).
- **Exit:** public link serves real app; midnight check passes on it.

## Later (only after Phase 6, one at a time, each spec'd + tested)
Side bets · tournaments · missions/VIP · rankings · Cashu · Fedimint
gameplay · zaps · second game (poker) · native shell if store path ever
makes legal sense. Each returns through the same phase discipline.
