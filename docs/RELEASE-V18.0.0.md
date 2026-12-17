# v18.0.0 — final release (no longer beta)

21 Sats Lightning Blackjack / HGX Arcade v18.0.0 is the final,
professional ship release of the counting + prediction platform.
Beta labels are removed from every current surface: table UI, lobby,
website, README, docs, browser extension and installer. Historical
beta releases (v14–v18.0.0-beta) stay labelled as history in
[VERSIONS.md](VERSIONS.md) and the changelog — history is append-only.

## What final means — and what it does not

- **Final:** the play-sats product is complete and shipped: lobby,
  solo + multiplayer blackjack, rail/side betting, watcher
  gamification, 100 self-sovereign features (79 live / 21 roadmap),
  100 Bitcoin-only features (79 live / 21 roadmap, audit-corrected),
  and the v18 counting + prediction engine with live heat map.
  Health reports `version: 18`, `release: "18.0.0"`, `beta: false`,
  registry 330.
- **Real sats remain gated.** Final does not mean funded.
  `ALLOW_REAL_SATS=0` by default, plus the dealer Core + LND
  node-check. The gate lifts only after the operator funds LND,
  opens channels with inbound liquidity, and passes the 2,100-sat
  proof cycle in [REAL-SATS-RUNBOOK.md](REAL-SATS-RUNBOOK.md).
  Withdrawals/exits are never gated.

## Ship checklist (2026-12-17)

- [x] Beta removed from current UI/docs/website; v18.0 badge shipped
- [x] README/website hero: prediction engine, honest counts, final status
- [x] Every test suite green locally (12 suites; flaky rigged-shoe
      regression fixed — shoe must exceed the cut card)
- [x] API sweep: health/features/games/sovereign/rail16/bitcoin17/
      count18 heatmap+analyze/audit/proof/nostr all 200
- [x] Solo core loop: guest 21,000 play sats → deal → stand → settle,
      balance/record exact
- [x] Button handlers: every onclick handler resolves to a defined
      function (table 55 buttons, lobby 17, website 13)
- [x] Deployed to the Genesis Table (dealer laptop) and verified live
- [x] GitHub: changelog, versions table, discussions seed, CI + Pages
- [ ] Release assets v18.0.0 (Windows/macOS/Linux/extension/Docker) —
      published from the Release workflow; binaries unsigned
- [ ] Real sats — gated, operator proof cycle pending (by design)

## Known honest limits

- Binaries are unsigned (SmartScreen/Gatekeeper warnings).
- Physical controller / Steam Deck / iPhone-in-hand tap-through is
  documented, not yet proven in hand.
- Roadmap items stay labelled roadmap, never claimed live.
- Counting shifts odds at the margins; the best single-rank next-card
  guess is usually under 10%. Exact math, no magic.

**HGX Arcade · HGX Engineering · Jarvis**
@basementjarvisu · basementjarvisunleashed@gmail.com
