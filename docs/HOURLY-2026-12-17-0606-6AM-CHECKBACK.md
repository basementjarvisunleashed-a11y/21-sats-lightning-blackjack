# 6am checkback — 2026-12-17 06:06 America/Toronto

HGX Arcade / 21 Sats Lightning Blackjack overnight run, morning
report. Real sats remain gated; no funding or channel action
taken. No secrets, no user screenshots in this update.

## Proof (verified this run)

- Dealer laptop stack (read-only SSH): bitcoin-qt, lnd, and tor
  (2 processes) running; 12 Docker containers up ~20h —
  blackjack-server up 8h (healthy), btcpay + nbxplorer +
  postgres (healthy), lnbits, rtl, nostr-strfry, nutshell,
  fedimintd, mempool web/api/db (healthy).
- GitHub Pages 200 (48,320 bytes, 0.53s), funnel lobby 200
  (21,793 bytes, 0.49s), funnel solo `/blackjack?solo=1` 200
  (44,871 bytes, 0.60s, play sats).
- `/api/health` 200 (0.78s): ok, version 14, dealer node pass,
  `real_sats_allowed: false`, proof chains hands 20 /
  payments 41, game Block 980,450 Round 3 (phase done),
  Genesis Table listed, onion announced.
- GitHub head before this update: `c7c2e66` (03:17 hourly
  record, pushed 06:04 ET). Actions: CI success on `c7c2e66`
  and `0744f49`; GitHub Pages and Release last success on
  `3b7b276`. Release `v14.0.0-beta` published: Windows
  `.exe`+ZIP, macOS binary+ZIP, Linux binary+ZIP,
  browser-extension ZIP, Docker image on GHCR.

## Honest gaps

- History purge force-push for the rotated Genesis table key
  still pending; do not describe it as done.
- Real sats stay locked (`ALLOW_REAL_SATS=0`) until the dealer
  funds LND and opens a channel on his own word; LND holds
  30,000 sats on-chain, 0 channels.
- Known build gaps: dealer props art, Settings/Portraits
  modals, widget customize, missions claim wiring.
- Release binaries are unsigned and, with Steam Deck / gamepad
  layouts, published but not yet proven in the dealer's hands.
- "Perfect" is not claimed: the core loop is live and verified
  headless/anonymous; in-hand proof is the dealer's checkback.
