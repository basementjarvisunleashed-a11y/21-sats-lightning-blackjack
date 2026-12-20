# PATH 5 — FRONTEND POLISH (2026-12-20)

Branch: `front-polish-2026-12-20` (stacked on signet-prep for the STATUS chain).
Synced main: `ec60b48` (PR #74 published, mirror cleanup merged). No direct pushes.

## What changed

1. **Dead-end fix (`gui.html`)** — `render()` disabled Deal whenever phase was
   `done` with hands present, but the server's `/api/deal` accepts a deal from
   `done` (it clears the finished table and opens a fresh round via `take_seat`).
   The table sat frozen at "done" with no way forward in the UI. `betting` now
   includes `st.phase === "done"`, with a comment documenting the server contract.
2. **Link contrast fix (from the audit pass, carried on this branch)** — global
   `a{color:var(--gold)}` + `a:hover` rule added; the "Full responsible-play
   policy" link previously fell back to the browser default (measured 1.5:1).
3. **Evidence assets** — Playwright screenshots in `docs/assets/` (desktop
   1440×900, mobile 375×812, betting-lockdown run).

## Evidence table (live server 127.0.0.1:2121, Chromium/Playwright, demo mode)

| Check | Result |
|---|---|
| Desktop 1440px overflow | 0 px horizontal |
| Mobile 375px overflow | 0 px horizontal |
| Deal on `done` table (the fix) | enabled; Enter deal → "guest to act: 20." |
| Deal sides ON (desktop) | preview "bet 100, Any Pair +21, 21+3 +21 = 142 sats total. Blackjack pays 3:2, floored to whole sats." |
| Sides escrow | ledger −100 / −21 / −21 exact, hash-chained |
| Settle | "dealer busts, win 100 sats … net +331"; balance delta +200; session "1W/0L/0P" |
| Keyboard-only tab nav | ArrowRight×3 → Wallet selected (`aria-selected=true`), Chat hidden, focus outline `solid` visible |
| Key shortcuts | `aria-keyshortcuts` declared: hit=h stand=s double=d split=p; handler fires only when enabled |
| Console errors | 0 (desktop + mobile) |
| Contrast ink #eef4fa | 14.14:1 panel / 11.02:1 felt — AAA |
| Contrast ink-dim #9fb3c8 | 7.28:1 panel / 5.67:1 felt — AAA panel, AA felt |
| Contrast gold #e8b33c | 8.16:1 panel / 6.36:1 felt — AAA panel, AA felt |
| HC theme ink #ffffff / ink-dim #d7e3f0 | 15.66:1 / 12.04:1 — AAA |
| Focus-visible | 3px gold outline, offset 2px; forced-colors override present |
| Dead-button sweep (prior pass) | only betting-phase-disabled action buttons — state, not dead |
| Empty states | honest: "No messages yet." / "Demo mode: no real ledger here." / "Heat map empty or shape not recognised." / "No cards dealt" |
| Full test suite | 269 passed (incl. 24/24 betting-lockdown contract tests) |

Screenshots: `docs/assets/pass5-desktop.png`, `pass5-desktop-after-deal.png`,
`pass5-mobile-375.png`, plus the earlier betting-lockdown run
(`desktop-01…04`, `mobile-375-01…02`, `pass5-betting-lockdown-evidence.json`).

## Honest gaps

- `ink-dim` and `gold` on the green felt are AA (5.67 / 6.36) not AAA — felt is
  decorative background; all panel text is AAA. Not changed this pass.
- Mobile Deal shows disabled in the frozen-`done` screenshot: the mobile guest
  had not been re-seated at capture time; the desktop keyboard-deal proves the fix.
- No mainnet anything. Real sats only ever via dealer Core RPC + LND direct REST.

## Pass 3 / Pass 4 status (as ordered)

- **Pass 3 Genesis proof:** done with honest gaps — table live, all endpoints
  verified (`docs/GENESIS-PROOF-2026-12-20.md`); Tor down → onion PENDING, not
  faked; Docker down → native; Genesis badge not yet set (Jarvis publish step).
- **Pass 4 Signet drill prep:** preflight done (`docs/SIGNET-DRILL-PREFLIGHT-2026-12-20.md`);
  runbook-exact configs staged, no secrets; BLOCKERS: Tor 9050 down,
  bitcoind/lnd binaries missing, signet faucet external. Issue #14 stays open —
  closes only on live drill proof. No mainnet.
