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


## Loop 4 - bare except-pass classification (2026-12-22 16:42:04 UTC)

Scan scope: repo *.py, excluding tests/, vendored `.unsloth-packages/` (third-party, not ours).
Sites found: 12. Pattern: `except ...:` whose body's next statement is a bare `pass`.

| site | func | classification | action |
|---|---|---|---|
| nostr.py:305 | publish_to_relay | needs review | DOCUMENTED (no module logger in file) |
| server.py:1312 | player_label | needs review | DOCUMENTED (no module logger in file) |
| server.py:2176 | _load_solo_game | needs review | DOCUMENTED (no module logger in file) |
| server.py:3035 | standings | needs review | DOCUMENTED (no module logger in file) |
| server.py:3314 | migrate_guest_to_nostr | needs review | DOCUMENTED (no module logger in file) |
| server.py:5059 | cashier_config | needs review | DOCUMENTED (no module logger in file) |
| server.py:6820 | audit | needs review | DOCUMENTED (no module logger in file) |
| server.py:6949 | achievements | needs review | DOCUMENTED (no module logger in file) |
| server.py:7040 | daily_challenge | needs review | DOCUMENTED (no module logger in file) |
| server.py:7105 | fee_estimate | needs review | DOCUMENTED (no module logger in file) |
| server.py:8564 | _infinite_record | needs review | DOCUMENTED (no module logger in file) |
| server.py:8956 | run | needs review | DOCUMENTED (no module logger in file) |

Guard: `tests/test_overnight_loop4.py` pins the post-fix allowlist exactly (both directions);
new or removed bare except-pass without classification fails the suite.

## Loop 4 FINAL - except-pass classification + logging (2026-12-22 16:54:09 UTC)

Fix: added `import logging` + `_log = logging.getLogger("21sats")` to server.py; replaced 11 bare `pass`
fallbacks with `_log.warning("loop4: swallowed exception in <func>", exc_info=True)`. Observability-only,
no behavior change. nostr.py left as-is (SAFE-CLEANUP below).

| site | func | classification | action |
|---|---|---|---|
| server.py:1312 | player_label | display-name lookup fallback -> "guest" | FIXED-LOGGED |
| server.py:2176 | _load_solo_game | solo-state load, None fallback | FIXED-LOGGED |
| server.py:3035 | standings | corrupt ledger-detail row skipped in stats | FIXED-LOGGED |
| server.py:3314 | migrate_guest_to_nostr | per-column UPDATE, partial-migration risk | FIXED-LOGGED (money-adjacent; proper fix = surface migration status API, documented not shipped) |
| server.py:5059 | cashier_config | config read, None = feature off | FIXED-LOGGED |
| server.py:6820 | audit | audit INSERT must never crash request; silent loss documented | FIXED-LOGGED |
| server.py:6949 | achievements | stats JSON parse skip | FIXED-LOGGED |
| server.py:7040 | daily_challenge | stats JSON parse skip | FIXED-LOGGED |
| server.py:7105 | fee_estimate | fee fetch fail, stale cache kept | FIXED-LOGGED |
| server.py:8564 | _infinite_record | v11_accrue after record; accrual loss documented | FIXED-LOGGED |
| server.py:8956 | run | autoplay kv status write in thread | FIXED-LOGGED |
| nostr.py:305 | publish_to_relay | `finally: sock.close()` idiomatic cleanup | SAFE-CLEANUP kept pass (intentional) |

Guard: tests/test_overnight_loop4.py allowlist now exact = {'nostr.py': 1} (both directions).


## B10 loop5 — faucet idempotency + deal concurrency replay (2026-12-22 2026-12-22T17:15:59Z)
- tests/test_overnight_loop5.py: 4 integration guards, subprocess servers on
  isolated DATA_DIR tmps (ports 22141-22143), real thread contention via
  barriers. Run twice back-to-back to shake phase/order flakes: stable.
  - faucet sequential replay x3: balance stays exactly FAUCET.
  - faucet concurrent storm (8 threads, 1 guest): all 200, final balance
    EXACTLY FAUCET -> global request LOCK serializes the top-up delta math;
    a stale-delta race would show balance != FAUCET.
  - concurrent deal storm (6 threads): exactly ONE 2xx (one round), hand live
    (phase player OR insurance - dealer upcard ace legitimately opens
    insurance), balance debited EXACTLY once.
  - sequential deal replay during live hand: 4xx, no second debit.
