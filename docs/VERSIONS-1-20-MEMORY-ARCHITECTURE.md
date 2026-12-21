# Versions 1→20 — Memory + Platform Architecture

> **Purpose:** the local Qwen builder's durable memory of every version
> that ever shipped (what landed, honest live/roadmap counts, proof,
> what broke, what superseded it) plus one map of the whole platform.
> Built 2026-12-21 from `docs/VERSIONS.md`, `CHANGELOG.md`, the five
> FEATURES-100 docs, `docs/V20-*` specs, releases, and the repo tree.
> **No code changes.** Docs only.
>
> **Standing truth (2026-12-21):** latest final release **v18.0.0**;
> current live truth **v19.0.0-beta Spectator Rail**; feature registry
> **350**; **v20 = spec only, audit gate first**; **real sats LOCKED** —
> only dealer Bitcoin node (Core RPC verified) + LND direct REST locally,
> no exceptions, exits never gated, no seeds/passwords ever, no mainnet.

---

## Part 1 — Version memory (1 → 20)

| # | Date | What shipped | Registry | Honest count | Proof / tests | What broke / corrected | Superseded by |
|---|------|--------------|----------|--------------|---------------|------------------------|---------------|
| v1 | 2026-12-16 | Original single-file play-sats table (`play-offline.html`) | — | play sats only | every version keeps `play-offline.html` | none (no server, no identity) | v2 server-authoritative |
| v2 | 2026-12-16 (`c521ff8`) | Server-authoritative table, Nostr identity, Lightning cashier | — | 1 game | zip at commit | cashier later gated; Nostr reworked in v12 | v3+ |
| v3 | 2026-12-16 (`b5e8691`) | 5-seat multiplayer, side bets, Cashu + Fedimint ecash | — | 1 game, 5 seats | zip | side-bet math later audited/fixed (Dec 20 betting lockdown) | v4+ |
| v4 | 2026-12-16 (`a589e0d`) | Flex posts, X share, flex cards, comments, standings | — | social layer | zip | social later moved to relays (v12) | v5+ |
| v5 | 2026-12-16 (`b21174f`) | Rail betting: guests bet on the players | — | rail core | zip | rail expanded to 100-feature audit in v16 | v6+ |
| v6 | 2026-12-16 (`72ea80f`) | Tips, Wall of Fame, guest NIP login, history waitlist | — | social | zip | — | v7+ |
| v7 | 2026-12-16 (`44080fc`) | Proof: SHA256 decks/entropy, hand + payment hash chains, block-height games | — | proof layer | hash chains verifiable from `/api/history` | — | v8+ |
| v8 | 2026-12-16 (`2c08511`) | Anyone/invite per game, **dealer Core+LND gate**, in-game fedi founding | — | operator gate born | zip | real-sats gate still off pending proof cycle (still true) | v9+ |
| v9 | 2026-12-16 (`a2a18a0`) | World lobby, hosted-games registry, Genesis Table worldwide | — | platform | zip | — | v10+ |
| v10 | 2026-12-16 (`0b17f31`; v10.1 patch) | HGX Arcade platform: lobby-first catalog, feature parity, **100 live features** | 100 | **100 live** | `/api/features` | lobby rebuilt right after (frontend rebuild BETA) | v11+ |
| v11 | 2026-12-16 | Tier-1 table pack: multi-hand solo, speed/autopilot, tiers/variants, side-bet pack + RTP, stats/history, responsible play, VIP rakeback | 128 | 128 live | table + `/api/stats/history` | VERSIONS.md "pending push" row was stale — **fixed in PROBLEMS-V1-20 audit** (16ba6d9 linked) | v12+ |
| v12 | 2026-12-16 (`1b7899d`) | NOSTR: relay layer + NIP-44, all-signer login, profiles/follows, registry over relays, badges, DM invites, live chat, zaps/nutzaps honest gates | 152 | 152 | `/api/nostr` | zaps/nutzaps never claimed live (honest gates) | v13+ |
| v13 | 2026-12-16 (`0d32afb`) | iPhone + iPad + website: PWA install coach, one-thumb + iPad split layouts, offline shell, handoff, push/badging/wake lock, website, Capacitor | 172 | **172 live** | PWA + website | — | v14+ |
| v14 | 2026-12-16 (`dedbaf2`) | 90s arcade × modern app: 100 GUI improvements, neon/CRT/insert-coin/hi-scores/chiptune | 272 | 272 | `/api/features` | style layer, superseded within a day | v14.1 |
| v14.1 | 2026-12-16 (`01fc0c0`) | Steam-style library lobby + championship modes + blue felt + 12 plain-words widgets | 286 | 286 | lobby/table | lobby later rebuilt | v15+ |
| v15 | 2026-12-17 (`0b5af76`) | **Sovereign 100: 79 live / 21 roadmap**, sovereignty score/ladder, timelock + channel planners | 297 | **79 live / 21 roadmap** | `/api/sovereign/*`, `/api/dealer/node-check` | roadmap never claimed live | v16+ |
| v16 | 2026-12-17 (`c76d82e`) | **Rail & side watcher 100: 35 live / 65 roadmap** | 307 | **35 live / 65 roadmap** | `/api/rail16`, `/odds`, `/leaderboard`, `/watcher` | **big correction: originally claimed 90/10 → audit-corrected to 35/65 (2026-12-17)** | v17+ |
| v17 | 2026-12-17 (`472d756`) | **Bitcoin-only 100: 79 live / 21 roadmap** (audit-corrected same day) | 317 | **79 live / 21 roadmap** | `bitcoin17.py`, sats-only tests | — | v18+ |
| v18 | 2026-12-17/18 (`4447d74` beta → **v18.0.0 final**) | Counting + prediction engine, live heat map; **final release (no longer beta)** | 330 | counting engine live; real sats gated until operator proof cycle | `counting18.py`, blind tests v18 + v18.1 re-run (Issue #12) | v18.0.0-beta → v18.0.0 final | v19+ |
| v19 | 2026-12-18 (PR #38, merge `1a100ce`, CI fix `f91e593`) | **Spectator rail 100: 84 live / 16 roadmap**, delayed hole-hidden view, anti-collusion redaction, settled replay + proof | 340 | **84 live / 16 roadmap** | `spectator19.py`, `/api/spectator19/*`, Issue #13, Discussion #39 | shipped as **prerelease** only; Issue #40 security follow-up | v20 = spec only |
| v20 | spec only (2026-12-21) | **NOT BUILT.** (a) INSANE: packaged local Qwen4 9B + orchestration + 100 AI features; (b) QWEN-TRAINING: train your Qwen from your own node + LND + gameplay; (c) OPERATOR-REHEARSAL kit (live): network guard, macaroon least-privilege check, SCB fingerprint, kill switch | — | **0 live / 100 roadmap** | spec docs + rehearsal kit only | **audit gate first**: full audit before v20 must land; Issue #14 live signet drill open. Nothing bundled/downloaded/called; no weights in repo; exact math stays in counting18.py | — (next build) |

### Cross-version lessons
1. **Honest counts, twice corrected.** v16 claimed 90/10 → audit found 35/65; v17 folded the lesson in (79/21 audit-corrected). Rule: roadmap ≠ live, every entry tagged.
2. ~~v11 row stale ("pending push" in VERSIONS.md)~~ — **fixed** in PROBLEMS-V1-20 audit (commit `16ba6d9` linked in VERSIONS.md).
3. **Real-sats gate consistent since v8:** dealer node check + LND; never live end-to-end until a funded signet drill (Issue #14 open).
4. **GUI churned hard v10→v14.1** (100→272→286), then stabilized; mirror cleanup (Dec 20) made `gui.html` the single source of truth.
5. **Betting math bug fixed Dec 20** ("side-bet bool bug, exact escrow/RTP") — `tests/test_gui_betting_lockdown.py`.
6. **GUI link contrast defect** found in live-render proof (link 1.5:1) — fix branch existed locally, unmerged as of this pass.
7. **Signet:** Core synced 336,099/336,099, IBD=false (Dec 20). **LND A/B never started by builder — keyboard/seed is HgX-only.**
8. **Health contract:** `/api/health` reports feature version but the API contract stays **v14** (`API_VERSION = 14`).

---

## Part 2 — Platform architecture map (main `d4f63ce`)

### 2.1 Frontend surfaces
- `index.html` — landing page (two hundreds explained).
- `lobby.html` — HGX Arcade lobby: game catalog (21 Sats live; Poker/Roulette/Dice coming-soon), wallet entry, spectator rail entry.
- `gui.html` — **single source of truth** table GUI (mirror cleanup Dec 20): seats, chips, side bets, Deal/Hit/Stand/Double/Split/Surrender, Chat/Leaderboard/Count 18/Wallet tabs, responsible-play panel, faucet + honest ledger.
- `play-offline.html` — v1 single-file play-sats fallback (no server).
- `website/` — static site + social preview; Capacitor notes in `docs/IOS.md`.

### 2.2 Server (`server.py`, ~11k lines)
- Server-authoritative table state; phase machine bet→player→settle; **exact integer-sats escrow** (play + real), side-bet escrow with published odds/RTP.
- SQLite persistence: registry_games, hash-chained ledger (`entry_hash`), sovereign/versioned tables.
- Endpoint families: `/gui`, `/api/guest`, `/api/faucet`, `/api/history`, `/api/deal`, `/api/strategy`, `/api/count18` (+`/heatmap`), `/api/leaderboard`, `/api/rail16`, `/api/watcher`, `/api/spectator19/*`, `/api/sovereign/*`, `/api/bitcoin17/*`, `/api/operator20/*`, `/api/nostr`, `/api/features`, `/api/health`, `/api/withdraw` (confirm-gated; exits never blocked), `/api/dealer/node-check`.
- `/api/health` is the truth table: `dealer_node.pass` and `real_sats_allowed` — **false today**, stays false until a live drill.

### 2.3 Feature modules (one per layer)
- `counting18.py` (v18) — counting/prediction engine: 7+ systems, efficiency, heat map. Exact math stays here even in v20 plans.
- `sovereign.py` (v15) — node-check, fee estimates, sovereignty score/ladder, timelock/channel planners.
- `bitcoin17.py` (v17) — sats-only denomination; no fiat, no altcoins; enforces Bitcoin-only law.
- `rail16.py` (v16) — rail betting, watcher XP, watch parties, leaderboards.
- `spectator19.py` (v19) — delayed view, anti-collusion redaction, settled replay.
- `operator20.py` (v20 rehearsal kit) — network guard (signet/testnet/regtest only, mainnet refused), macaroon least-privilege check, SCB SHA-256 fingerprint, kill switch.
- `nostr.py` (v12) — relay pool, NIP-44, signer abstraction; zaps honest-gated. `qr.py` — QR/payment codes.

### 2.4 Money & rails
- **Play sats:** faucet + ledger, fake, clearly labeled.
- **Real sats (LOCKED):** only way = dealer Bitcoin node (Core RPC verified) + LND direct REST, both local on the operator machine. `/api/withdraw` requires `confirm=true`, returns honest "not configured" without a cashier — never a refusal gate. Deposits locked until funded + inbound + 2,100-sat proof.
- **Signet drill (Issue #14):** runbook `docs/ISSUE14-SIGNET-DRILL-RUNBOOK.md`; Core synced; **LND A/B startup is HgX-keyboard-only — builder never creates seeds/passwords.**

### 2.5 Identity & social
- Nostr (NIP-44, all-signer login incl. bunker/Android/read-only), guest tokens, profiles/follows, registry over relays, badges, DM invites, live chat.

### 2.6 Handshake / sync machinery
- `STATUS.json` — mirrored identical in repo root + sandbox root; working → ready_for_handover (branch+PR) → idle; honest UTC; checkpoint every 2h.
- `tools/seamless_pipeline.py check` — laptop/GitHub/website/Genesis one loop (`docs/SEAMLESS-PIPELINE.md`).
- Rules: branch+PR only, never direct-push main. Jarvis polls STATUS + PRs every 15 min, verifies hash vs main, merges only green, publishes Discussions/Wiki/board/Pages, deploys Genesis. Human gates: approval card, seeds/passwords, blocked/mainnet/funding.

### 2.7 Genesis + deploy
- Genesis Table worldwide (v9) = reference deployment; funnel/onion in `docs/DEPLOY.md`; evidence in `docs/GENESIS-PROOF-2026-12-20.md`.

### 2.8 v20 roadmap (spec only, gated)
- Packaged local Qwen4 9B, model orchestration, 100 AI features (0 live today); train-your-Qwen from node/LND/gameplay; operator rehearsal kit already live. **Gate:** full audit before v20 + Issue #14. Local-only, loopback, operator-supplied hash-pinned weights, optional/off by default, no secrets in prompts.

---

## Part 3 — Evidence & gaps for this pass

**Evidence:** docs read on main `d4f63ce` (PR #132 merge): `docs/VERSIONS.md`, `CHANGELOG.md` (872 lines, headers enumerated), five FEATURES-100 docs (honest counts quoted), `docs/V20-INSANE-AI-SPEC.md`, `docs/V20-QWEN-TRAINING-SPEC.md`, `docs/V20-OPERATOR-REHEARSAL.md`, server.py health/API facts, repo tree. No code changed.

**Gaps (honest):**
1. ~~`docs/VERSIONS.md` v11 row still "pending push"~~ — **fixed** in PROBLEMS-V1-20 audit.
2. No local git tags (`git tag` empty) — releases exist on GitHub only; VERSIONS.md commit links are the source of truth.
3. v2/v3 exact feature counts unrecorded (pre-registry era) — left blank rather than invented.
4. Wiki (38 pages) and Discussions (to #129) not enumerated this pass; pointers via VERSIONS.md/CHANGELOG.
5. `fix/link-contrast-gui` (link contrast fix) still unmerged — carried to next pass.
