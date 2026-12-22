# HGX Arcade — Platform Spec (v10)

**HGX Arcade** is the games division of **HGX Engineering**. v10 is the
platform release: lobby GUI first, game GUI linked from it, and a
future-proof frame so new games are data, not redesigns.

Doctrine: everything starts with **NIP + Bitcoin**. Bitcoin node +
Lightning games + Nostr. Every game runs off the dealer's own
**laptop / local setup** (own Bitcoin Core + LND). Bitcoin only, sats
only, MIT open source, SHA-256 proof throughout, every feature in
ALL settings (see `GET /api/features`).

## Stable URL scheme

| URL | What |
|---|---|
| `/` | Games lobby (home): identity, node status, catalog, hosted tables |
| `/lobby` | Same lobby (alias, stable forever) |
| `/blackjack` | Blackjack table (`/table` alias) |
| `/<game>` | Each future game's table, e.g. `/poker` |
| `/api/games` | Games catalog (extensible, `api_version` field) |
| `/api/features` | Feature-parity matrix (all settings) |
| `/api/registry/games` | Hosted tables, public + private |
| `/api/health` | Version, brand, block, node gate, URLs |

Registry `join_url` for v10+ tables lands on `/<game>` (Genesis Table
join lands `/blackjack`); pre-v10 tables keep their root join URL.

## Lobby flow (always in this order)

1. **Identity** — NIP-07 login first (`window.nostr`), guest fallback.
   One browser session (`bj_session` / `bj_guest_token`) shared
   lobby <-> every game; guest balance migrates to npub once.
   Invite codes redeemable in the lobby or at the table.
2. **Bitcoin node status** — block height/hash, dealer Core+LND
   PASS/FAIL, Lightning ready, Nostr relay. Verify on your own node.
3. **Games catalog** — rendered from `GET /api/games` data. Live
   games link to `/<game>`; coming-soon cards are placeholders that
   link to hosting instructions. Adding a game never redesigns this.
4. **Hosted tables** — public + private, filterable by game
   (filter options are catalog-driven), Genesis Table pinned first.

## How to add a future game

1. **Catalog entry** — add one row to `GAME_CATALOG` in `server.py`
   (`id`, `name`, `status`, `path: "/<game>"`, rails, identity,
   proof, host). Lobby cards + filters pick it up automatically.
2. **Route** — serve the game GUI at `/<game>`; header links back to
   `/` (games lobby); footer credit
   `HGX Arcade · HGX Engineering · Jarvis` + `@basementjarvisu`.
3. **Identity** — reuse NIP-07 challenge/login + guest tokens and the
   shared session keys. No new accounts, ever.
4. **Sats rails** — Lightning (LNbits cashier on dealer's LND),
   Cashu ecash, Fedimint gateway. Play/real ledgers separate; real
   sats gated only by dealer node check + liquidity, honestly;
   withdrawals/exits never gated.
5. **Proof** — SHA-256 commitments before play, hash-chained hand +
   payment history, block-height naming/stamping, public proof
   endpoints visible in every setting including private games.
6. **Registry** — heartbeat announce with `game_id: "<game>"`
   (signed kind-30078 optional); lobby filters and catalog counts
   follow automatically. Private tables redacted in the lobby.
7. **Feature parity** — add the game/feature rows to
   `GET /api/features`; it must work anyone+invite (invited),
   guest+NIP, play+real, local+world (funnel/onion), lobby+table,
   with honest gates named. Tests must assert key endpoints are not
   blocked by access mode for invited guest + NIP identities.
8. **Run it locally** — dealer's laptop, own Core + LND, one manual
   bring-up; expose via funnel/onion only on the dealer's word.

## Branding

Everything under **HGX Engineering**; games division **HGX Arcade**.
Lobby/catalog: "HGX Arcade (by HGX Engineering)". Game header/footer:
`HGX Arcade · HGX Engineering · Jarvis`, keep `@basementjarvisu ·
basementjarvisunleashed@gmail.com`.

## Lobby widgets (v14.1 — simple front door, advanced dashboard)

The lobby (`/` and `/lobby`) opens simple: one hero ("Play blackjack.
That's it."), one always-visible **next step**, two big labeled buttons
(**PLAY SOLO** / **PLAY AT THE TABLE**), first-time plain-words guidance,
and a simple games list. User-friendly above all: plain words, jargon
explained, every button labeled (no mystery icons), big thumb targets,
readable type/contrast, forgiving back/hide/show controls.

All advanced features live below as **widgets** (cards) with live data
from the existing APIs: Who you are (identity/Nostr), Your money
(balance/wallet), The Bitcoin computer (node/block), High scores,
Tables you can join (hosted tables), Games list (catalog), Fair-play
proof, Your level & rewards (VIP/XP), Stay in control (responsible
play), Nostr network (registry/relays), Have an invite?, Page settings.

**Customize this page** turns on labeled edit tools per widget:
drag to move (or Move up / Move down), Size: normal/wide/full,
Hide this card (bring it back from the hidden-cards tray — nothing is
deleted), plus Show/Hide details collapse and Reset layout to default.
Layout (order/hidden/sizes/collapsed) persists on-device in
`localStorage` key `hgx_lobby_widgets_v1`. Mobile stacks, iPad is a
2-column grid, desktop a 3-column dashboard. The classic lobby sections
remain below, labeled as optional detail. Health version stays integer
14; registry grows by 14 `lobby_*` features (feature registry now at 350).

## Feature 100-lists (honest counts)

The platform tracks five 100-feature lists. Counts below are the only
honest ones; never quote 87/83 or any other stale split.

| List | Doc | Live / roadmap |
| --- | --- | --- |
| Bitcoin-only 100 (v17, `bitcoin17`) | [FEATURES-100-BITCOIN-ONLY.md](FEATURES-100-BITCOIN-ONLY.md) | 79 live / 21 roadmap |
| Sovereign 100 (v15, `sovereign`) | [FEATURES-100-SOVEREIGN.md](FEATURES-100-SOVEREIGN.md) | 79 live / 21 roadmap |
| AI 100 (v20, `ai20`) | [FEATURES-100-AI.md](FEATURES-100-AI.md) | 0 live / 100 roadmap — v20 spec only, audit gate first |
| Rail / side-watcher (v16, `rail16`) | [FEATURES-100-RAIL-SIDE.md](FEATURES-100-RAIL-SIDE.md) | 35 live / 65 roadmap |
| Spectator (v19, `spectator19`) | [FEATURES-100-SPECTATOR.md](FEATURES-100-SPECTATOR.md) | 84 live / 16 roadmap |

Total live feature registry: 350. Real sats are LOCKED to a
dealer-run Bitcoin node (Core RPC) + LND only, no exceptions; exits
are never gated.
