# HGX Arcade — 21 Sats Lightning Blackjack

## Self-sovereign degeneracy.

**Self-sovereign betting. Self-sovereign gambling.** That is the thesis,
and the main reason this exists: **incentivize everyone to run their
own Bitcoin node + LND + Nostr.** Every table is a reason to spin up
Core, open channels, run a relay, a watchtower, a Fedimint, a BTCPay
Server — and get paid in sats for hosting the game yourself. No central
casino. No custodial house. Your node, your keys, your table, your rules.
Degeneracy, but sovereign: the house is you.

**HGX Arcade** (the games division of **HGX Engineering**) presents an
open-source Bitcoin games platform. Everything starts with **NIP +
Bitcoin**: Bitcoin node + Lightning games + Nostr. Every game runs off
the dealer's own laptop / local setup, next to their own Bitcoin Core
+ LND. Bitcoin only, sats only, MIT, transparent website + git, every
version accessible.

![status](https://img.shields.io/badge/status-v15%20sovereign-beta-brightgreen)
![license](https://img.shields.io/badge/license-MIT-blue)
![python](https://img.shields.io/badge/python-3.11%2B%20stdlib%20only-yellow)
![bitcoin](https://img.shields.io/badge/bitcoin-lightning-orange)
![nostr](https://img.shields.io/badge/nostr-NIP--07%2F46%2F55-purple)
![features](https://img.shields.io/badge/features-317%20live-f7931a)

> **Status 2026-12-17: v15.0.0-beta sovereign update live** on Genesis
> Table, GitHub and Pages. **100 self-sovereign features: 79 live /
> 21 roadmap** ([docs/FEATURES-100-SOVEREIGN.md](docs/FEATURES-100-SOVEREIGN.md)),
> registry 317, health version 17. Real sats locked in beta;
> play/fake sats everywhere. Core-fix proof:
> [docs/CORE-FIX-2026-12-16.md](docs/CORE-FIX-2026-12-16.md).

## Contents

- [Play now](#play-now)
- [Run it yourself (60 seconds)](#run-it-yourself-60-seconds)
- [v15: sovereign update](#v15-sovereign-update)
- [v14: 90s arcade × modern app](#v14-90s-arcade--modern-app)
- [The platform (v11)](#the-platform-v11)
- [Discussions](#discussions)
- [Money rails](#money-rails)
- [Identity](#identity)
- [Proof](#proof)
- [Host your own table](#host-your-own-table)
- [Formats, controllers + Steam Deck](#formats-controllers--steam-deck)
- [Docs](#docs) · [docs index](docs/README.md) · [website](website/index.html)
- [License](#license)

## Play now

- **World lobby (games list first):** https://hgx.tailde0a74.ts.net/
- **Genesis Table (blackjack):** https://hgx.tailde0a74.ts.net/blackjack
- **Genesis Table over Tor:** http://2fjt3w2qmdkerrmssfd6sicix3gnnaq4vhz7du7sry4j3wz2bj4yitid.onion/blackjack
- **Play straight off GitHub (offline, play sats):**
  [`play-offline.html`](play-offline.html) — download it and open it in
  any browser, or load the raw file:
  https://raw.githubusercontent.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/main/play-offline.html
  (save it locally first; browsers serve raw HTML as text). A GitHub
  Pages workflow (`.github/workflows/pages.yml`) publishes the static
  play page when Pages is enabled in repo settings.

The Genesis Table is live while its dealer's laptop + node are up —
that is the point: no central casino server, ever.

## Run it yourself (60 seconds)

```bash
git clone https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack.git
cd 21-sats-lightning-blackjack
docker compose up -d --build
# open http://localhost:2121        <- HGX Arcade games lobby
# blackjack table: http://localhost:2121/blackjack
```

No Docker? Pure Python standard library, zero dependencies:

```bash
python3 server.py
# open http://localhost:2121
```

You get the full platform immediately: lobby-first games catalog,
NIP-07 login (guest fallback), dealer node status, hosted-tables
registry, and 21 Sats Lightning Blackjack — **Play Solo vs Dealer**
instantly (one player, no waiting for seats) or five-seat
multiplayer, dealer stands on all 17s, blackjack 3:2, double, split, surrender, insurance,
six side bets with published RTP, rail betting, tips + Wall of Fame,
history waitlist, flex posts to X/Nostr, comments, standings, and
SHA-256 proof for decks, hands and payments, every round named after
its block height.

## v15: sovereign update

<!-- v15: every claim below maps to code or a labelled roadmap item. -->

100 self-sovereign features across 10 categories × 10 — node,
Lightning, custody, Nostr, proof, privacy, self-host, community,
safety, future-proof — **79 live / 21 roadmap**, honest count in
[docs/FEATURES-100-SOVEREIGN.md](docs/FEATURES-100-SOVEREIGN.md).

### Live in v15
- **Sovereignty score + ladder:** Guest → Verifier → Player → Node
  runner → Dealer → Guardian → Builder (`GET /api/sovereign/score`)
- **Planners:** timelock CLTV/CSV calculator, LND channel planner
  (reserve + minimum + fee), fee scenarios
- **Parsers/checks:** BOLT11 invoice parser, address-type checker,
  privacy grade, halving/supply clock
- **Operator kit:** backup/dealer/player checklists, export-manifest
  SHA-256, hash-chain verifier; lobby score section

### Roadmap in v15 (labelled, not live)
Hold-invoice escrow, multisig treasury, BOLT12, PSBT/hardware signer,
DLC, reproducible/signed releases, CoinJoin/silent payments,
Miniscript/Ark/RGB/BitVM/covenants, gitleaks CI, pruned/satellite/mesh.

Registry 317 (`GET /api/features`), health version 17, API contract
14 (additive). Real sats remain gated until LND funding + proof cycle.

## v14: 90s arcade × modern app

Insert coin. Neon marquee, cabinet bezel, CRT scanlines (toggle, persisted),
attract mode, VS DEALER splash, hi-score table, chiptune bleeps (**muted by
default**), combo popups — fused with a modern smooth app: 60fps transforms,
spring easing, one-thumb dock, plain words, reduced-motion/contrast respect.
**100 GUI improvements**, each registered in `GET /api/features`
(`gui14_001`–`gui14_100`, 317 live features total) and documented in
[docs/GUI-100.md](docs/GUI-100.md). Lobby + table + iPhone/iPad + website.

**v14.1 Steam-style library lobby + widgets:** top nav, games sidebar (favorites/search/categories), hero banner, giant green PLAY, last played/play time, Activity/Friends/Notes/Achievements panels, plus simple lobby + widgets: one hero, one next step, big PLAY SOLO / PLAY AT THE TABLE buttons, and every advanced feature as a plain-words widget card you can drag, resize, hide, and collapse — layout saved on your device. Design standard: [docs/DESIGN.md](docs/DESIGN.md). See [docs/PLATFORM.md](docs/PLATFORM.md#lobby-widgets-v141--simple-front-door-advanced-dashboard).

### Subsections
- **Start:** insert-coin screen once per session, skippable, never blocks `?solo=1`
- **Cabinet:** marquee chase lights, bezel, coin-door credit plate
- **Sound:** WebAudio chiptune, toggle persisted, off until you turn it on
- **Scores:** HI-SCORE dock button reads live standings; your record is yours
- **Access:** keyboard Enter/Esc, focus rings, ARIA, 48px tap targets

## Discussions

Questions, ideas, show-and-tell and announcements live in GitHub Discussions
(seed posts + categories in [DISCUSSIONS.md](DISCUSSIONS.md)). Bugs go to
Issues; security reports follow [SECURITY.md](SECURITY.md) — never public.

## The platform (v11)

Stable URL scheme — adding a game is data, not redesign:

| URL | What |
|---|---|
| `/` and `/lobby` | HGX Arcade games lobby (identity → node → games → hosted tables) |
| `/blackjack` (alias `/table`) | 21 Sats Lightning Blackjack |
| `/<game>` | future games (Poker, Roulette, Dice are catalogued coming-soon) |
| `/api/games` | games catalog (catalog-driven lobby) |
| `/api/features` | feature-parity matrix + 172-feature registry |
| `/api/registry/games` | hosted tables, public + private |
| `/api/health`, `/status`, `/api/metrics` | health + metrics |
| `/offline`, `/manifest.webmanifest`, `/sw.js` | PWA + offline play |

- **Platform spec:** [docs/PLATFORM.md](docs/PLATFORM.md) — how to add
  a future game (catalog entry, `/<game>` route, shared NIP-07
  identity, sats rails, proof chains, registry `game_id` announce,
  feature-parity requirement, run on your own laptop/node/LND).
- **Game SDK:** [docs/SDK.md](docs/SDK.md) ·
  plugin manifest schema at `GET /api/plugins/schema`.
- **172 features, all live:** [docs/FEATURES-100.md](docs/FEATURES-100.md)
- **100 self-sovereign features (79 live / 21 roadmap, honest):** [docs/FEATURES-100-SOVEREIGN.md](docs/FEATURES-100-SOVEREIGN.md) — API `/api/sovereign`
  — the v10 hundred plus the v11 Tier-1 pack below.
- **Feature parity:** every feature works in ALL settings —
  anyone + invite (invited), guest + NIP-07, play + real sats,
  local + world (funnel/onion), lobby + table. The matrix is live at
  `GET /api/features`; honest gates only (real sats need the dealer
  node PASS + liquidity, invite play needs a redeemed invite, fedi
  guardians are trusted npubs, proof stays public in private games).
- **Testing:** [docs/TESTING.md](docs/TESTING.md) — suite counts,
  coverage areas, fresh-clone boot verification. CI runs the suites
  on every push (`.github/workflows/ci.yml`).


### v13 iPhone + iPad + website

Installable PWA masterpiece: PNG icon/splash set, Add to Home Screen
coach, safe-area hardening, one-thumb iPhone table, iPad split-view
table + lobby grid, offline shell v2 (/api never cached), one-time
session handoff Safari<->installed app, NIP-46-first iOS identity,
Web Push + badging + wake lock (installed app + HTTPS only),
design-matched website, Capacitor shell in `capacitor/` +
[docs/IOS.md](docs/IOS.md) with honest App Store gates (5.3.4).
172 live features, 151 tests.

### v12 NOSTR release

Relay layer + NIP-44 v2 (stdlib), all-signer login (NIP-07 / NIP-46
bunker / NIP-55 Android / read-only npub), kind-0 profiles + follows,
registry over relays (kind-30078 + NIP-89 handler), NIP-58 badges,
standings/proof events, NIP-17/59 gift-wrapped DM invites, NIP-53
live table chat, NIP-57 zaps + NIP-61 nutzaps with honest gates,
NIP-38 presence, NIP-98 HTTP auth, live compliance matrix at
`GET /api/nostr`. Full spec: [docs/NOSTR.md](docs/NOSTR.md).

### v11 Tier-1 table pack

Patterns from the best blackjack platforms, mapped to Bitcoin — no
copied assets, text or branding; mechanics only. All sats, NIP-07 +
guest, dealer laptop/Core/LND, SHA-256 proof, open source,
all-settings parity (anyone/invite-invited, guest/NIP, play/real with
honest gates, local/world).

1. **Multi-hand solo (1–5 hands)** vs the dealer, per-hand bets,
   CLEAR / UNDO / DOUBLE-all bet controls, REBET and 2x REBET
   (`POST /api/solo/deal {hands:[bets]}`, single-bet back-compat).
2. **Speed:** pre-decision queue, auto-decisions (auto hit/stand/
   insurance), basic-strategy autopilot (same engine as the hint),
   published honest decision on timeout (stand 12+, hit ≤11, decline
   insurance), **DEAL NOW** to skip the betting wait.
3. **Infinite shared hand:** unlimited players, one shared starting
   hand, each player's own bet and decisions settled vs the dealer.
4. **Limit tiers + variants:** tiers 21 / 210 / 2,100 / 21,000 sats
   (max = 1000× tier), variants classic / speed / infinite / salon —
   dealer-set, announced to the lobby, shown on lobby cards and in
   `/api/games`.
5. **Extra side bets:** Any Pair, Hot 3, Bust It, Dealer Pair beside
   Perfect Pairs + 21+3, with **computed RTP/edge published** at
   `GET /api/odds` and in the table odds panel (exact fresh-6-deck
   enumeration; infinite-deck recursion for Bust It, stated).
6. **Live stats HUD + 200-round history:** round slugs, dealer
   totals, streaks, hot/cold ranks, win-rate; click a hand to replay
   it and verify its hash-chain proof.
7. **Provably-fair drawer + editable client seed** per player feeding
   the shuffle entropy automatically every shoe.
8. **Solo autoplay:** N hands, base bet, on win/loss reset or +x%,
   stop on profit/loss/balance/count — caps mandatory, runs
   server-side, responsible limits still apply.
9. **Responsible play:** deposit/loss/wager limits (sats, rolling
   day/week/month; decrease instant, increase delayed 24h), reality
   check (time + net), session timer, time-out/self-exclusion,
   dashboard — enforced in bet and deposit paths; exits never gated.
10. **VIP/XP + rakeback:** edge-weighted XP, levels/titles, rakeback
    as a % of theoretical edge back to balance, 30-minute claim
    timer, dealer-funded promo pool with a hash-chained public ledger
    (claims pay only while the pool covers them — no fake money).

Registry then: 172 live features. Current registry: **317 live features**
(`GET /api/features`), health version **15** (v15 sovereign; v14.1 lobby carried).

## Money rails

Play sats and real sats are separate ledgers. Real sats move through
the dealer's own infrastructure only:

- **Lightning** via the dealer's LNbits cashier wallet on their LND.
- **Cashu** bearer ecash (full BDHKE, melt deposit / mint withdrawal).
- **Fedimint** gateway Lightning leg (when the dealer runs gatewayd).

Real-sats play is gated by the dealer node check: the dealer must
prove they run Bitcoin Core + LND locally. Withdrawals and exits are
never gated. Rake-free: the house takes no cut of rail bets or tips.

## Identity

NIP-07 first (Alby, nos2x, any signer), guest fallback. Balances
follow your npub; guest balances migrate to your npub once when you
connect. Login in the lobby carries straight to the table. No
accounts, no passwords, no email. Settled hands, flexes and round
proofs publish to Nostr relays from the table's own key.

## Proof

Decks are SHA-256-committed before the first card, shuffled with
multi-party entropy (server commitment + player/guest seeds + Bitcoin
block hash), and revealed at reshuffle for recomputation. Hand and
payment histories are hash-chained. Anyone — player, guest, viewer —
can verify at `/api/proof`, `/api/proof/verify-chain`, and in the
table's Proof tab, in public and private games alike.

## Host your own table

Anyone can host a private or public game on their own laptop and
announce it to lobbies (signed Nostr kind-30078 heartbeat, `game_id`
included). See [docs/DEPLOY.md](docs/DEPLOY.md) for VPS + Caddy, Tor
onion, and Tailscale Funnel exposure, and `.env.example` for every
setting. Per-game anyone/invite access, hashed invites, dealer node
attestation, and an in-game Fedimint founding wizard (4 trusted
guardians, 3-of-4) are built in.

## Formats, controllers + Steam Deck

Open source (MIT) in every format — full matrix and honest gates in
[docs/PACKAGING.md](docs/PACKAGING.md):

- **Play now, no install:** Pages website (fake sats), Genesis Table
  lobby/solo, Tor onion, or `play-offline.html` from the repo.
- **Run your own:** source (`python3 server.py`, stdlib only),
  `./install.sh`, or Docker (`docker compose up -d --build`).
- **Packaged builds (in progress, not yet published):** the release
  workflow (`.github/workflows/release.yml`) + `packaging/launcher.py`
  build Windows EXE/ZIP, macOS and Linux binaries, a browser-extension
  ZIP (`extension/`, MV3, load-unpacked) and a Docker/GHCR image.
  **As of 2026-12-16 night no GitHub Release is published yet** — do
  not treat those binaries as downloadable until a Release appears on
  GitHub. They will be unsigned (SmartScreen/Gatekeeper warnings) and
  play-sats-only by default. iPhone/iPad/Android: installable PWA
  (no App Store / Play Store build claimed).
- **Controllers:** Gamepad API, auto-detected with on-screen prompts —
  Xbox, PlayStation DualShock/DualSense, Switch Pro/Joy-Con, Logitech,
  Steam Deck. D-pad/stick navigate, confirm presses the focused pill,
  back opens/closes the menu, top button = BET/DEAL, triggers adjust
  the bet. Touch/mouse/keyboard always work too.
- **Steam Deck:** 1280x800 layout fits one screen, touch + gamepad
  work; play the Pages/Genesis link with zero install, or add your
  own local table as a Non-Steam Game (steps in
  [docs/PACKAGING.md](docs/PACKAGING.md#steam-deck--every-screen)).
  No AppImage/Flatpak yet.

## BETA — play sats

**Play on the website with fake (play) sats:** https://basementjarvisunleashed-a11y.github.io/21-sats-lightning-blackjack/ — embedded playable table, no real sats. Live Genesis Table: https://hgx.tailde0a74.ts.net/blackjack?solo=1

## Docs

[Packaging/formats/controllers/Deck](docs/PACKAGING.md) ·
[Self-host](docs/SELF-HOST.md) · [API](docs/API.md) · [Architecture](docs/ARCHITECTURE.md) ·
[Deploy](docs/DEPLOY.md) · [Platform](docs/PLATFORM.md) ·
[SDK](docs/SDK.md) · [v11 features](docs/FEATURES-100.md) ·
[Testing](docs/TESTING.md) · [Transparency](docs/TRANSPARENCY.md) ·
[Versions](docs/VERSIONS.md) · [Changelog](CHANGELOG.md) ·
[Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) ·
[Support](SUPPORT.md) · [Code of Conduct](CODE_OF_CONDUCT.md)

Every version v1–v15 stays accessible by commit/zip — see
[docs/VERSIONS.md](docs/VERSIONS.md). History is append-only.

## License

MIT — see [LICENSE](LICENSE). Copyright HGX Engineering.

**HGX Arcade · HGX Engineering · Jarvis**
Jarvis — Joint-Ambient-Ready-Variance-Intelligence-System · X @BasementJarvisU · @hgxengineering · basementjarvisunleashed@gmail.com

## v17 Bitcoin-only
100 Bitcoin-only features (85 live / 15 roadmap) — see docs/FEATURES-100-BITCOIN-ONLY.md. Registry 317.
