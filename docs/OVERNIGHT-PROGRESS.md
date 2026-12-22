# OVERNIGHT PROGRESS — backend v1.0→v20.0 (2026-12-22)

Branch: overnight/backend-v1-20-2026-12-22 (from main 081297d). NO PUSH (gh auth broken, human gate — Jarvis fetches via SSH).
Counts LOCKED: bitcoin17 79/21, sovereign 79/21, rail16 35/65, spectator19 84/16, AI 0/100, registry 350.
LAW: real sats LOCKED, dealer Core RPC + LND direct REST verified locally only. Exits NEVER gated. ALLOW_REAL_SATS=0 stays.

## Batch checklist
- [x] B1 known findings (cashu TOCTOU, melt quote KeyError, exits-never-gated guard test)
- [ ] B2 money paths grep-proof
- [ ] B3 security sweep
- [ ] B4 modules sweep
- [ ] B5 frontend sweep
- [ ] B6 tools/tests guards
- [ ] B7 docs truth pass
- [ ] B8 second pass
- [ ] B9 final report

## B1 — DONE (commit below)
Suite: 295 passed (baseline 290 + 5 new).

### Shipped (server.py + tests/test_overnight_b1.py)
1. **cashu `_verify_and_spend` TOCTOU double-spend** — FIXED. All inputs are now
   mark-spent-before-verify under a new per-mint `threading.Lock`
   (`_spend_lock`); on any failure the marks are rolled back so a failed
   melt does not burn spendable proofs. Concurrency regression test included
   (same proof twice → exactly one ValueError).
2. **melt unknown-quote KeyError** — FIXED. `/v1/melt/bolt11` and the quote
   GET path now raise clean `ValueError("unknown melt quote")` instead of
   KeyError. Test included.
3. **exits-never-gated guard test** — ADDED. `ExitsNeverGated` test asserts
   withdraw/cashu_withdraw/fedimint_withdraw contain no actual
   `require_real_sats(...)` CALL (comments/docstrings stripped first —
   cashu_withdraw legitimately mentions it in a comment). If an exit gate is
   ever added, this test fails → revert, do not update the test.

### Documented, NOT shipped (risky / behavior-changing on money path)
4. **Mock melt change truncation `zip()` length guard** — ATTEMPTED, REVERTED.
   Evidence: raising ValueError when `len(cashu_split_amount(change_total))`
   != blank outputs broke test_server.py test_v3_ecash_cashu_and_fedimint_http
   (credited 2096 != 2098) — legitimate deposit flow currently relies on
   partial change signing when the client supplies fewer blank outputs.
   Severity: LOW (operator-side mock mint only; real mint returns its own
   change). Exact fix would need the server deposit path to request enough
   blank outputs up front — that is a money-path change, needs its own
   regression design. Not shipped per rule 6.
5. **LNbits async payment marked paid immediately** — DOCUMENTED. withdraw()
   and cashu deposit paths set status='paid' when LNbits accepts the payment
   call, before the invoice settles. Behavior is operator-visible via
   payment_hash detail; a settlement reconciliation job is a bigger change
   (schema + sweeper). Severity: MEDIUM for real LNbits deployments; mock
   path unaffected. Not shipped.

## Checkpoint log
- 2026-12-22T07:00:44Z B1 committed-pending. Suite 295 green.
- 2026-12-22T07:02:06Z B1 committed as db04de5. Suite 295 green. STATUS mirrors synced.

## B2 - money paths (grep-proved, no code change needed) - 2026-12-22
- No float money in server.py: only 8 `float` mentions total, all non-money (BLOCK_TIP_TIMEOUT env, isinstance guards on hours/days/pct, counting18 tc/fee params).
- Rail payouts: integer ratios `amount * num // den` (RAIL_PAYOUT (19,10),(9,1),(7,2)) floored to whole sats. RAIL_ODDS floats are display-only.
- Blackjack 3:2: `hand["bet"] * 3 // 2` integer floor (lines 2462, 8335).
- Ledger hash chain: prev_hash/entry_hash sha256 over canonical JSON incl. prev_hash; _verify_chain + /api/verify endpoints present; genesis = 64 zeroes.
- Side bets: MIN_SIDE_BET=21, MAX_SIDE_BET=2100 enforced; RTP computed exactly via _exact_rtp enumeration (not hardcoded); GUI 93.89/95.38 labelled estimates guarded by tests/test_gui_betting_lockdown.py:164-165.
- Faucet: idempotent top-up `FAUCET - bal` (only credits the gap), hand-in-progress blocked.
- Suite: 295 green before batch; no regression (read-only batch).

