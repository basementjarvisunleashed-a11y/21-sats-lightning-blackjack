# MUSE-HANDOVER — GUI Wallet tab + platform standards (2026-12-19)

> Standing protocol for every future Unsloth GUI pass:
> [docs/UNSLOTH-GUI-HANDSHAKE.md](docs/UNSLOTH-GUI-HANDSHAKE.md)
> Status sync live 2026-12-20: sandbox `STATUS.json` maintained by the
> local LLM; repo-root mirror on main (`0f6fa3f`); see
> [docs/UNSLOTH-STATUS-SYNC.md](docs/UNSLOTH-STATUS-SYNC.md).
> Seamless pipeline 2026-12-20: one loop laptop → GitHub → website →
> Genesis, 15-minute poll, `tools/seamless_pipeline.py`; see
> [docs/SEAMLESS-PIPELINE.md](docs/SEAMLESS-PIPELINE.md).
> Handshake v2 2026-12-21 (PR #110 merged beb59b9, 261/261 tests):
> STATUS mirrored identical both files, 2h checkpoints, stale
> detection, auto-handshake plan, 15-min poll executes; only human
> gates = approval card / seeds / blocked-mainnet-funding. Heavy
> reference in docs/SEAMLESS-PIPELINE.md — read it before any pass.

Handover brief from the local Unsloth frontend session (operator laptop sandbox) to Muse / any agent working this repo. Do not regenerate or replace gui.html without preserving the Wallet tab, responsible-play panel, skip link, high-contrast + forced-colors, and theme-color below.

## Summary

Increment on top of the merged `/gui` front-end (PR #49). Audited every feature the
server and the original `index.html` arcade expose, and made sure each one is either
present in the new GUI or one click away from it.

## What changed — `gui.html` only

### New "Wallet" sidebar tab (4th tab, next to Chat / Leaderboard / Count 18)
- **Faucet** — `POST /api/faucet` "Get free play sats" button (was missing entirely from the GUI, even though the main arcade has it).
- **Ledger** — `GET /api/history` rendered as the last 30 entries (currency, signed delta, balance after, reason), newest first.
- **Withdraw** — `POST /api/withdraw` form (bolt11 invoice + confirm checkbox). Exits are never gated, matching the server's honest-exit rule.
- **Deposits** — shown as locked with the same honest gate the main arcade uses ("locked until the operator proof cycle"), because `index.html` deliberately locks real-sats deposits too. No fake unlock invented.

### Footer "More surfaces" row
Links to the screens that own the remaining features, so nothing is stranded:
- `/blackjack` — full arcade (fairness proof, spectator19, tips, profile/VIP/rankings modals, waitlist)
- `/blackjack?solo=1` — solo mode deep link
- `/lobby`, `/offline` — lobby and offline play

### Wiring
- `switchTab` map extended with `wallet`; ledger loads on tab open.
- Faucet/withdraw handlers respect demo mode (clearly labelled, never pretends to move real sats).
- Status pill reports faucet/withdraw errors honestly.

## Feature coverage audit (GUI vs. everything else)

| Feature | Where |
|---|---|
| Hit / Stand / Double / Split / Surrender / Insurance | GUI buttons |
| Deal, chat, leaderboard, Count-18 heatmap, prediction engine, strategy hints | GUI |
| Guest + Nostr login/logout, health/reconnect pill | GUI |
| Seat rail, flex, side bets, pairs, dealer render | GUI |
| Faucet, ledger/history, withdraw | **GUI (new Wallet tab)** |
| Deposit | Locked with honest gate (same as main arcade) |
| Fairness proof, spectator19, tips, profile/VIP/rankings, waitlist | Full arcade via footer link |
| Solo mode | `/blackjack?solo=1` footer link |
| Lobby, offline play | Footer links |

Endpoints the GUI now touches: `/api/health`, `/api/state`, `/api/deal`, `/api/action`,
`/api/chat`, `/api/leaderboard`, `/api/count18/heatmap`, `/api/strategy`, `/api/guest`,
`/api/nostr/*`, `/api/faucet`, `/api/history`, `/api/withdraw`.

## Integrity notes (unchanged rules)
- Game truth only ever comes from the server; the GUI never deals or settles.
- Demo mode is loudly labelled; fake sats never masquerade as real ones.
- No bypasses, no mock cashier, no gated exits.

## Testing
- Tag balance and JS brace/paren balance verified on the edited file.
- No server-side code touched; `server.py` and all other screens unchanged.

## Platform-standard coverage (added this pass)

| Requirement | Source | GUI implementation |
|---|---|---|
| Responsible-play help + limits/reality-check/time-out/self-exclusion disclosure | RESPONSIBLE-PLAY.md (operator duty) | New "Responsible play" sidebar panel with helplines (CA/US/WW), crisis line, built-in protections summary, policy link |
| Skip-to-content link | accessibility | `.skip` link → `#tableMain` (main gains id + tabindex=-1) |
| High contrast | GUI-100 polish/access | `prefers-contrast: more` token overrides + `forced-colors: active` handling |
| Theme color (mobile chrome) | platform polish | `<meta name="theme-color" content="#082744">` |
| Live region (screen reader) | FRONTEND-FIXES #27 | `aria-live="assertive"` `#liveCards` + aria-live panels (pre-existing) |
| Keyboard play | FRONTEND-FIXES #27 | h/s/d/p shortcuts, visible `:focus-visible` outlines (pre-existing) |
| Reduced motion | FRONTEND-FIXES #27 | `prefers-reduced-motion` honoured (pre-existing) |

Verification: HTML tag balance OK, JS brace/paren balance OK (203/203, 661/661),
no build step, single file.


@basementjarvisu · basementjarvisunleashed@gmail.com