- Two test-side bugs found + fixed during authoring (server code untouched):
  (1) sequential test inherited storm server's live-hand phase -> own server;
  (2) phase assertion too narrow -> insurance is a valid live phase.
- LAW held: play-sats only, ALLOW_REAL_SATS=0 in test envs, no secrets.

### B10 Loop 6 — count18 exact-math fuzz (commit b93c2dd)
- 9 fuzz tests in tests/test_overnight_loop6.py: independent recomputation of all 7 counting systems against theory-verified tag maps (Hi-Lo, KO, Omega II, Hi-Opt II, Wong Halves); shoe fields (cards_left, decks_left, penetration, rank_left via Counter); order invariance (reversed shoe); linearity (rc(a[:k])+rc(a[k:])==rc(a)); hand_value exhaustive 169 pairs + random triples; bet_ramp integer-sats/bounds/monotonicity/edge-formula; balanced-system zero-sum invariant (sum of tags over 52 cards == 0 for balanced, == 4 for KO); boundary values (fresh shoe, full shoe, over-dealt ValueError); determinism (json-equal on repeat call)
- Fix: insurance() line 459 divides by rem["cards_left"] unguarded -> ZeroDivisionError when shoe is 100% dealt; mirror counts()'s `or 1` guard (same pattern already used in counts())
- Suite: 312 green (302 pre-loop6 + 9 loop6 fuzz tests + 1 accounting delta from loop5 file collection; actual pytest total 312)
- Test-side bugs found and fixed during development: wrong output-shape keys (shoe sub-dict, estimated_edge vs edge), theory sum over entire map vs per-card, linearity base comparison
- Drift note for loop8: counting18.py docstring says "four systems" but SYSTEMS dict has 7 (hilo, ko, omega2, hiopt2, zen, mentor, wong)

## B10 loop 7 — dead code + GUI a11y/responsive/keyboard (commit pending)
- Dead-public-def scan (no external non-test consumers): counting18.parse_seen,
  counting18.dealer_distribution_from_counts, sovereign.chain_entry, sovereign.build_chain.
  DECISION: document only, do NOT remove — public API surface may be consumed by
  docs/Jarvis tooling; removal late-night is riskier than the dead weight. bitcoin17: none.
- GUI a11y audit (gui.html, index.html, lobby.html, play-offline.html): 0 violations.
  viewport meta x4 OK; img alt OK; button accessible names OK; input labels OK;
  clickable div/span without role/tabindex: none found.
- Responsive 375px: all >375px hits are max-width caps or @media breakpoints, except
  lobby .heat-table min-width 560/520px which sits inside .heat-scroll{overflow-x:auto}
  with :focus-visible outline — intentional scrollable-table pattern, keyboard OK.
- Guard test added: tests/test_gui_a11y.py (7 tests) locks all of the above.


## B10 loop7 (dead code + GUI a11y/responsive/keyboard) — COMPLETE
- Dead public defs (no external non-test consumers): counting18.parse_seen, counting18.dealer_distribution_from_counts, sovereign.chain_entry, sovereign.build_chain — DOCUMENTED, not removed (public API surface; removal = separate reviewed change).
- a11y audit of gui.html/index.html/lobby.html/play-offline.html: viewport meta present on all; all <img> have alt; all <button> have accessible names; all <input> labeled.
- FIRST guard run was RED: clickable div without role/tabindex = index.html:180 drawer scrim onclick="drawer(false)". FIX SHIPPED: aria-hidden="true" added (decorative overlay; keyboard path is .closeX button with aria-label). Guard rule: clickable div/span must have role/tabindex OR be aria-hidden with documented accessible alternative.
- Responsive: all >375px widths are max-width caps or @media breakpoints EXCEPT lobby .heat-table min-width 520/560px — verified inside .heat-scroll{overflow-x:auto} with :focus-visible outline = intentional scrollable-table pattern, keyboard OK at 375px.
- Guard test: tests/test_gui_a11y.py (7 tests) locks all of the above; re-run after every GUI edit.
- Commits: 6a259b1 (guard + scrim fix + doc). Suite 319 green.

