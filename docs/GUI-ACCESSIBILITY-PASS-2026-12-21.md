# GUI Accessibility + Feature-Verification Pass — 2026-12-21

Request (HgX): go through the GUI, make it easier / more accessible / simpler, and make
sure all features and bitcoin-only features are working. Branch:
`gui-accessibility-audit-2026-12-21`. No v20, no mainnet, no seeds/passwords, no secrets.

## 1. Defects found and fixed (gui.html)

| # | Severity | Defect | Evidence | Fix |
|---|----------|--------|----------|-----|
| 1 | HIGH (UI) | Strategy hint called `switchTab("hint")` — a tab that does not exist in the tab map. `switchTab` looped the map, matched nothing, and set every pane `hidden`, blanking the whole sidebar until the user clicked another tab. | gui.html `hint()`; map only has chat/board/count/wallet | Hint now writes into `#strategyOut` in its own always-visible "Strategy hint" panel; no tab switch |
| 2 | MEDIUM (robustness/a11y) | `switchTab` had no guard for unknown names — any future caller typo silently hid all panes (same failure class as #1). | gui.html `switchTab` | Early `if (!map[name]) return;` guard |

Both fixes are copy/behavior-only in the client; no betting math, no server, no gates touched.

## 2. Full test suite

`python -m pytest tests -q` → **278 passed, 0 failed** (Python 3.13.17, this machine).

## 3. Live endpoint smoke test (all GUI-facing features)

Server started locally on 127.0.0.1:2121, play sats only:

| Endpoint | GUI feature | Result |
|----------|-------------|--------|
| POST /api/guest | Guest login (21,000 play sats) | 200 — token + balances {play:21000, real:0} |
| POST /api/faucet | Wallet "Get free play sats" | 200 |
| GET /api/state | Table render | 200 (version 19, release 19.0.0, phase betting→player→done) |
| POST /api/deal {bet:100} | Deal | 200 — phase player |
| POST /api/action {stand} | Stand | 200 — phase done, settled |
| GET /api/strategy?cards=10,9&dealer=6 | Strategy hint panel | 200 — "stand, hard 17+ stands", insurance EV -0.0769 |
| GET /api/count18/heatmap | Count 18 tab | 200 — live, 6 decks, Hi-Lo/KO counts |
| GET /api/leaderboard | Leaderboard tab | 200 |
| GET+POST /api/chat | Chat tab | 200 — message stored, Nostr event id returned |
| GET /api/history | Wallet ledger | 200 — hash-chained entries, exact sats (bet escrow -100 → 30,749) |
| GET /api/health | Status pill | 200 — ok:true, v19 |
| POST /api/withdraw (invalid invoice) | Withdraw form | **400** "LNbits cashier is not configured yet" — correct honest failure, never pretends success |
| GET /api/bitcoin17 | bitcoin-only registry | 200 — 100 features listed |
| GET /api/spectator19 | spectator registry | 200 — 84 live / 16 roadmap |
| GET /api/nostr/challenge | Nostr login | 200 — kind-22242 challenge + instructions |

`GET /api/rail` → 404 is **correct**: `/api/rail` is POST-only (server.py L10699) and the
GUI seat rail is rendered client-side; `GET /api/rail/history` exists separately.

## 4. Real-sats law (unchanged, re-verified)

- Real toggle stays disabled until health proves it; deposits locked with honest copy.
- Withdraw rejects invalid invoices with a truthful 400; exits never gated.
- Ledger is exact integer sats with hash chain (verified in /api/history output).
- No mainnet calls, no keys, no seeds, no funding this pass. LND A/B untouched (HgX-only).

## 5. Known gaps (not fixed this pass — bigger than "small safe defect")

1. **Docs honest-count headers stale** (MEDIUM, docs-only fix): server `/api/bitcoin17`
   self-reports 79 live/21 roadmap but the registry has 87 live/18 rows; spectator doc says
   84/16 vs 89/17 rows; rail doc says 35/65 vs 92/11; sovereign doc says 79/21 vs 82/24.
   Recommend a docs-only PR recounting rows and updating headers + README + website.
2. **README/website version copy drift**: some strings still say registry 340 / health 18;
   server truth is registry 350 / health v19 / release 19.0.0.
3. LND A/B signet drill remains operator-only (issue #14 open).
