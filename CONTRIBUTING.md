# Contributing to HGX Arcade

Fork it, run your own table, send improvements back. Everything leads
back to GitHub:
https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack

## Ground rules

- **Bitcoin only, sats only.** No fiat, no altcoins, no tokens.
- **Stdlib only.** Python standard library + vanilla JS. Zero
  dependencies, so anyone can clone and run in 60 seconds.
- **Open source, transparent.** MIT, every version accessible,
  history append-only. No personal data, no secrets in commits.
- **Dealer sovereignty.** Games run off the dealer's laptop / local
  setup with their own Bitcoin Core + LND. No central server.
- **Feature parity.** Every feature works in ALL settings:
  anyone + invite (invited), guest + NIP-07, play + real sats,
  local + world (funnel/onion), lobby + table. Honest gates only.
- **Credit:** HGX Arcade · HGX Engineering · Jarvis, footer
  `@basementjarvisu · basementjarvisunleashed@gmail.com`.

## Adding a game

Follow [docs/PLATFORM.md](docs/PLATFORM.md) and
[docs/SDK.md](docs/SDK.md): catalog entry, `/<game>` route, shared
NIP-07 identity, sats rails (Lightning/Cashu/Fedimint), SHA-256 proof
chains, registry `game_id` announce, parity tests.

## Before a PR

```bash
python3 tests/test_server.py
python3 tests/test_scenarios.py
```

CI runs both suites plus the 100-feature registry check and a
fresh-boot smoke test. Money paths (escrow, deposit credit,
withdrawal refund) need tests. Use the PR template parity checklist.
