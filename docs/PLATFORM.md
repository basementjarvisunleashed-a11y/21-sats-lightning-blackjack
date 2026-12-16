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
