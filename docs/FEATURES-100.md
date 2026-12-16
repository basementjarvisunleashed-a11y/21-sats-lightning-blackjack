# HGX Arcade - v13 features (172 live)

Every entry below is **live** and implemented - server API and/or
client UI, stdlib only, Bitcoin/sats only. The same registry is
served at `GET /api/features` (`registry`, `registry_count`); a test
asserts the count is at least 100 (172 in v13) and every entry is marked live.
Feature parity (anyone/invite, guest/NIP-07, play/real, local/world,
lobby/table) is in the same response as the parity matrix.

**Solo vs Dealer (v10.1 patch, registry was exactly 100 in v10.1):** the
multiplayer feature now reads "Multiplayer 5 seats + Solo vs Dealer"
in the parity matrix. Solo is a separate per-player session
(`POST /api/solo/deal`, `POST /api/solo/action`; empty-body deal =
instant rebet) that deals immediately against the dealer - no
waiting for other seats - with the same rules, side bets, insurance,
gates (guest/NIP-07, anyone/invite, play/real) and proof recording,
and never disturbs a multiplayer round in progress. Lobby catalog
card and table both carry a prominent **Play Solo vs Dealer** button
(`/blackjack?solo=1`).

## Lobby

| # | Feature | Where |
|---|---|---|
| 1 | Table search | lobby toolbar |
| 2 | Sort tables (seats/freshest/name) | lobby toolbar |
| 3 | Filter public/private/open seats | lobby toolbar |
| 4 | Filter by game (catalog-driven) | lobby toolbar |
| 5 | Favorite tables (star, persisted) | lobby cards |
| 6 | Recently played tables | lobby |
| 7 | Table ping / latency check | lobby cards |
| 8 | Table uptime badge | lobby node strip |
| 9 | Player-count sparkline | lobby stats |
| 10 | Copy join link | lobby cards |
| 11 | Copy invite code | dealer panel |
| 12 | QR code for table join URL | lobby + /api/qr.svg |
| 13 | QR code for onion address | lobby Genesis panel |
## Table

| # | Feature | Where |
|---|---|---|
| 14 | QR code for Lightning invoice | cashier |
## Lobby

| # | Feature | Where |
|---|---|---|
| 15 | Sats formatting (sats / k sats / BTC) | lobby + table toggle |
| 16 | Theme picker orange/blue/green | lobby + table |
| 17 | Compact/comfortable density | lobby + table |
| 18 | Reduced-motion toggle | lobby + table |
## Table

| # | Feature | Where |
|---|---|---|
| 19 | Sound toggle with synth sounds | table |
| 20 | Keyboard shortcuts | lobby + table |
## Lobby

| # | Feature | Where |
|---|---|---|
| 21 | Help overlay (?) | lobby + table |
| 22 | Changelog viewer | lobby + /api/changelog |
| 23 | Version badge | lobby + table header |
| 24 | Node health widgets | lobby step 2 |
| 25 | Next-block countdown estimate | lobby node strip |
| 26 | Fee estimate from own mempool (honest n/a) | /api/fees + lobby |
| 27 | Mempool explorer link | lobby node strip |
| 28 | Nostr relay status | lobby step 2 |
| 29 | npub identicon avatar | lobby identity |
| 30 | Player profile card | lobby identity + table |
| 31 | Follow players (local list) | lobby + standings |
## Table

| # | Feature | Where |
|---|---|---|
| 32 | Block/mute chat players (local) | table chat |
| 33 | Chat emotes | table chat |
| 34 | Chat commands /tip /stats /help | table chat |
## Lobby

| # | Feature | Where |
|---|---|---|
| 35 | Dealer announcement / MOTD banner | lobby + table |
## Platform

| # | Feature | Where |
|---|---|---|
| 36 | Maintenance mode (view/proof/withdraw stay open) | dealer panel |
## Table

| # | Feature | Where |
|---|---|---|
| 37 | Basic-strategy hint engine | table tools + /api/strategy |
| 38 | Odds calculator | table tools |
| 39 | Hand history export CSV/JSON | /api/export/history |
| 40 | Replay last hand | table tools |
| 41 | Insurance EV calculator | /api/strategy + table |
| 42 | Hi-Lo count tracker display | table tools |
| 43 | Session P&L graph (SVG) | table tools |
| 44 | Bankroll goal / stop-loss alerts | table tools |
| 45 | Auto-rebet configuration | table tools |
| 46 | Chip presets | table betting |
| 47 | Bet ladder (double/halve) | table betting |
| 48 | Quick double/split shortcuts | table keys D/P |
| 49 | Hand strength meter | table tools |
| 50 | Dealer bust probability | /api/strategy + table |
| 51 | Side-bet odds panel | table tools |
| 52 | Achievements/badges engine | /api/achievements + table |
| 53 | Daily block-seeded challenge | /api/challenge + table |
| 54 | Tournament mode (timed leaderboard) | /api/tournament + dealer |
| 55 | Private per-player notes (local) | table tools |
| 56 | Spectator count | table header + state |
| 57 | Seat reservation timer display | table |
| 58 | Turn timer display | table |
| 59 | AFK kick configuration (dealer) | dealer panel |
| 60 | Rake-free badge | table header |
| 61 | In-page fairness verifier | proof tab |
| 62 | Entropy contribution UI | proof tab |
| 63 | Proof bundle download | proof tab |
| 64 | Payment history export | /api/export/payments |
| 65 | Deposit presets | cashier |
| 66 | Withdraw address book (local) | cashier |
| 67 | Tip presets | tips tab |
| 68 | Weekly tip leaderboard | wall of fame |
| 69 | Flex post templates | social tab |
| 70 | Share card themes | /api/flex/<id>/card.svg?theme= |
| 71 | Comment/post reactions beyond like | /api/posts/<id>/react |
| 72 | Pinned flex (dealer) | /api/dealer/pin |
| 73 | Player titles from standings/ELO | /api/elo + standings |
| 74 | Season standings (90 days) | /api/standings?window=season |
| 75 | ELO rating | /api/elo + table |
| 76 | Win-rate badges | standings |
## Platform

