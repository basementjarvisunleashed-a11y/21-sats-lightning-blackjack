# Packaging — every way to run HGX Arcade

Thesis: incentivize everyone to run a Bitcoin node + LND + Nostr.
Self-sovereign degeneracy / betting / gambling. Play/fake sats first;
real sats locked in beta everywhere below.

| Package | How | Honest gate |
|---|---|---|
| Website (fake sats) | https://basementjarvisunleashed-a11y.github.io/21-sats-lightning-blackjack/ embeds the live Genesis solo table; offline fallback linked | Genesis embed needs dealer laptop up |
| Genesis Table | https://hgx.tailde0a74.ts.net/ · Tor onion in README | Dealer laptop + node |
| Windows EXE + ZIP | GitHub Release `hgx-arcade-windows.zip` -> `hgx-arcade.exe`, opens lobby at 127.0.0.1:2121 | **Unsigned**: SmartScreen "More info -> Run anyway" |
| macOS binary ZIP | Release `hgx-arcade-macos.zip` | **Unsigned/unnotarized**: right-click -> Open |
| Linux binary ZIP | Release `hgx-arcade-linux.zip` (tarball-style archive; no AppImage yet) | chmod +x |
| Docker | `docker run -p 2121:2121 ghcr.io/basementjarvisunleashed-a11y/21-sats-lightning-blackjack:beta` or release tar.gz | Set env for own LNbits/LND (docs/SELF-HOST.md) |
| Browser extension | Release `hgx-arcade-extension.zip`, MV3; Chrome/Edge/Brave: Extensions -> Developer mode -> Load unpacked | Not in Chrome Web Store yet |
| iPhone/iPad app | Installable PWA: open Genesis Table in Safari -> Share -> Add to Home Screen. Manifest + service worker + icons served by the table | No App Store/TestFlight build: Apple 5.3.4/5.1.1(ix) gates + $99/yr + Mac/Xcode, see docs/IOS.md. PWA is the honest iOS path tonight |
| Android | PWA install prompt / Add to Home screen; Capacitor shell in capacitor/ | No Play Store build yet |
| Source | `./install.sh` or `python3 server.py` (stdlib only) | Your node/LND for real dealer mode |

Builds: `.github/workflows/release.yml` matrix (windows/macos/ubuntu
PyInstaller + smoke test of /api/health, lobby, solo table, manifest;
extension zip; Docker build+smoke+GHCR push) -> GitHub Release on tag
or manual dispatch. Every binary defaults: play sats only,
ALLOW_REAL_SATS=0, data in ~/.hgx-arcade, browser opens lobby.

Verify a package: launch it, lobby loads, PLAY SOLO, chip, BET & DEAL,
stand, settle, REBET & DEAL. That is the core loop; anything else is
beta surface, labelled as such.
