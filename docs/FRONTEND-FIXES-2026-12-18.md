# Frontend fixes — 2026-12-18 (#11, #26–#29)

Implemented in-house, no API/game-logic/money-format change, no build step,
framework, CDN, or hosted font.

## #26 Design tokens (lobby)

Semantic CSS custom properties are defined once at the top of
`lobby.html`: `--ink`, `--ink-soft`, `--muted`, `--gold`, `--gold-deep`,
`--felt`, `--felt-deep`, `--panel`, `--panel-deep`, `--line`, `--link`,
`--accent`, `--danger`, `--bitcoin`, `--radius-sm/md/lg`,
`--space-sm/md/lg`, and `--shadow-card`. Repeated stylesheet colours now
use `var(--…)`. Values are the exact former hex values; before/after
375px lobby screenshots are visually identical apart from the random
guest name.

## #27 Table accessibility

`index.html` has one polite, atomic screen-reader live region. It announces
dealer up-card/visible cards, your cards and total, phase message, and
settlement in plain words, deduplicated so polling does not repeat unchanged
state. Hole-card total is not announced. Every interactive control has a
visible `:focus-visible` outline; recreated bet/action/seat controls keep
or hand off keyboard focus across renders and phase changes. Player action
order is HIT, STAND, DOUBLE, SPLIT, SURRENDER. Reduced-motion is honoured.
Proof was a keyboard-only fake-sats solo hand in headless Chromium:
BET & DEAL landed focus on HIT, STAND settled, and the live region announced
cards, totals, dealer total, and settlement. (No separate screen-reader
product was available in the build environment; the live-region text and
keyboard path were inspected directly.)

## #28 Heat-map narrow screens

The stand-EV heat map is a labelled, keyboard-focusable horizontal scroll
region with hint text and an inset affordance. Row/column headers are
sticky, every value remains text with a descriptive `title`, and the 5s
refresh preserves `scrollLeft`. Measured in Chromium: at 320px and 375px
the document width equals the viewport (no page horizontal scroll), while
the heat region scrolls internally (520px content) and kept scrollLeft=180
across refresh.

## #29 Lobby table-list states

The lobby now lists hosted tables from the existing
`GET /api/registry/games` contract (no API shape change) with explicit
states: first-fetch loading skeleton, empty (“No tables yet” + PLAY SOLO
next action), error/offline (plain reason, last good list preserved, Retry
button), and populated. Retry only re-fetches the list; no money-moving POST
is retried. Play sats are labelled fake and the real-sats control is disabled
with the operator-proof-cycle reason. Empty/error states were reproduced by
route interception in Chromium and screenshotted at 375px.

## #11 Presentation

Sections that previously sat after `</html>` are back inside `<body>`, so
the lobby document has one valid tail. Social preview, og:image, banner,
Wiki, Discussions, checklist, and every-tab accounting were completed in
the preceding presentation sweep; this change closes the remaining
frontend presentation items above.

## Checks

- `python3 -m pytest tests/test_frontend_issues.py tests/test_lobby_widgets.py tests/test_gui_v14.py -q`
- Headless Chromium before/after: lobby desktop/375/320, table
  desktop/375, empty/error 375, heat map 320/375, keyboard hand 375.
- No `/api/*` change.
