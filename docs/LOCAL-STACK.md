# Local stack note - Git, website, versions, platforms, release assets

![banner](../assets/banner.svg)

Verified on GitHub 2026-12-17. This note is the one-page map of what runs where, what is published, and what is **not** published - so nobody has to guess, and no platform or version is claimed that does not exist.

## The local stack (what a dealer actually runs)

| Layer | What | Required? |
|---|---|---|
| Game/platform server | `server.py`, Python 3.11+ standard library only, zero dependencies; `python3 server.py` then `http://localhost:2121` | Yes - this alone is the full play-sats platform |
| Frontend | Vanilla HTML/CSS/JS: `index.html` (table), `lobby.html`, `play-offline.html`, `website/*` (Pages). No build step, no framework, no CDN. See [FRONTEND-OVERHAUL.md](FRONTEND-OVERHAUL.md) | Served by the server / Pages |
| Bitcoin Core | Dealer's own node; sync/node-check gates real sats | For real sats / sovereign mode |
| Lightning | Dealer's own LND (LNbits cashier wallet on it); deposits, withdrawals, escrow | For real sats; currently gated until funded + proof cycle ([REAL-SATS-RUNBOOK.md](REAL-SATS-RUNBOOK.md)) |
| Nostr | NIP-07 signer identity (guest fallback), relay announcements, signed standings/proofs; own relay optional | Identity yes; own relay optional |
| Exposure | Localhost, LAN, Tailscale Funnel, Tor onion, or VPS + Caddy ([DEPLOY.md](DEPLOY.md), [SELF-HOST.md](SELF-HOST.md)) | Dealer's choice; never expose admin/macaroons |
| Data/secrets | `.env` from `.env.example`; macaroons, TLS certs, wallet files and seeds stay local and are never committed | Yes, local only |

Play sats work with none of Core/LND/relay running, and are labelled play/fake. Real sats stay gated - that gate is a feature, not a missing download.

## Git

- Repository: `basementjarvisunleashed-a11y/21-sats-lightning-blackjack`, default branch `main`, MIT.
- Clone: `git clone https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack.git`
- Fork/fix flow, labels and review expectations: [../CONTRIBUTING.md](../CONTRIBUTING.md) and [FRONTEND-OVERHAUL.md](FRONTEND-OVERHAUL.md).
- History is append-only: versions are reachable by commit/zip (see [VERSIONS.md](VERSIONS.md)); do not rewrite published history to "tidy" old versions.
- Workflows: CI, CodeQL, Pages, Release (`.github/workflows/`). Pages publishes `website/*` only.

## Website

- Public site (GitHub Pages): https://basementjarvisunleashed-a11y.github.io/21-sats-lightning-blackjack/ - static lobby/play page, fake sats, embedded table.
- Social/share art: repo Settings social preview PNG, committed copy at `website/21-sats-social-preview.png` (1280x640, verified live on Pages 2026-12-17), wired as `og:image`/`twitter:image` in `website/index.html`; SVG sources in `assets/`.
- Live dealer table (when the dealer's laptop + node are up) is linked from the README; the Pages site is the always-on front door, not the cashier.

## All versions - game and platform

Full table with commit/zip links: [VERSIONS.md](VERSIONS.md). Summary, verified 2026-12-17:

- **Tagged GitHub Releases (7):** `v10.0.0`, `v14.0.0-beta`, `v15.0.0-beta`, `v16.0.0-beta`, `v17.0.0-beta`, `v18.0.0-beta`, and `v18.0.0` (Latest, final). Tags match releases exactly - there are no other tags.
- **v1-v9 and v11-v13** exist in git history and documentation (commit/zip per [VERSIONS.md](VERSIONS.md)); they were **not** published as tagged releases and have **no release assets**. Do not link a "v11 download" - link the commit/zip or the nearest tagged release.
- Current: **v18.0.0 final** - counting + prediction engine, registry 330, health version 18, 79 live / 21 roadmap in each feature hundred.

## Platforms and release assets - verified 2026-12-17

Every tagged release above carries **9 assets**: Windows, macOS (Apple), Linux, browser extension, and source archives, each with a SHA-256 shown on the release page. Latest (`v18.0.0`) verified asset by asset:

| Platform | Asset | Size |
|---|---|---|
| Windows | `21sats-windows.exe` | 8.09 MB |
| Windows (zip) | `21sats-windows.zip` | 7.89 MB |
| Apple macOS | `21sats-macos` | 7.2 MB |
| Apple macOS (zip) | `21sats-macos.zip` | 7.06 MB |
| Linux | `21sats-linux` | 20.1 MB |
| Linux (zip) | `21sats-linux.zip` | 19.9 MB |
| Browser extension | `21sats-extension.zip` | 1.48 KB |
| Source | `Source code (zip)` / `Source code (tar.gz)` | - |

Downloads: https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/releases/latest

Honest platform notes:

- Binaries are **unsigned** (SmartScreen/Gatekeeper warnings expected); verify the SHA-256 on the release page before running. See [PACKAGING.md](PACKAGING.md).
- **Apple iPhone/iPad:** installable PWA (Add to Home Screen) and Capacitor shell in `capacitor/`; there is **no App Store / TestFlight build** published. Do not claim one. See [IOS.md](IOS.md).
- **Android:** PWA / browser; no Play Store build published.
- **Steam Deck:** 1280x800 layout, touch + gamepad, zero-install via Pages/live link; no Steam store build.
- **Docker/GHCR, install script, extension load-unpacked:** see [PACKAGING.md](PACKAGING.md) and [DEPLOY.md](DEPLOY.md); the extension asset is small because it is a thin shell - if it ever fails to load unpacked, file an issue with the browser and version rather than assuming a store listing exists.
- No AppImage/Flatpak yet.

## Verify it yourself (2 minutes)

1. Releases page: 7 releases, Latest `v18.0.0`, 9 assets each, SHA-256 per asset.
2. Tags page: same 7 tags, nothing else.
3. Pages site loads and its `og:image` PNG loads at 1280x640.
4. Fresh clone: `python3 server.py`, lobby + table load, fake-sats hand settles, `GET /api/health` reports version 18 / registry 330.
5. Anything above that does not match is a bug in this note or the release - open an issue; do not quietly edit the claim.