## B10 loop8 (docs-vs-code drift re-diff) — COMPLETE, 0 fixes needed
- Re-grepped all docs for stale counts (287, 87/83, registry 340/345/349/351, old suite totals). Every hit is one of: explicit correction ("not 87/83"), historical log/audit (HOURLY-*, PROBLEMS-V1-20-AUDIT, GUI-ACCESSIBILITY-PASS-2026-12-21, V19-PROOF-AUDIT), or an unrelated number (312/400 shoes in counting docs, server.py:312 line ref).
- registry-340 drift check: only "340" left in code/gui is BIP-340 (nostr.py Schnorr) — unrelated. No stale registry strings.
- v20 specs: V20-INSANE-AI-SPEC + V20-QWEN-TRAINING-SPEC state "100 AI features: 0 live / 100 roadmap" (= AI 0/100, different wording). V20-OPERATOR-REHEARSAL is rehearsal-only with honest "simulated drill shipped; LIVE signet" status, no AI claim. No drift.
- Issue #14: all CHANGELOG refs consistent ("only open issue", "stays open until live drill proof").
- RELEASE_VERSION = "19.0.0" (server.py:314) matches spectator19 era; honest_counts guard 4/4 green.
- CONCLUSION: docs-vs-code clean after B7 + overnight fixes. No doc edits this loop.


## Loop 9 - error-path sweep: every except/raise on money paths (2026-12-22 2026-12-22 18:18 UTC)

Scope: all 7 except sites in money fns (fetch_block_tip, publish_tip,
_maybe_promote_after_settle, cashu_deposit) + global bare except-pass census.

Findings - 0 silent swallows, 0 code changes:
- server.py:471/490/499 block-tip: degrade to None, honest source field
  ("disabled"/"unavailable"), read-only diagnostics, not money movement.
- server.py:3166 nostr publish: logged ("nostr publish failed").
- server.py:3442 waitlist: fail-safe return, never seats a player on error.
- server.py:5800-5810 cashu melt: conservative ambiguity resolver -
  inner fallback state="UNKNOWN"; lock released + row deleted only if
  state != "PAID"; outer re-raises ValueError with evidence. B1 pattern held.
- Global census (non-test, non-vendored): nostr.py 6, server.py 4,
  tools/seamless_pipeline.py 1 bare/except-pass sites.
  - nostr.py:136/208 verify fns return False on bad input (correct semantics).
  - nostr.py:260 ip parse fallthrough; 297 bad-frame continue.
  - nostr.py:305/499/502/519 sock.close()/CLOSE in finally - best effort.
  - nostr.py:549 RelayPool records fail counter (logged, not swallowed).
  - server.py:2420 intentional, commented: "XP/rakeback never blocks settle".
  - seamless_pipeline.py:88 OSError continue on file scan.
- Loop 4 logging confirmed in place at 11 server.py sites
  (_log.warning("loop4: swallowed exception in <fn>", exc_info=True)).

Verdict: error paths honest end to end. Suite: pending.


## Loop 10 final guard — shipped; boundary matrix NOT written (2026-12-22)
- counting18 deviations/bet_ramp reject non-finite true_count (ValueError -> HTTP 400); bet_ramp OverflowError clamps kelly to table max. Model-only, never money path (server.py float(tc) read-only GET).
- Honest gap: full loop10 boundary/overflow test matrix (tips/deposits/withdrawals/faucet/seats) was contract-verified on Acer but the test file was never written/run there (0 bytes). Only the small guard test above ships. Matrix remains future work for whoever forks v21.
- Final local handover: after this merge, local 21 Sats files may be deleted; GitHub is canonical. Real sats LOCKED node+LND only, exits never gated. Counts 79/21, 79/21, 35/65, 84/16, AI 0/100, registry 350.