| # | Feature | Where |
|---|---|---|
| 77 | Feature registry (v11, 100+ live entries) | /api/features |
| 78 | Game plugin manifest schema | /api/plugins/schema |
| 79 | Game SDK documentation | docs/SDK.md |
| 80 | Health dashboard page | /status |
| 81 | Metrics endpoint | /api/metrics |
| 82 | Dealer audit log | /api/dealer/audit |
| 83 | Database backup export (dealer) | /api/dealer/backup |
| 84 | Config export, secrets redacted (dealer) | /api/dealer/config |
| 85 | i18n strings file/endpoint | /api/i18n/en |
| 86 | Accessibility: ARIA, contrast, font size | lobby + table |
| 87 | PWA manifest + installable | /manifest.webmanifest |
| 88 | Offline play page + service worker | /offline + /sw.js |
| 89 | SVG favicon | /favicon.svg |
| 90 | OpenGraph/Twitter meta | lobby + table head |
| 91 | Sitemap + robots.txt | /sitemap.xml /robots.txt |
| 92 | Security headers (CSP/nosniff/frame) | every response |
| 93 | Rate-limit headers | API responses |
| 94 | Request IDs | X-Request-Id header |
| 95 | Structured JSON request logs | server log |
| 96 | Games catalog API (catalog-driven lobby) | /api/games |
| 97 | Feature parity matrix, all settings | /api/features |
| 98 | Stdlib QR encoder (byte mode, ECC M) | server/qr.py |
| 99 | Platform spec: add a future game | docs/PLATFORM.md |
| 100 | Embeddable health badge (block height SVG) | /badge.svg |

## v11 Tier-1 (101-128)

Patterns from the best blackjack platforms, Bitcoin-mapped. No copied assets, text or branding - mechanics only, all sats, NIP-07 + guest, dealer laptop/Core/LND, SHA-256 proof, all-settings parity.

| # | Feature | Where |
|---|---|---|
| 101 | Multi-hand solo 1-5 hands, per-hand bets | /api/solo/deal {hands:[bets]} + table |
| 102 | CLEAR / UNDO / DOUBLE-all bet controls | table solo panel |
| 103 | REBET and 2x REBET | /api/solo/deal rebet_multiplier + table |
| 104 | Pre-decision queue (early decisions) | /api/pre-decision + table |
| 105 | Auto-decisions (auto hit/stand/insurance) | /api/auto-settings + table |
| 106 | Strategy-chart autopilot (hint engine) | /api/auto-settings + table |
| 107 | Honest decision on timeout (stand 12+, hit <=11) | /api/timeout-decision + table |
| 108 | DEAL NOW (skip betting wait) | /api/deal-now + table |
| 109 | Infinite shared hand, unlimited players | /api/infinite/* + table |
| 110 | Limit tiers 21/210/2100/21000 sats | lobby cards + /api/dealer/table-config |
| 111 | Variants classic/speed/infinite/salon | lobby cards + /api/games |
| 112 | Side bet: any pair | table side bets |
| 113 | Side bet: hot 3 | table side bets |
| 114 | Side bet: bust it | table side bets |
| 115 | Side bet: dealer pair | table side bets |
| 116 | Published side-bet RTP/edge (computed) | /api/odds + table odds panel |
| 117 | Live stats HUD (streaks, hot/cold, win rate) | /api/stats/history + table |
| 118 | 200-round history with round slugs | /api/stats/history + table |
| 119 | Click history row: replay + proof verify | /api/stats/replay + table |
| 120 | Provably-fair drawer (commitment, entropy, nonce) | /api/proof/drawer + proof tab |
| 121 | Editable client seed feeding entropy | /api/client-seed + proof tab |
| 122 | Solo autoplay with mandatory caps | /api/solo/autoplay/* + table |
| 123 | Deposit/loss/wager limits day/week/month | /api/responsible/* + table |
| 124 | Reality check + session timer | /api/responsible + table |
| 125 | Time-out / self-exclusion per player | /api/responsible/timeout + table |
| 126 | VIP/XP levels and titles (edge-weighted) | /api/vip + table |
| 127 | Rakeback (% of theoretical edge) + claim timer | /api/vip/claim + table |
| 128 | Dealer promo pool, hash-chained ledger | /api/vip + /api/dealer/promo/fund |

Honest gates: real sats need dealer Core+LND PASS +
liquidity; fee estimate is n/a when the dealer mempool does not
answer; fedi guardians are trusted NIP-07 npubs; maintenance mode
keeps viewing, proof and withdrawals open.

## v12 NOSTR (129-152)

Relay pool + offline queue, NIP-44, signer abstraction, bunker/Android/read-only login, profiles/follows, registry over relays, catalog discovery, badges, standings/proof events, DM invites, live chat, zaps, nutzaps, presence, social graph, prefs/lists, NIP-98, compliance matrix, entities, cross-game reputation — enumerated live at `GET /api/features` and `GET /api/nostr`; spec in [NOSTR.md](NOSTR.md).

## v13 iPhone + iPad + website (153-172)

PNG icon set + apple-touch-icon, splash set, install coach, one-thumb
iPhone table, iPad split table/lobby grid, safe-area hardening,
offline shell v2, session handoff, NIP-46-first iOS identity, Web
Push, badging, wake lock, keyboard shim, design-matched website,
install funnel, Capacitor shell, docs/IOS.md, /api/ios,
multitasking degradation.
