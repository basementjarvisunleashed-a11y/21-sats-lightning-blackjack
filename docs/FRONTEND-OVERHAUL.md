# Frontend overhaul - fork / fix readiness

![banner](../assets/banner.svg)

Status: prepared 2026-12-17. This is the contributor front door for a frontend overhaul. It does not announce a rewrite that has shipped: it maps what exists today, the contracts a fork must not break, and the smallest safe slices to fix first.

Start here, then read [CONTRIBUTING.md](../CONTRIBUTING.md), [ARCHITECTURE.md](ARCHITECTURE.md), [API.md](API.md), [DESIGN.md](DESIGN.md), [BRAND.md](BRAND.md) and [ACCESSIBILITY.md](../ACCESSIBILITY.md).

## 1. What the frontend is today

There is no build step and no framework. Python 3.11+ standard library serves plain HTML/CSS/JS, so a fork can run everything with `python3 server.py` and edit a file, reload, and see the change. Keep that property: a proposal that adds a bundler, a CDN dependency, or a hosted font needs its own issue and a fallback that still works offline and self-hosted.

| Surface | Files | Job | Talks to |
|---|---|---|---|
| Table | `index.html` | Seats, cards, bets, actions, counting/prediction panels | `/api/state`, `/api/action`, `/api/claim`, `/api/count18/*` |
| Lobby | `lobby.html` | Table list, presence, heat map, join flow | `/api/lobby`, `/api/presence`, `/api/count18/heatmap` |
| Offline play | `play-offline.html` | Fake-sats play with no node | Local state only; must never imply real sats |
| Pages site | `website/index.html`, `website/play.html`, `website/promo.html`, `website/app.html` | Public lobby, PWA shell, share cards | Static on GitHub Pages; live actions go to the operator node |
| Extension / app shells | `extension/`, `capacitor/` | Browser-extension and mobile wrappers | Same `/api/*` contracts; no forked game logic |
| Art | `assets/banner.svg`, `assets/social-preview.svg`, `website/21-sats-social-preview.png` | Banner, repo social preview, `og:image` | Settings > Social preview plus the Pages-hosted PNG |

Rule: game truth lives on the server. The frontend renders state and sends intents; it never deals, settles, credits, or invents a balance.

## 2. API contracts a fork must keep

Full reference: [API.md](API.md). The contract rules for frontend work:

- **State in, intent out.** Render from `GET /api/state`; send `POST /api/action` with `{action, amount}` and re-render from the response or the next poll. Do not optimistically settle a hand.
- **Money is integer sats.** Balances, bets, escrow and payouts are integer satoshis end to end. Format for display (`21 sats`, `1,000 sats`); never parse a formatted string back into a number, and never use floats for money.
- **Auth is a header, not a cookie jar.** `Authorization: Bearer <session>` from `/api/auth/nostr` or `/api/auth/guest`. A NIP-07 extension signs; the page never sees a private key. Never store an `nsec`, macaroon, seed, or invoice preimage in `localStorage`, logs, screenshots, or issues.
- **Errors are data.** A non-2xx or `{error}` response is shown to the player in plain language and leaves the last good state on screen. No silent retry of a money-moving POST.
- **Polling is the transport today.** State and lobby poll; the heat map refreshes about every 5 seconds. If you propose SSE/WebSockets, keep polling as the fallback and measure before/after.
- **Additive only.** New fields may be added to a response; renaming or removing a field is a breaking change that needs the `api-contract` label, a note in [API.md](API.md), and both sides updated in one PR or behind a version check.
- **Health and version first.** A fork should read `GET /api/health` (`version`, `registry`, `tables`, `live`/`roadmap` counts) and degrade honestly when the node, LND, or relay is down: fake-sats mode labelled as fake, real-sats actions disabled with the reason shown.

Key endpoints: `/api/health`, `/api/state`, `/api/action`, `/api/lobby`, `/api/presence`, `/api/claim`, `/api/deposit/invoice`, `/api/withdraw`, `/api/rail/bet`, `/api/count18/heatmap`, `/api/auth/nostr`, `/api/auth/guest`, `/api/verify/:roundId`.

## 3. Design system

Source of truth: [DESIGN.md](DESIGN.md) and [BRAND.md](BRAND.md). Summary for overhaul work:

- **Palette:** deep blue felt, gold, blueberry/arc accents, Bitcoin orange only where Bitcoin is the subject. No copied casino art, no stock photos, no screenshots of other products; original SVG in `assets/`.
- **Tokens before components.** Colours, spacing, radii, shadows and type sizes should be CSS custom properties with semantic names (`--felt`, `--gold`, `--ink`, `--danger`) defined once per surface and shared by copy until a shared stylesheet is extracted. A good-first slice is extracting those tokens without changing a single rendered colour.
- **Components to standardize:** table seat, card, chip/bet control, balance pill, countdown, heat-map cell, invoice/QR panel, toast/error banner, empty state, and the live-vs-roadmap badge. Each needs default, hover, focus-visible, disabled, loading, and error states.
- **Honest states:** live, roadmap, gated, offline, and fake-sats must look different and say so in words, not colour alone.
- **Accessibility is part of the design:** visible focus, keyboard play for every action, `aria-live` for dealt cards and settlement, contrast checked on felt and gold, `prefers-reduced-motion` honoured, tap targets at least 44px, and layouts that survive 320px wide and 200% zoom.
- **Share art:** `assets/social-preview.svg` is the source; the PNG uploaded in Settings > Social preview and committed at `website/21-sats-social-preview.png` is what scrapers fetch via `og:image`/`twitter:image`. Regenerate all three together or none.

## 4. Fork / fix workflow

1. Fork, then clone your fork. Run `python3 server.py`, open the lobby and a table, and play a fake-sats hand before changing anything.
2. Pick one issue labelled `good first issue` + `frontend`. Comment that you are taking it so two forks do not collide.
3. Branch from `main`: `frontend/<short-name>`. One surface, one behaviour change per PR.
4. Make the smallest change that meets the acceptance criteria. Screenshot before/after at desktop and 375px wide; include both in the PR.
5. Run the tests: `python3 -m pytest tests/ -q` if pytest is available, otherwise the smoke checks in [TESTING.md](TESTING.md) and [QA-CHECKLIST.md](QA-CHECKLIST.md). Note exactly what you ran.
6. Open the PR against `main`, link the issue, and fill in the template: surface, contract impact (none / additive / breaking), accessibility check, screenshots.
7. Expect review on honesty of states (live vs roadmap vs fake) as much as on pixels.

Never commit `.env`, macaroons, TLS certs, wallet files, or a real invoice. Play sats only in screenshots and tests.

## 5. Good-first slices (labelled in Issues)

Small, reviewable, no backend change required:

- Extract design tokens into CSS custom properties on one surface, pixel-identical output.
- Add `aria-live` announcements and focus-visible states to table actions.
- Make the heat-map table scroll safely on narrow screens without hiding columns.
- Add empty / loading / error states to the lobby table list.
- Audit `website/*` meta (`og:image`, `twitter:card`, canonical) and add a checklist note.

Larger overhaul work (shared stylesheet across surfaces, component extraction, SSE transport, PWA offline queue) starts as a Discussion, then an issue with the `frontend` + `design-system` or `api-contract` label before code.

## 6. Backend Bitcoin roadmap continues

Frontend readiness does not pause the backend. The Bitcoin/Lightning/Nostr roadmap continues in parallel and is tracked where it already lives:

- [#14 Sovereign operator](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/issues/14) - Bitcoin Core + LND + Nostr relay operator path, proof cycle before real sats.
- [#13 Rail side](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/issues/13) - rail betting, anti-collusion, replay/verify.
- [FEATURES-100-BITCOIN-ONLY.md](FEATURES-100-BITCOIN-ONLY.md) and [FEATURES-100-SOVEREIGN.md](FEATURES-100-SOVEREIGN.md) - 79 live / 21 roadmap in each hundred; the 21 stay labelled roadmap until shipped and verified.
- [REAL-SATS-RUNBOOK.md](REAL-SATS-RUNBOOK.md) - real sats remain gated until the operator funds LND and passes the proof cycle.

Backend PRs use the `backend` label (plus `lightning`, `nostr`, `self-host`, `provably-fair` as they apply). A backend change that alters a response shape also carries `api-contract` and updates [API.md](API.md) in the same PR.

## 7. Labels

`frontend` - website/lobby/table UI. `backend` - Python server, Bitcoin/Lightning/Nostr. `design-system` - tokens, components, brand art, accessibility patterns. `api-contract` - `/api` shapes the frontend depends on. `good first issue` - scoped, mentored, no secrets or node required. `help wanted` - ready for a fork to pick up.

## 8. Where to talk

- Announcements and overhaul proposals: [Discussions](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/discussions), pinned [#22](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/discussions/22).
- Presentation audit: [#11](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/issues/11).
- Guides: [Wiki](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/wiki), including Frontend Overhaul.
- Security: never a public issue; see [SECURITY.md](../SECURITY.md).

## Completed first slices (2026-12-18)

#26 design tokens, #27 aria-live/focus, #28 heat-map narrow scrolling, and
#29 lobby table states were completed in-house. See
[FRONTEND-FIXES-2026-12-18.md](FRONTEND-FIXES-2026-12-18.md). Larger
overhaul slices still start as Discussions/issues before code.
