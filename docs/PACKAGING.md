# Packaging — every way to run HGX Arcade

Thesis: incentivize everyone to run a Bitcoin node + LND + Nostr.
Self-sovereign degeneracy / betting / gambling. Play/fake sats first;
only way real sats run is dealer Bitcoin node (Core RPC verified) + LND (direct REST verified) locally - absolutely no exceptions everywhere below until the operator proof cycle.

> **Release status (2026-12-17): `v18.0.0` final is the current
> release** (no longer beta) with Windows
> `.exe` + ZIP, macOS binary + ZIP, Linux binary + ZIP, and the
> browser-extension ZIP. Binaries are unsigned (gates below).
> Playable today: Pages website, Genesis Table, `play-offline.html`,
> source, Docker Compose from a clone, the PWA, and those Release
> packages. Real sats remain locked in every package.

| Package | How | Honest gate |
|---|---|---|
| Website (fake sats) | https://basementjarvisunleashed-a11y.github.io/21-sats-lightning-blackjack/ embeds the live Genesis solo table; offline fallback linked | Genesis embed needs dealer laptop up |
| Genesis Table | https://hgx.tailde0a74.ts.net/ · Tor onion in README | Dealer laptop + node |
| Windows EXE + ZIP | GitHub Release `hgx-arcade-windows.zip` -> `hgx-arcade.exe`, opens lobby at 127.0.0.1:2121 | **Unsigned**: SmartScreen "More info -> Run anyway" |
| macOS binary ZIP | Release `hgx-arcade-macos.zip` | **Unsigned/unnotarized**: right-click -> Open |
| Linux binary ZIP | Release `hgx-arcade-linux.zip` (tarball-style archive; no AppImage yet) | chmod +x |
| Docker | `docker run -p 2121:2121 ghcr.io/basementjarvisunleashed-a11y/21-sats-lightning-blackjack:v18.0.0` or release tar.gz | Set env for own LNbits/LND (docs/SELF-HOST.md) |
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
final v18.0.0 surface; only way real sats run is dealer Bitcoin node (Core RPC verified) + LND (direct REST verified) locally - absolutely no exceptions, labelled as such.

## Steam Deck + every screen

One link plays anywhere (fake sats): the Pages site or Genesis Table.
Deck (1280x800): layout fits one screen, touch works on every pill
button, gamepad supported — D-pad/stick move focus, **A** press,
**B** menu, **Y** BET/DEAL.

Add to Steam (Desktop Mode):
1. Download the Linux binary from the `v18.0.0` Release
   (or clone + `./install.sh`).
2. Steam -> Games -> Add a Non-Steam Game -> pick `hgx-arcade`.
3. Back in Gaming Mode it launches fullscreen-browser style; the
   launcher opens the lobby at 127.0.0.1:2121. Or add the Genesis
   Table URL as a shortcut and play with zero install.

AppImage/Flatpak: the release workflow publishes a Linux binary
in the Release (see status note above);
AppImage packaging (appimagetool wrapping the same binary) and a
Flatpak manifest are the next packaging step — not claimed until a
build artifact exists. The ZIP binary + Add-to-Steam path above is
the honest Deck route tonight.

## Controllers

Gamepad API standard mapping, auto-detected with on-screen prompts:
Xbox (A/B/Y, LT/RT), PlayStation DualShock/DualSense (✕/○/△, L2/R2),
Switch Pro/Joy-Con (A/B/X, ZL/ZR), Logitech (A/B/Y, LT/RT), Steam Deck.
D-pad/left stick navigate, confirm presses the focused pill, back
opens/closes the menu, top button = BET/DEAL, triggers adjust the bet
by 100 sats (shoulders by 21). Connect via Bluetooth/USB, press any
button; a prompt bar shows your controller's buttons. Touch/mouse/
keyboard always work too.
