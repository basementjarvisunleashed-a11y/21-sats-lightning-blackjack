# Testing report — HGX Arcade v11

Generated from actual runs on 2026-12-16. Everything tested, logged,
and commented; CI (`.github/workflows/ci.yml`) reruns all of this on
every push and pull request.

## Suites

| Suite | Command | Result |
|---|---|---|
| Integration + unit | `python3 tests/test_server.py` | **103 tests, OK** |
| Scenarios | `python3 tests/test_scenarios.py` | **19 tests, OK** |
| **Total** | | **122 tests green** |

Coverage areas: server-authoritative dealing/escrow/accounting over
300 hands, deposits/withdrawals (mock LNbits), NIP-07 login and
guest-token migration, multiplayer/side bets/surrender, Cashu BDHKE
+ Fedimint mock rails, flex/comments/likes/standings, rail betting,
tips/Wall of Fame/history waitlist, SHA-256 proof chains + entropy
verify, anyone/invite + dealer node gate + fedi founding, registry
announce (signed, private redaction, Genesis seed), lobby-first
catalog, feature parity, the 128-feature registry, Solo vs Dealer, and the v11
Tier-1 pack (multi-hand solo + rebet, pre-decisions/autopilot/
honest timeout/DEAL NOW, infinite shared hand, tiers/variants +
registry announce, new side bets + published RTP, stats history +
replay verify, client-seed entropy + proof drawer, autoplay caps +
run, responsible limits/time-out/dashboard, VIP XP/rakeback claim +
promo pool ledger) with deterministic rigged-shoe scenarios and
HTTP endpoint tests (guest hand + instant rebet, solo during a multiplayer
round with pending rail bet untouched, invite gate + NIP solo).

## Feature registry verification

- `GET /api/features` returns `registry_count: 128`, every entry
  `status: live`, plus the 18-row parity matrix (anyone/invite,
  guest/NIP-07, play/real, local/world, lobby/table).
- A unit test asserts at least 100 unique live entries (128 in v11); CI repeats
  the count check and a fresh-boot smoke test.
- New-API tests: strategy hint (hit/split/surrender/double, dealer
  bust %, insurance EV), achievements, ELO, block-seeded challenge,
  fee estimate honesty, metrics, maintenance mode, QR encoder
  structure (byte mode, ECC M, finder patterns, format bits).

## Parity matrix results

All 18 platform features are live in anyone + invite (invited),
guest + NIP-07, play + real, local + world (funnel/onion), and
lobby + table, with one designed exception: fedi founding guardians
are trusted NIP-07 npubs (guest = no). Honest gates: real sats need
dealer Core+LND PASS + liquidity; invite play needs a redeemed
invite; proof stays public in private games. Parity tests seat,
rail, tip, chat, waitlist and contribute entropy as both an invited
guest-token identity and an invited NIP identity in invite mode.

## Fresh-clone boot test

From a clean copy of the repo (no installs, stdlib only):

```bash
python3 server.py   # PORT=2198 LNBITS_MOCK=1
```

| URL | Result |
|---|---|
| `/` and `/lobby` | 200, HGX Arcade lobby |
| `/blackjack` | 200, Lightning Blackjack table |
| `/api/games` | 200, catalog (blackjack live, poker/roulette/dice coming soon) |
| `/api/features` | 200, registry_count 100, 100 live, 18 parity rows |
| `/offline`, `/status` | 200 |

Both suites also pass inside the fresh clone (68 + 19, OK).
This test caught and fixed two fresh-clone bugs before release:
static-file defaults now resolve beside `server.py`, and structured
request logging no longer blocks when stdout is piped
(`STRUCTURED_LOG=1` forces it on).

## Screenshots

Lobby desktop (1280px) and mobile (360px) and the table were
screenshot-verified headlessly: identity step first, node strip,
games catalog, hosted tables, settings bar, MOTD banner.

## Scrub

Repo staging grepped for personal identifiers before release: clean,
except the intentionally public Genesis Table funnel/onion addresses
and the release identity footer.

HGX Arcade · HGX Engineering · Jarvis ·
@basementjarvisu · basementjarvisunleashed@gmail.com
