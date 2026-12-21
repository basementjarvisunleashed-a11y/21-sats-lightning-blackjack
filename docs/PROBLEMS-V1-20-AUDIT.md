# PROBLEMS V1→V20 AUDIT — 2026-12-21

Scope: every version v1→v20 audited for code defects, GUI buttons/menus, betting math,
honest counts, stale docs, security, real-sats gate, Nostr, counting/Kelly claims,
packaging, handshake, Genesis. Built on `docs/VERSIONS-1-20-MEMORY-ARCHITECTURE.md`
(merged in PR #134/#135, main `b05ea01`).

Rules held throughout: no seeds/passwords, no mainnet, real sats only via dealer Bitcoin
node (Core RPC) + LND (direct REST) locally, exits never gated, no v20 work.

## Fixed in this PR (small, safe, proven)

### 1. MED — cashu withdraw was gated by ALLOW_REAL_SATS (violated "exits never gated")
- **Evidence:** `server.py:5821-5826` (old) — `cashu_withdraw` raised
  `"real-sats table is disabled by the operator (ALLOW_REAL_SATS=0)"`.
  This contradicted the project law (exits never gated) and the `require_real_sats`
  docstring, and was the only withdraw path with such a gate.
- **Fix applied:** gate removed; comment added explaining exits are never gated.
- **Verification:** all four withdraw paths re-checked for `ALLOW_REAL_SATS`/
  `real_allowed` gates: `withdraw` (lnbits, `server.py:5191`) — clean;
  `cashu_withdraw` (`:5821`) — fixed here; `cashu_withdrawal` (`:5886`) — clean;
  `fedimint_withdraw` (`:5987`) — clean. Remaining `require_real_sats` gates apply
  only to bets/tips/deposits/promo funding (`server.py:3914`), which is correct.
- **Tests:** full suite re-run after fix — **286 passed, 0 failed** (108s).

### 2. LOW — VERSIONS.md v11 row stale ("pending push")
- **Evidence:** `docs/VERSIONS.md` v11.0.0 row had commit link "pending push" and no zip.
- **Fix applied:** linked commit `16ba6d9` + zip archive. Verified `16ba6d9` is an
  ancestor of HEAD (`git merge-base --is-ancestor` OK).
- Same stale row in `docs/VERSIONS-1-20-MEMORY-ARCHITECTURE.md` marked fixed.

## Reported only (bigger than a small safe fix)

### 3. MED — honest-count drift between doc headers and registry rows
- **Evidence (re-counted this audit):**
  - `docs/FEATURES-100-BITCOIN-ONLY.md` header says **79 live / 21 roadmap**, but its
    own rows tag **87 live / 18 roadmap**.
  - `docs/FEATURES-100-SOVEREIGN.md` header says **79 live / 21 roadmap**; rows tag
    ~**83 live / 24 roadmap**.
  - `docs/FEATURES-100-RAIL-SIDE.md` rows tag **90 live / 10 roadmap**, while the
    server's honest header and `docs/README.md:100` say **rail 35/65**.
  - `docs/FEATURES-100-SPECTATOR.md` **84/16** — internally consistent. ✔
  - `server.py:9654` hardcodes "79 live / 21 roadmap" for bitcoin17; `:9634` same
    for sovereign; `:309` comment same.
- **Exact fix (docs-only PR):** recount each registry's row tags, rewrite the four
  headers + `server.py` strings + `docs/README.md:100` from the same count in one pass,
  add a test that parses row tags and asserts header == rows. Do not hand-edit numbers
  twice (v16 90/10→35/65 and v17 corrections happened the same way).

### 4. LOW — website registry count stale (340 vs 350)
- **Evidence:** `website/index.html` carries "Registry 340" in 3 places while
  `README.md` says registry 350 and `server.py` `RELEASE_VERSION = "19.0.0"`
  (`server.py:312`). Website also says "health version 19" correctly in those lines.
- **Exact fix:** replace the three "Registry 340" strings with 350 (or the recounted
  number from item 3) in one website-only PR; Genesis publish after merge.

### 5. INFO — LND A/B signet drill remains operator-only
- Issue #14 open. Signet Core SYNCED 336,099/336,099 IBD=false; LND A/B never started
  by local Qwen/Jarvis. Keyboard seed/password step is HgX-only per runbook
  `docs/ISSUE14-SIGNET-DRILL-RUNBOOK.md`. No seeds created, no passwords, no mainnet.

### 6. INFO — no local git tags
- `git tag` empty; releases exist on GitHub only. VERSIONS.md commit links are the
  source of truth (recorded in the memory-architecture doc, gap #2).

## Areas checked clean this audit

- **Betting math:** exact integer sats escrow/settle paths covered by
  `tests/test_gui_betting_lockdown.py` (side-bet bool bug fixed Dec 20); side-bet
  RTP honest labels; ledger hash-chained, integer-only (GUI screenshot ledger shows
  exact ±100/±200/±101 sat entries).
- **GUI buttons/menus:** all 15 GUI endpoints live-tested 200 earlier today; strategy
  hint sidebar-blank bug fixed in PR #116 (merged); `switchTab` guard added there.
- **Counting/prediction:** Count 18 heatmap live; Kelly/EV reported as not validated
  (v18.1 blind test, honest) — no fake-certainty claims found in GUI strings.
- **Real-sats law:** deposits/tips/bets gated behind dealer node check + LND
  (`server.py:3793` `real_allowed`); the one exit-gate violation (item 1) removed.
- **Handshake:** STATUS.json mirror protocol followed (working → ready_for_handover →
  idle), branch+PR only, never direct-push main.
- **Security:** CodeQL/Dependabot clean after #105/#106 merges; no secrets in tree.

## Test + smoke evidence

- Full suite: **286 passed, 0 failed** (`python -m pytest tests -q`, 108.41s).
- Live smoke (earlier pass, play sats only): guest login 21,000 play sats, faucet,
  deal→stand→settle, state, hint, Count 18, leaderboard, chat+Nostr, ledger, health
  v19/19.0.0, bitcoin17 + spectator19 registries — all 200 on 127.0.0.1:2121.
- Withdraw honest-reject: invalid invoice → 400 "LNbits cashier is not configured
  yet" — never fakes success, exit path not gated.