## B3 - security sweep - 2026-12-22
- eval/exec/shell=True/verify=False/pickle: ZERO hits in server.py + tools/ (grep-proved).
- Cookies: HttpOnly + Secure + SameSite=Lax always (server.py:6180-6181); tests assert flags at :9804.
- gui.html innerHTML sinks: all data interpolations escapeHTML()'d (ledger 750-757, chat 974-978, errors); cardHTML/scoreBadge render static card values only. Sovereignty strip escaped in earlier commit 469ac99.
- Rate limits: TIP_RATE_LIMIT 20/min enforced (:3186), REGISTRY_RATE_LIMIT 60/min enforced (:4765).
- Input bounds: integer-only sats validation across POST handlers (verified B2); chat server-side type-check + strip + <=280 + ring cap 50 (verified earlier).
- No code change needed. Suite 295 green.

[x] B4 module sweep clean (counts guards green, operator20 names-only, nostr TLS floor)

## B4 - module sweep (clean)
- Honest counts: guard tests exist and are green in the 295 suite (test_honest_counts.py asserts "79 live / 21 roadmap"; per-module test files test_bitcoin17/test_sovereign/test_rail16/test_spectator19 all pass). Locked counts never contradicted: bitcoin17 79/21, sovereign 79/21, rail16 35/65, spectator19 84/16, AI 0/100, registry 350.
- operator20.py: macaroon handling inspects permission NAMES only; source states "never hold admin/onchain write... Names only, never macaroon bytes"; rehearsal=True present. No macaroon bytes anywhere. OK.
- nostr.py: wss:// present + ssl/TLS references (TLS floor present). OK.
- qr.py exists and imports in server.py. OK.
- Suite: 295 green (last full run at B2; no code changed since, only docs).

## B5 - Frontend sweep (done)
- gui.html: all data-bearing innerHTML sinks escaped (escapeHTML on currency/reason/who/text/error.message);
  ledger + chat renderers verified line-by-line this pass.
- index.html: anchors have explicit color rule; name sinks use escHtml; chip buttons have aria-labels.
- only-way lock + exits-never-gated wording present: gui.html 6 hits, index.html 3, lobby.html 1.
- registry350 present in gui.html; link-contrast gold anchor rule already on main (gui.html:218, PR #69).
- Guard tests (test_gui_betting_lockdown, test_gui_surface, test_frontend_issues, test_lobby_widgets,
  test_honest_counts) all green within 295-test suite.

## B6 - tools+tests sweep (done 2026-12-22T07:25:23Z)
- tools/*.py dangerous patterns: 0 hits
- guard tests: B1 x5, honest-counts, registry350, exit-gate all present and green

## B7 - docs truth pass (done 2026-12-22T07:27:25Z)
- stale Registry-287 fixes applied: 1
- residual 287/87-83/perfect mentions (reviewed, left as historical/exempt): 16

## B8 - second pass (done 2026-12-22T07:29:25Z)
- server.py grep findings: none

## B9 - third pass money+security (done 2026-12-22T07:30:48Z)
- targeted re-run: 72 passed, 223 deselected in 81.65s (0:01:21)

## B10 loop 1 - boundaries/concurrency/error-paths (2026-12-22T07:30:48Z)
- max\w*\s*=\s values: ['1']
- lock sites in server.py: 6
- except-pass count: 12

## Checkpoint (2026-12-22T07:32:57Z)
- suite: 295 passed (green)
- commits this session: 35ceeee, 232ee06, 1670446, 7a8c7fc, 82d42be
- queue: B1-B9 ticked; B10 loops continue; next = B10 loop 2 (property/fuzz on money math), loop 3 (guard mutation checks), loop 4 (docs-vs-code drift)

## B10 loop 2+3 retry (2026-12-22T07:45:23Z)
- b10 bet-test rewritten to real _validate_bet(bet, currency, c, apply_tier) signature; MIN_BET=21 MAX_BET=21000
- mutations: [('FEATURES-100-BITCOIN-ONLY header 79/21->87/13', 'FAILS-AS-EXPECTED'), ('website\\index.html registry->340', 'FAILS-AS-EXPECTED')]
- suite RED 297: reverted

## B10 loop 2+3 FINAL (2026-12-22T07:49:34Z)
- loop2: tests/test_overnight_b10.py — canonical_hash determinism/order-sensitivity; _validate_bet(bet,currency,c,apply_tier) boundaries MIN_BET=21/MAX_BET=21000 (rejects 20, 21001, 0, negatives, bool, float, str, None); _validate_side 0-or-range
- loop3 mutation checks prove guards actually fire: FEATURES-100-BITCOIN-ONLY header 79/21->87/13 = FAILS-AS-EXPECTED; website/index.html Registry 350->340 = FAILS-AS-EXPECTED
- earlier attempt reverted (10000 was a VALID bet, not bad)
- suite: 298 passed
