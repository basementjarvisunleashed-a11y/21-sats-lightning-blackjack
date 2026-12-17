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

## Frontend overhaul (fork / fix)

Start with [docs/FRONTEND-OVERHAUL.md](docs/FRONTEND-OVERHAUL.md): surfaces (`index.html`, `lobby.html`, `play-offline.html`, `website/*`), API contracts, design system, and the fork/fix workflow. In short:

- No build step, no framework, no CDN. Python 3.11+ stdlib + vanilla HTML/CSS/JS; `python3 server.py`, edit, reload.
- Game truth is server-side. Render `/api/state`, send intents to `/api/action`, money is integer sats, errors are shown and never silently retried.
- Pick an issue labelled `good first issue` + `frontend`, comment that you are taking it, branch `frontend/<short-name>`, one surface per PR, before/after screenshots at desktop and 375px.
- Accessibility is not a follow-up: focus-visible, keyboard play, `aria-live` for cards/settlement, 44px targets, 320px and 200% zoom, `prefers-reduced-motion`.
- Live / roadmap / gated / fake-sats states must say so in words, not colour alone.
- Labels: `frontend`, `design-system`, `api-contract`, `good first issue`, `help wanted`.

## Backend Bitcoin features (roadmap continues)

Backend work continues in parallel with the frontend overhaul; it is not paused or replaced by it.

- Tracked in [#14 Sovereign operator](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/issues/14) and [#13 Rail side](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/issues/13), with the 79 live / 21 roadmap split in [docs/FEATURES-100-BITCOIN-ONLY.md](docs/FEATURES-100-BITCOIN-ONLY.md) and [docs/FEATURES-100-SOVEREIGN.md](docs/FEATURES-100-SOVEREIGN.md).
- Real sats stay gated until the operator funds LND and passes the proof cycle in [docs/REAL-SATS-RUNBOOK.md](docs/REAL-SATS-RUNBOOK.md).
- Use the `backend` label (plus `lightning`, `nostr`, `self-host`, `provably-fair`). Any response-shape change also gets `api-contract` and updates [docs/API.md](docs/API.md) in the same PR.
- Never commit `.env`, macaroons, TLS certs, wallet files, seeds, or a real invoice; never paste an `nsec` into an issue, PR, log, or screenshot.

## Where to ask

- Overhaul proposals and announcements: [Discussions](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/discussions) (pinned [#22](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/discussions/22)).
- Guides: [Wiki](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/wiki). Presentation audit: [#11](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/issues/11).
- Security: never a public issue; see [SECURITY.md](SECURITY.md).
