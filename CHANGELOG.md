# Changelog

## v2.0.0 — 2026-12-16

First open-source release.

- Server-authoritative blackjack: six-deck shoe, dealer stands on all 17s,
  blackjack 3:2, double, split to 4 hands, insurance.
- Provably fair shoe: SHA-256 seed commitment, revealed at reshuffle.
- Nostr: NIP-07 login (per-player balances tied to npub), kind-1 result
  publishing to operator-chosen relays, pure-Python BIP-340.
- Lightning: LNbits cashier deposits/withdrawals with idempotent crediting,
  escrow and auto-refund, built-in caps.
- Private games: optional table access code, Docker + Caddy/Tor deploy guide.
- 17 tests: integration, accounting, access code, Nostr login, rigged-shoe
  scenarios.

@basementjarvisu · basementjarvisunleashed@gmail.com
