
## 2026-12-21 — Sovereignty wiring gaps 1-4 (PR #151 merged b30b46c)
- Acer 46aa659+080d868 recreated: API endpoints, PLATFORM registry350, gui strip, guard. Counts 79/21.
# Changelog

## Loop 10 final guard (2026-12-22)
- counting18 non-finite/overflow guard + test; boundary matrix documented not written. Counts locked, real sats LOCKED, exits never gated.

## Overnight loops 4-9 — PR #157 merged (2026-12-22)
- PR #157 merged 49b7a39: Acer aa2f832, loop4 logger, loop5 replay guards, loop6 count18 fuzz + insurance guard, loop7 a11y, loop8/9 clean, 319 passed verified. Counts 79/21, 79/21, 35/65, 84/16, AI 0/100, registry 350. Real sats LOCKED node+LND only, exits never gated.

## Overnight backend sweep — PR #154 merged (2026-12-22)
- PR #154 merged 6f5657c: Acer 469ac99..3b47fd8, cashu TOCTOU fix, gui escaping, B10 tests, 298 passed verified. Counts 79/21, 79/21, 35/65, 84/16, AI 0/100, registry 350. Real sats LOCKED node+LND only, exits never gated.

## Amp 100/100/100 complete — PR #148 merged (2026-12-21)
- PR #148 merged 873ad88: docs/FEATURES-100-AI.md, 100 AI
  features 0 live / 100 roadmap (v20 spec only, audit gate first),
  CI drift guard test_ai_doc_matches_v20_spec, README/docs/website
  wiring (#v20-ai-100), 289/289 tests local.
- Honest counts corrected: bitcoin-only 79 live / 21 roadmap,
  sovereign 79 live / 21 roadmap (not 87/83 — PR #141 recount
  against code is truth), rail 35/65, spectator 84/16, AI 0/100.
- Sandbox-root STATUS mirror lagged final idle write (repo copy
  correct); one-line re-mirror next Qwen pass.
- Real sats LOCKED node+LND only, exits never gated.

## Unsloth triple-check — every pass accounted (2026-12-21)
- Triple-checked GitHub main 13365a8: no open PRs, Issue #14 only.
  Every local-Qwen/Unsloth pass tabled merged/superseded in
  docs/UNSLOTH-TRIPLE-CHECK-2026-12-21.md; handshake re-verified.
- Fixed stale README head/badge/ship chain, website Dependabot
  pending copy. Amp 100/100/100 honestly NOT merged (uncommitted
  on Acer, no PR); STATUS idle flip pending Qwen checkpoint.
- Real sats LOCKED node+LND only, exits never gated.

## Coverage + honest-count publish — PR #140 + #141 merged (2026-12-21)
- PR #140 local Qwen/Unsloth coverage audit merged 7c7a6d9,
  checks 10/10: every local-Qwen pass covered on GitHub + website.
- PR #141 honest-count recount merged 53c2864, checks 10/10:
  bitcoin17 79/21, sovereign 79/21, rail16 35/65, spectator19
  84/16; website Registry 350; row-vs-header guard test.
- Real sats LOCKED node+LND only, exits never gated.

## Local Qwen / Unsloth coverage audit (2026-12-21)
- Audited every local-Qwen pass (GUI #49, Wallet #53, handshake #56,
  STATUS #58/#60, full-house #62, contrast #69, betting #71, mirror
  #73, polish/Genesis #78, signet #84/#87/#91/#95, seamless #98,
  idle ack #101, handshake v2/heavy docs #110/#114, GUI a11y #116,
  idle sync #131, versions memory #134, problems audit #137)
  against README ship chain, docs index, DISCUSSIONS seed, website.
- Website already covered all; fixed stale README status table
  (2026-12-21, 286 tests, main 5da9570), DISCUSSIONS seed + date,
  docs index rows, website coverage section.
- Real sats LOCKED node+LND only, exits never gated.

## Honest-count recount — problems audit leftovers fixed (2026-12-21)
- Recounted all four 100-feature sets against code: bitcoin17
  79 live / 21 roadmap, sovereign 79/21, rail16 35/65,
  spectator19 84/16. Doc rows regenerated to match module
  FEATURES (rail doc was 90/10, bitcoin-only doc 85/15;
  sovereign doc duplicated sov17, missing sov19 — fixed).
- Website current-state Registry 340 -> 350 (historical
  problems-audit mention kept). Spectator doc registry 350.
- New tests/test_honest_counts.py: doc rows == module rows ==
  header for all four sets, website registry guard.
- Real sats LOCKED node+LND only, exits never gated.

## Problems v1-20 audit — PR #137 merged (2026-12-21)
- Local Qwen audited every version v1 to v20 against actual code:
  docs/PROBLEMS-V1-20-AUDIT.md (severity + evidence + exact fix).
- Fixed: MED cashu withdraw was gated by ALLOW_REAL_SATS,
  violating exits-never-gated; gate removed, all 4 withdraw paths
  re-verified clean, remaining gates only bets/tips/deposits.
  LOW VERSIONS.md v11 stale row fixed (commit 16ba6d9 linked).
- Reported only: MED honest-count drift (bitcoin17/sovereign/rail
  headers vs rows; fix = docs-only recount PR + row-vs-header
  test), LOW website Registry 340 x3 vs README 350, INFO Issue
  #14 signet drill operator-only, INFO no local git tags.
- Full suite 286 passed, 0 failed. PR #137 merged 19a03e9,
  checks 14/14 green.
- Real sats LOCKED node+LND only, exits never gated.

## Versions 1-20 memory + architecture — PR #134 merged (2026-12-21)
- Local Qwen went back through every version v1 to v20 and built
  its durable memory + platform architecture map:
  docs/VERSIONS-1-20-MEMORY-ARCHITECTURE.md (per-version shipped/
  honest live-roadmap counts/proof/corrections/supersession;
  frontend/server/modules/money/handshake/Genesis/v20 spec).
- Honest counts held: v16 rail 35/65 (audit-corrected from 90/10),
  v15/v17 79/21, v19 spectator 84/16 prerelease, v20 0 live /
  100 roadmap spec only, audit gate + Issue #14 first.
- PR #134 merged 348f0b5, checks 10/10 green. Docs only, no code
  changes. Next paste: find all problems v1 to v20.
- Real sats LOCKED node+LND only, exits never gated.

## STATUS idle sync — PR #131 merged (2026-12-21)
- Local Qwen (Unsloth) synced main through 7825de2 (PR #130),
  read the morning docs (seamless handshake v2, v20 INSANE,
  Qwen training, Qwen9B counting), and confirmed nothing new
  to push: stale fix/link-contrast-gui not pushed, contrast
  fix already on main via #116.
- STATUS.json -> idle, honest UTC 2026-12-21T18:30:36Z,
  mirrored identical sandbox root + repo copy.
- PR #131 merged 66f13e8, checks 10/10 green. No pass
  running; awaiting HgX/Jarvis paste. LND A/B operator-only,
  Issue #14 open. Real sats LOCKED node+LND only, exits
  never gated.

## Qwen4 9B counting-engine runtime — future plan documented (2026-12-21)
- HgX direction: later build a smaller Qwen4 ~9B model into the
  platform/game as the card-counting engine's local runtime.
- New docs/QWEN9B-COUNTING-ENGINE.md: ROADMAP, not live. No model
  bundled, downloaded, or called today; no weights in repo.
- Exact math stays exact (counting18.py); model narrates/coaches
  over engine payloads only, numeric validator, exact-panel
  fallback. Local-only, loopback, operator-supplied hash-pinned
  weights, optional/off by default, no secrets in prompts, no
  training on player data.
- Privacy, performance targets to prove on dealer hardware,
  fallback ladder, six proof gates before anything is called live.
- README roadmap note, docs index, website #qwen9b-counting-engine,
  DISCUSSIONS seed. Docs only; no code/registry/version change.
- Real sats LOCKED node+LND only, exits never gated.

## v20 Qwen training spec — train on your node + LND + gameplay (2026-12-21)
- HgX order: v20 must start training — features to train your local
  Qwen when you run a node + Lightning and play for real sats.
- docs/V20-QWEN-TRAINING-SPEC.md: opt-in per-category consent
  (off by default, revocable, deletion real), local-only capture/
  dataset/LoRA fine-tune of packaged Qwen4 9B, NEVER seeds/
  passwords/macaroons/keys in any dataset (redaction fail-closed),
  other players never training data without their own opt-in,
  eval/backtest gate (holdout shoes, zero contradiction tolerance,
  calibration, safety), data export with consent manifest + hashes,
  responsible-play guardrails. SPEC ONLY, 0 live / roadmap; audit
  gate + Issue #14 first. Docs only; real sats LOCKED node+LND only.

## Publish — PR #114 / #115 / #116 (2026-12-21)
- #114 handshake v2 heavy docs merged 9bbdbf4, published in-repo #118.
- #115 Qwen4 9B counting-engine roadmap reconciled as #119, then
  re-reconciled onto main after #117/#118/#116; roadmap, not live.
- #116 GUI strategy-hint blanking-sidebar fix + switchTab guard +
  verification evidence merged 435a689, checks 10/10.
- Real sats LOCKED node+LND only, exits never gated.

## v20 INSANE spec — packaged Qwen4 9B + 100 AI features (2026-12-21)
- HgX order: v20 = entire build packaged with small Qwen4 9B local,
  future model orchestration, 100 AI features. SPEC ONLY, not built;
  full-audit gate first, Issue #14 open.
- docs/V20-INSANE-AI-SPEC.md: sidecar architecture, counting runtime
  (exact math first, model explains), fallback, orchestration API,
  exe/docker/app packaging, privacy/no-cloud, responsible play,
  100 AI features honest 0 live / 100 roadmap.
- README + website #v20-insane + DISCUSSIONS seed. Docs only; no
  code/registry/version change. Real sats LOCKED node+LND only.

## Seamless handshake v2 — heavily documented everywhere (2026-12-21)
- PR #114 merged 9bbdbf4, checks 10/10.
- HgX order: handshake heavily documented in GitHub, website, build.
- docs/SEAMLESS-PIPELINE.md: full v2 reference — failures it was
  bought with, architecture/roles, STATUS contract, decision table,
  CLI reference, publish checklist, failure modes/recovery, security
  invariants, proof history (#56/#58/#98/#100/#110/#112), operator
  runbook standing paste.
- README: dedicated handshake v2 section; UNSLOTH-GUI-HANDSHAKE and
  UNSLOTH-STATUS-SYNC heavy addenda; docs index rows updated;
  muse-instructions + MUSE-HANDOVER v2 blocks; website
  #seamless-handshake-v2 expanded (mirror/stale/plan/gates/limits).
- Docs only; no code, registry, or version change. Real sats LOCKED
  node+LND only, exits never gated.

## Seamless handshake v2 — PR #110 merged (2026-12-21)
- HgX order: seamless Jarvis-Unsloth handshake, never intervene
  except approval cards/seeds. Merged beb59b9, checks 10/10.
- tools/seamless_pipeline.py v2: STATUS mirror check (sandbox root
  + repo copy identical, newest wins, future timestamps flagged),
  stale detection (working >2h / ready >12h = STALE, idle never),
  auto-handshake plan for green/conflicting/failing/pending PRs.
- Only human gates: GitHub approval card, seeds/passwords,
  blocked/mainnet/funding. Tests 261/261 (+8).
- Limits: tool read-only/plans, poll executes, approval card is a
  platform gate; cannot checkpoint for Qwen or wake the Acer.
- Real sats LOCKED node+LND only, exits never gated.

## Dependabot CI bumps — #105/#106 merged, #107/#108 owner-merge pending (2026-12-21)
- PR #105 docker/build-push-action 6→7 merged 250854a and
  PR #106 actions/upload-pages-artifact 3→5 merged e338c33;
  all checks success (CodeQL neutral) before merging.
- PR #107 docker/setup-buildx-action 3→4 and PR #108
  actions/deploy-pages 4→5 are green/clean but remain open:
  GitHub refused the App merge with 403 (no `workflows`
  permission to update workflow files). Owner merge in the
  GitHub UI is required; not claimed merged.
- Real sats LOCKED: only dealer Bitcoin node (Core RPC verified)
  + LND (direct REST verified) locally, exits never gated.

## STATUS idle ack — PR #101 merged, reconciles #96 (2026-12-20)
- PR #96 (local Qwen standing-sync STATUS idle ack) was dirty/
  conflicted vs current main after PR #95/#98/#100 moved
  STATUS.json. Reconciled onto main 07c86a0 as PR #101, checks
  10/10, merged 9377463; PR #96 closed superseded, no content lost.
- STATUS.json -> idle, preserving signet handover evidence/gaps:
  Core SYNCED 336,099/336,099 IBD=false, LND A/B operator-only
  not started, Issue #14 open. No seeds/passwords, no mainnet.
- Real sats LOCKED: only dealer Bitcoin node (Core RPC verified)
  + LND (direct REST verified) locally, exits never gated.

## Seamless pipeline — laptop/GitHub/website/Genesis one loop (2026-12-20)
- HgX order 20:49 ET: make everything more seamless between laptop,
  GitHub, website, and the overall build; Jarvis on top of every
  local update. 15-minute STATUS/PR poll authorized and running
  (silent on NO-CHANGE/WATCH/idle).
- New `tools/seamless_pipeline.py`: one read-only check covering
  laptop STATUS decision (reuses unsloth_status), website Pages
  anchor + only-way law + footer, Genesis gui hash vs repo
  (CRLF-normalized), narrow fail-closed secret scan, ordered next
  actions; `checklist` generates the Discussions/Wiki/board/Pages
  publish checklist. Exit codes match the status-sync contract.
- New `docs/SEAMLESS-PIPELINE.md`: the one map, roles (Qwen builds,
  Jarvis publishes, HgX approves), conflict/reconcile rule from
  PR #90/#93, single sources of truth, honest limits.
- Website section #seamless-pipeline; pointers in README, docs
  index, muse-instructions, MUSE-HANDOVER, handshake/status docs.
- Tests: tests/test_seamless_pipeline.py. Real sats unchanged and
  LOCKED: only way is dealer Bitcoin node (Core RPC verified) +
  LND (direct REST verified) locally, absolutely no exceptions;
  exits never gated.

## HgX keyboard handover — PR #95 merged (2026-12-20)
- PR #95 merged 8cefe75, checks 10/10 green: HgX keyboard
  handover, evidence doc sections 8-9. Exact LND A/B start
  commands, lncli create (seed/password typed by HgX at the
  prompt only, paper labelled signet drill test coins),
  getinfo chain=signet + synced_to_chain checks, tb1 deposit
  and lnbtbc invoice prefix gates, faucet plan target
  >=300,000 sats to node A, txid+amount recorded on Issue #14,
  never substitute mainnet/testnet3/Mutinynet.
- PR #93 (same evidence, checks 7/7 green) could not merge:
  mergeable_state dirty, branch predated PR #91/#92 touching
  the same doc/STATUS. Evidence reconciled onto main 02871d1
  in PR #95 (stale STATUS gaps corrected); PR #93 closed
  superseded with explanation.
- Gate re-verified ~01:35Z: Core synced 336,099/336,099
  IBD=false, no LND running, ports free. Jarvis started
  nothing, created no seeds/passwords, no faucet request,
  no mainnet, no funding. Keyboard is HgX's; Issue #14 stays
  open until live drill proof.
- Real sats unchanged and LOCKED: only way is dealer Bitcoin
  node (Core RPC verified) + LND (direct REST verified)
  locally, absolutely no exceptions; exits never gated.

## Signet Core SYNCED — PR #91 merged (2026-12-20)
- PR #91 merged d70cd3f, checks 10/10 green: signet Phase 2
  completion. Core signet IBD COMPLETE @ 2026-12-21T01:25:20Z —
  blocks == headers == 336,099, initialblockdownload=false,
  verificationprogress=1.0, uptime 2h27m, 10/10 onion peers via
  Tor. Watch log 97.68% @01:10:39Z -> 100% @01:25:20Z in
  docs/SIGNET-PHASE2-WATCH-2026-12-21.md sections 5-7.
- PR #90 (same evidence, checks green) could not merge: its branch
  predated PR #87/#88 touching the same doc/STATUS, mergeable_state
  dirty, update-branch merge conflict. Evidence reconciled onto
  main 4c58c1e in PR #91 (stale header verdict/gaps corrected);
  PR #90 closed superseded with explanation.
- LND A/B pre-flight verified, NOT started: lnd/lncli v0.21.8-beta,
  lnd-a/lnd-b configs staged (RPC 10010/10011, REST 8081/8082,
  P2P 9736/9737, ZMQ 38336/38337, cookie-path ref only), ports
  free. Operator action: watch doc section 4 start + lncli create,
  seed/password typed by HgX at the prompt only.
- STATUS ready_for_handover, validated. No mainnet, no secrets,
  no funding. Issue #14 stays open until live drill proof.
- Real sats unchanged and LOCKED: only way is dealer Bitcoin node
  (Core RPC verified) + LND (direct REST verified) locally,
  absolutely no exceptions; exits never gated.

## Signet Phase 2 watch — PR #87 merged (2026-12-20)
- PR #87 merged cb4892e, checks 10/10 green: Pass 4 Phase 2 watch
  fetched read-only from the Acer Unsloth sandbox, SHA-256 verified
  identical (doc c7cbd9a5, STATUS a8c66bd1; STATUS validates OK,
  state blocked). docs/SIGNET-PHASE2-WATCH-2026-12-21.md.
- Verdict NOT synced: Core signet IBD 219,030/336,092 blocks
  (19.0%) @ 2026-12-21T00:11:11Z, ~3,288 blocks/min measured,
  ETA ~00:47 UTC +/-10. (PR #84's ~79% was header pre-sync;
  block download is the gate that matters.)
- Deviation 2 CLOSED: the 38334 listener is Core's own onion bind
  port (P2P 38333+1, listenonion=1), same drill bitcoind PID;
  no orphan process. 10/10 peers onion via Tor SOCKS 9050.
- LND A/B start + wallet-create commands prepared for the operator
  only (watch doc section 4); no seeds/passwords created, no
  mainnet, no secrets, no funding. Issue #14 stays open until
  IBD=false, blocks==headers, and live drill evidence lands.
- Real sats unchanged and LOCKED: only way is dealer Bitcoin node
  (Core RPC verified) + LND (direct REST verified) locally,
  absolutely no exceptions; exits never gated.

## Signet drill readiness — PR #84 merged (2026-12-20)
- PR #84 merged 331f88a, checks 10/10 green: Pass 4 live signet
  drill readiness on the Acer. Tor SOCKS 9050 up; binaries present
  all along (Bitcoin Core v31.0.0, LND/lncli 0.21.8-beta; the
  earlier "missing" blocker was a sandbox/PATH miss).
- Signet Core RUNNING Tor-only: chain signet, RPC 38332,
  P2P 38333, 10 peers all via Tor proxy, header pre-sync
  ~79% (266k/~336k at 23:06:57Z), IBD in progress. LND a/b/c
  not started; ports free; configs staged, no secrets.
- Runbook defects fixed in this publish update: listen=1 required
  with onlynet=onion; ZMQ 38334/38335 -> 38336/38337 (38334 =
  signet onion bind), resolving deviation 1 from PR #84.
  Deviation 2 remains: verify the orphan 127.0.0.1:38334 listener
  before Phase 2.
- No funding this pass. Issue #14 stays open until IBD completes
  and live drill evidence lands. Real sats LOCKED, exits never gated.

## STATUS idle — Pass 5 complete (2026-12-20)
- PR #81 merged 3075c9f, checks 10/10 green: STATUS.json
  ready_for_handover -> idle after Pass 5 frontend polish
  (PR #78 merged ca448d3, suite 269 passed on the Acer).
- Honest gates carried in STATUS: Pass 3 Genesis stack DOWN
  (Docker/Tor down, onion unreachable, table proven natively);
  Pass 4 signet preflight only, NO live drill, Issue #14 open.
- Real sats unchanged and LOCKED: only way is dealer Bitcoin node
  (Core RPC verified) + LND (direct REST verified) locally,
  absolutely no exceptions; exits never gated.

## Frontend polish + Genesis proof + signet preflight (2026-12-20)
- Passes 3-5 of the local-Qwen queue, PR #78 merged ca448d3,
  checks 10/10 green. Deal dead-end fixed: gui.html betting now
  includes phase=done (server /api/deal clears finished tables).
- Evidence: Playwright sides-on escrow 142 exact, deal/settle,
  delta/session, keyboard tablist, 0 overflow 1440/375, contrast
  ink 14.14:1 / gold 8.16:1 / ink-dim 7.28:1 on panel, suite 269
  passed on the Acer (pytest count). Screenshots + evidence.json
  in docs/assets/; docs/PATH-5-FRONTEND-POLISH.md.
- Pass 3 Genesis proof (docs/GENESIS-PROOF-2026-12-20.md): table
  live natively, health/history/wallet verified; onion PENDING
  Tor down, Docker down, Genesis badge pending - not faked.
- Pass 4 signet preflight (docs/SIGNET-DRILL-PREFLIGHT-2026-12-20.md):
  configs staged, NO live drill; blockers Tor + binaries missing.
  Issue #14 stays open. No mainnet.
- Real sats unchanged and LOCKED: only way is dealer Bitcoin node
  (Core RPC verified) + LND (direct REST verified) locally,
  absolutely no exceptions; exits never gated.

## Mirror cleanup — single source of truth for gui.html (2026-12-20)
- Pass 2 of the local-Qwen queue: stale sandbox mirror
  `21-sats-gui/gui.html` (44,775 B, 2026-12-19, pre-PR #69/#71)
  deleted on the Acer; repo `gui.html` is the single source of
  truth. Handshake + status-sync docs updated so Jarvis fetches
  only the repo copy. Historical CHANGELOG mirror line kept.
- PR #73 merged 5795a08, checks 10/10 green (tests 3.12/3.15,
  docker smoke, CodeQL, Analyze). Docs-only; no code change.
- Real sats unchanged and LOCKED: only way is dealer Bitcoin node
  (Core RPC verified) + LND (direct REST verified) locally,
  absolutely no exceptions; exits never gated.

## Betting lockdown — side-bet bool bug fixed, exact escrow/RTP (2026-12-20)
- Local Qwen4-35B-A3B in Unsloth audited every betting feature.
  Critical find: gui.html sent side_pairs/side_21_3 as JSON booleans;
  server _validate_side rejects all bools, so deals with side toggles
  failed. Now integer stakes 21-2,100 via sideStake(); bet clamped
  to table tier 21-21,000; exact escrow preview (bet + sides) with
  3:2 floored wording (server profit = bet*3//2); side-bet paytables
  in toggle titles; exact 6-deck RTP labelled Perfect Pairs 93.89%,
  21+3 95.38% (enumeration over server payout functions, MC-checked);
  demo side-bet settlement parity (25/12/6, 100/40/30/10/5 floored);
  balance delta flash; guest session summary.
- Live HTTP proof on Acer (server :2121): deal sides ON 200, escrow
  ledger -100/-21/-21 = 142 exact hash-chained, bool/2101/bet-5 all
  400 honest, withdrawals not gated, real_sats_allowed:false.
  Playwright: gui loads zero console errors, preview renders; browser
  deal screenshots NOT captured (live table phase done) - honest gap.
- Fetched read-only from Acer sandbox (gui.html 59,121 B sha256
  df9f3bae..., tests 9,515 B), Jarvis integration fix chip/toggle
  escrowPreview() immediate. tests/test_gui_betting_lockdown.py
  24/24; full suite 244/244 locally.
- Real sats unchanged and LOCKED: only way is dealer Bitcoin node
  (Core RPC verified) + LND (direct REST verified) locally,
  absolutely no exceptions; exits never gated.

## GUI link contrast fix — live-rendering proof (2026-12-20)
- Local Qwen4-35B-A3B in Unsloth proved /gui in real Chromium
  (Playwright, live server :2121): desktop + 375px no overflow, tabs
  clean, 23-button sweep (disabled = betting phase, not dead), live
  HTTP sweep clean, /api/health dealer_node pass:false /
  real_sats_allowed:false. One genuine failure: "Full
  responsible-play policy" link 1.5:1 — gui.html had no global anchor
  rule, browser default on dark felt.
- Fix fetched read-only from Acer sandbox (gui.html 53,845 B,
  sha256 af384df7..., CRLF-normalized diff vs main = exactly 4 lines):
  `a{color:var(--gold)}` + `a:hover{color:var(--ink)}`. Gold #e8b33c
  computes 5.97-9.14:1 on felt/panel backgrounds (AA), hover ink
  10.33-15.84:1. Regression test added. Honest gaps from the pass:
  post-fix in-browser re-measurement and full local suite were not
  run by the local LLM (tool budget); Jarvis verified diff/contrast/
  secret scan and CI runs the suite on the PR.
- Real sats unchanged and LOCKED: only way is dealer Bitcoin node
  (Core RPC verified) + LND (direct REST verified) locally,
  absolutely no exceptions; exits never gated.

## Epic update — local Qwen4/Unsloth buildout + Dec 20 status (2026-12-20)
- Front door rebuilt to current truth: v19.0.0-beta Spectator Rail
  current, v18.0.0 latest final, registry 350, health v19, tests
  219/219 (PR #62), CodeQL 0 open / 16 closed, main head 1f93c63
  (PR #65), Issue #14 the sole open issue (signet drill runbook merged
  via #63/#65, live drill NOT run).
- Local buildout made prominent everywhere: Qwen4-35B-A3B-GGUF in
  Unsloth Studio (project "21 Sats (frontend)") builds the frontend
  locally 24/7; Jarvis handshake fetches read-only, hash-verifies vs
  main (never merge if not newer), fixes/integrates, tests, ships via
  branch + PR + green checks only, publishes website/GitHub/
  Discussions/Wiki/board, deploys Genesis, reports proof + gaps.
  STATUS.json states working/ready_for_handover/blocked/idle govern
  sync; automation never merges unattended. Last verified local state
  idle after the full-house audit handover — no further GUI pass is
  claimed done or deployed without ready_for_handover + hash proof.
- Honest counts restated in README + website: spectator 84/16,
  rail-side 35/65, sovereign 79/21, Bitcoin-only 79/21. Stale website
  registry/test figures (340, 203) corrected to 350 / 219 in current
  sections; historical version sections keep their era figures.
- Real sats unchanged and LOCKED: only way is dealer Bitcoin node
  (Core RPC verified) + LND (direct REST verified) locally, absolutely
  no exceptions; deposits locked until LND funded (30k on-chain,
  0 channels) + inbound + 2,100-sat proof; exits never gated.
- Gaps named: Genesis live /gui unverified while stack down, binaries
  unsigned, physical tap-through owed, protect-main sudo pending,
  rotated-key history purge pending.

## Issue #14 signet drill runbook merged (2026-12-20)
- PR #63 merged as `55657e1` after 10/10 checks green: docs/ISSUE14-SIGNET-DRILL-RUNBOOK.md exact copy-paste checklist (signet only, hard abort conditions, throwaway Core + LND A/B/C on offset loopback ports, faucet/reserve maths, A->B channel + 2,100 signet-sat payments both ways, least-privilege macaroon, watchtower, kill switch, zero-drift reconciliation, SCB restore to node C, evidence template for Issue #14). Docs only; drill NOT run, Issue #14 stays open, real sats LOCKED. Only way real sats run: dealer Bitcoin node (Core RPC verified) + LND (direct REST verified) locally, absolutely no exceptions; exits never gated.

## Full house audit fixes (2026-12-20)
- Unsloth audit ready_for_handover verified; HIGH none. Fixed M2 website /gui link, M1 Windows test teardown flake, L1 tablist arrows, L2 table-code URL strip, L3 offline copy, L5 aria-keyshortcuts. M3 mirror drift noted (repo gui.html is source of truth). See docs/FULL-HOUSE-AUDIT-2026-12-20.md. Real sats unchanged: only way dealer Bitcoin node (Core RPC verified) + LND (direct REST verified) locally, no exceptions; exits never gated.

## STATUS.json live on GitHub main (2026-12-20)
- Loop closed: HgX pasted the standing STATUS.json duty into Unsloth;
  local LLM wrote sandbox STATUS.json (idle, valid), Jarvis fetched +
  profiled NO-CHANGE (gui == main, nothing merged — correct). Local LLM
  then published STATUS.json to repo root on main as `0f6fa3f` on top of
  PR #58 merge `eca9b46` (direct push via gh credential helper, recorded
  honestly; future changes via PR per standing order). Jarvis verified
  main head + file + schema, reconciled docs/website/README/Discussions
  seed: canonical sandbox file is the merge signal, repo-root copy is
  the published mirror. Real sats unchanged: only way is dealer Bitcoin
  node (Core RPC verified) + LND (direct REST verified) locally,
  absolutely no exceptions; exits never gated.

## Unsloth 24/7 status sync (2026-12-19 night)
- HgX order: Unsloth runs 24/7 locally; Jarvis fetches a status
  profile (JSON) and updates Git/website/project/everything as the
  local LLM works. Implemented: STATUS.json contract for the sandbox,
  tools/unsloth_status.py (template/validate/profile/check; decisions
  NO-CHANGE/WATCH/SYNC/BLOCKED/STALE with exit codes; secret-looking
  keys refused; no STATUS.json = WATCH, never SYNC; gui == main =
  no regression merge), docs/UNSLOTH-STATUS-SYNC.md (designations,
  exact paths, fetch-decide-update loop, cadence, debounce).
  Live proof 2026-12-19 22:07 ET: Acer fetched read-only, no
  STATUS.json yet, sandbox gui.html CRLF-normalized hash equals main,
  decision WATCH. 218/218 tests. Real sats unchanged: only way is dealer Bitcoin
  node (Core RPC verified) + LND (direct REST verified) locally,
  absolutely no exceptions; exits never gated.

## Unsloth GUI handshake — standing protocol (2026-12-19)
- HgX standing order: local LLM in Unsloth Studio makes the GUI;
  Jarvis does the handshake every time — fetch from Acer sandbox,
  verify vs main (no merge if not newer), fix, PR, merge after
  checks, publish website/GitHub/Discussions/Wiki/board, deploy
  Genesis, proof + honest gaps. Protocol:
  docs/UNSLOTH-GUI-HANDSHAKE.md; agent note in
  .github/muse-instructions.md; pointer in MUSE-HANDOVER.md.

## GUI Wallet tab + platform standards (2026-12-19 evening)
- Local Unsloth frontend increment on top of /gui (PR #49), gui.html
  only: 4th sidebar tab "Wallet" — faucet (POST /api/faucet), ledger
  (GET /api/history, last 30, newest first), withdraw (POST
  /api/withdraw, bolt11 + confirm; exits never gated), deposits shown
  locked with the honest operator-proof gate. Footer "More surfaces"
  links: full arcade, solo, lobby, offline.
- Platform standards: responsible-play panel (ConnexOntario
  1-866-531-2600, 1-800-GAMBLER, worldwide + crisis), skip-to-table
  link, prefers-contrast + forced-colors, theme-color. Handover:
  MUSE-HANDOVER.md; agent note in .github/muse-instructions.md.
- Real sats unchanged: only way is dealer Bitcoin node (Core RPC
  verified) + LND (direct REST verified) locally, no exceptions.

## Everywhere audit fixes (2026-12-19 evening)

- Website counts synced to registry 350 / 203 tests / CodeQL zero-open;
  table+lobby badges v19.0. Proof + honest gaps:
  docs/AUDIT-2026-12-19-EVERYWHERE.md. Real sats gated, #14 open.


## Local frontend GUI surface — /gui (2026-12-19)
- Pushed the operator laptop's local frontend build
  (`21-sats-gui/gui.html`, auth-fixed repo copy): new single-file
  `gui.html` served at `/gui` + `/gui.html` (`STATIC_GUI`), additive —
  `/blackjack` unchanged. Same `/api/*` contract, HttpOnly-cookie auth
  (no tokens in web storage), labelled DEMO fallback with fake sats.
- Real sats in the GUI: toggle disabled until `/api/health` proves
  `dealer_node.real_sats_allowed` — only way real sats run is dealer
  Bitcoin node (Core RPC verified) + LND (direct REST verified)
  locally, absolutely no exceptions. Exits never gated.
- Dockerfile + packaging launcher ship `gui.html`; regression tests
  in `tests/test_gui_surface.py`.

## CodeQL live 5 + node/LND only-way enforcement (2026-12-19)
- Clear-text storage, TLS/insecure protocol, response splitting, and
  cookie alerts fixed in code; Cashu bearer material encrypted at
  rest, table secret never persisted by server, Secure HttpOnly
  cookies, header allowlists, https/wss enforcement.
- Real sats: only way is dealer Bitcoin node (Core RPC verified) +
  LND (direct REST verified) locally. No bypass. See
  docs/CODEQL-AUDIT-40.md + docs/REAL-SATS-RUNBOOK.md.

## Security correction — actual live CodeQL 7 (2026-12-19)
- The live 7 high alerts were DOM HTML reinterpretation, ReDoS,
  clear-text token storage, and unverified LND TLS — not the
  logging set assumed earlier that day. All fixed in code:
  escaped/text-node rendering, HttpOnly cookie auth (no tokens in
  localStorage), verified TLS with `LND_TLS_CERT` pinning, and
  linear-time parsers instead of user-input regexes.
  See docs/CODEQL-AUDIT-40.md. 197/197 tests.

## Security + v20 rehearsal kit — 2026-12-19
- Remaining 7 high CodeQL alerts hardened: every variable print sink in
  server.py is now a fixed string / fixed-shape JSON (no IP, path, query,
  amounts, relay URLs, exceptions, tokens); exact-host test assertions;
  sovereign command-line alert documented false positive (no exec exists).
  See docs/CODEQL-AUDIT-40.md. 196/196 tests.
- v20 operator rehearsal kit (Issue #14): operator20.py +
  /api/operator20/* (network guard, least-privilege macaroon check, SCB
  fingerprint, kill switch, reconciliation, unsigned Nostr draft,
  simulated drill honestly labelled; live signet drill = remaining gate).
  Registry 340 -> 350. Real sats gated.

## v19.0.0 — 2026-12-18 (spectator rail, Issue #13)
- 100 spectator features: **84 live / 16 roadmap, honest**.
  `spectator19.py` + `/api/spectator19/*` (view/replays/replay/
  etiquette/audit): delayed (30s default, 15s floor) hole-card-hidden
  spectator snapshots, whitelist anti-collusion redaction, aggregate
  rail, settled hand replay reconstruction with recomputed proof hash
  and sats-only share card, rail etiquette (no pressure, exits open).
- Lobby + table spectator panels: aria-live narration, colour+number,
  keyboard step controls, pause/refresh, copy share card.
- Registry 330 -> 340, health version 19. Docs:
  docs/FEATURES-100-SPECTATOR.md. Play sats fake; real sats gated.
  

## v18.1 blind-test re-run — 2026-12-18 (Issue #12)
- Larger holdout: 400 shoes / 58,500 predictions (1/2/6 decks to 75%
  penetration), seven systems vs independent tag table (0 mismatches),
  heatmap rank x suit cells, EV/Kelly hand simulation (83,420 hands).
- Exact P(ten) Brier 0.212406 vs base 0.213365; reliability within
  half a point in the big buckets. Kelly edge model NOT validated
  under no-split rules — reported straight, stays labelled assumption.
- Harness `tools/blind_test_v18_1.py`, raw JSON + doc:
  docs/COUNTING-BLIND-TEST-V18.1.md. Lobby heatmap cell contrast raised.

## v18.0.0 — 2026-12-17 (final release, no longer beta)
- Professional ship pass over the whole product: beta labels removed
  from all current surfaces (UI, lobby, website, README, docs,
  extension, installer); historical beta releases stay labelled in
  history. Health now reports `release: "18.0.0"`, `beta: false`.
- **Real sats remain gated** — final does not mean funded:
  `ALLOW_REAL_SATS=0` by default plus dealer Core+LND node-check;
  the gate lifts only after LND funding + the 2,100-sat proof cycle
  (docs/REAL-SATS-RUNBOOK.md). Play sats are the shipped mode.
- Full re-audit for ship: every test suite, button/menu click-through
  (desktop + iPhone), API sweep, counting/prediction endpoints.
  See docs/RELEASE-V18.0.0.md for the ship checklist and proof.
- Registry 330, health version 18. Counting + prediction engine,
  live heat map, 100 sovereign (79/21), 100 Bitcoin-only (79/21),
  rail/side watcher (35/65) — audit-corrected honest counts.

## Audit correction — 2026-12-17
- Full button/API/logic audit: UI footer/Cashier/modal/drawer fixes; rail16 odds/watcher/leaderboard corrected, honest 35 live / 65 roadmap; bitcoin17 honest 79/21; sovereign verify-chain + checksum validation; CI runs all suites. See docs/AUDIT-100-2026-12-17.md.


## v18.0.0-beta — 2026-12-17 (counting + prediction engine, health version 18)
- Card counting + next-card prediction: `counting18.py` + `/api/count18/*`.
  Hi-Lo / KO (pivot, key count) / Omega II (ace side count) / Wong Halves
  running + true counts, penetration, exact remaining composition, exact
  next-card rank/suit/class probabilities, exact dealer distribution and
  stand/hit/double EV by composition recursion, exact insurance EV,
  Illustrious 18 + Fab Four indices, Kelly bet ramp, Brier/log-loss
  calibration, training drills, shoe-tracking tape. Lobby shoe tracker.
  Registry 317 -> 330 (engine 10 + live heatmap/outcomes/UI 3). Docs: COUNTING-PREDICTION-V18.md.
- Honest math, no magic: exact odds, calibration-scored, best single-rank
  guess usually under 10%. Real sats gated.
- Live heat map (`/api/count18/heatmap` + lobby UI, 5s auto-refresh):
  next-card rank x suit grid, stand-EV total x upcard grid, % chance of
  every outcome/action/dealer bust/blackjack/insurance/side/rail for
  viewers, guests, players and bettors in real time. Prediction engine
  is the hero of README + website: the reason the game exists.

## Main page: the two hundreds explained — 2026-12-17
- README front page now prominently explains both feature hundreds
  with category tables, examples and links:
  **100 self-sovereign features (v15): 79 live / 21 roadmap** and
  **100 Bitcoin-only features (v17): 85 live / 15 roadmap**.
  Status/badge/TOC updated to v17; stale release/health notes fixed.
- Website mirrors both sections with category lists and GitHub links.

## v17.0.0-beta — 2026-12-17 (Bitcoin-only update, health version 17)
- 100 Bitcoin-only features: **85 live / 15 roadmap**. `bitcoin17.py`
  + `/api/bitcoin17/*`: denomination, supply, scale, verify,
  no-middleman, ecosystem. Lobby Bitcoin-only section.
  Registry 307 -> 317. Docs: FEATURES-100-BITCOIN-ONLY.md.
- Truly only Bitcoin, self-sovereign, open source for life, no
  middleman, all verified; scales as Bitcoin scales. Real sats gated.

## v16.0.0-beta — 2026-12-17 (rail & side watcher update, health version 16)
- 100 rail/side features: **90 live / 10 roadmap**. `rail16.py` + `/api/rail16/*`: odds/RTP, leaderboards, watcher XP/badges/missions, watch parties, sentiment. Lobby rail section. Registry 297 -> 307. Core loop unchanged; real sats gated.

## v15.0.0-beta — 2026-12-17 (sovereign update, health version 15)
<!-- v15 release notes: 79 live / 21 roadmap, no fake-live claims. -->
- 100 features across node/Lightning/custody/Nostr/proof/privacy/
  self-host/community/safety/future: **79 live / 21 roadmap**, honest.
- New `sovereign.py` + `/api/sovereign/*`: score, ladder, timelock,
  channel-plan, fees, halving clock, address/invoice parsers, privacy
  grade, checklists, manifest hashing. Lobby section + score button.
- Registry 350 -> 297. Docs: FEATURES-100-SOVEREIGN.md.
- Core loop unchanged; real sats still gated.

## Hourly verification — 2026-12-17 03:17 America/Toronto
- Stack verified read-only (Tor/Core/LND/Docker up ~18h,
  blackjack-server healthy); Pages/funnel lobby/solo/health
  200, dealer node pass, real sats still gated.
- CI green on head 0744f49; Pages/Release green on 3b7b276;
  v14.0.0-beta assets published, Discussions enabled.
- Record: docs/HOURLY-2026-12-17-0317.md.

## Hourly verification — 2026-12-17 00:17 America/Toronto
- Stack verified read-only (Core/LND/Tor/Docker up, blackjack
  healthy); Pages/funnel/health green, real sats still gated.
- Docs corrected to reality: v14.0.0-beta Release published with
  Windows/macOS/Linux/extension assets; Discussions enabled+seeded.
- Clean-room tests: 103 server + 19 scenario tests pass.
- Record: docs/HOURLY-2026-12-17-0017.md (+ 22:17 record).

## Overnight finisher — 2026-12-16 night

- Future-proof links deployed live to Genesis lobby/table (funnel verified).
- Website explains thesis/play/run/formats/controllers/future-proof/bounty/help/donations.
- Core loop re-verified live: guest solo deal/stand/settle, balance exact.

## Social capital, brand, donations — 2026-12-16 night
- Donations to development only (never HgX personally), transparent
  treasury policy, no address until multisig ready. Brand kit,
  social-capital/reputation/badge mechanics, in-game links.

## Future-proof docs — 2026-12-16 night
- Bitcoin tools/utilities survey, timelock design (CLTV/CSV/HTLC/
  vaults), honest quantum roadmap (not quantum-proof), bug bounty
  in sats, responsible-play help + self-exclusion, community
  outreach/safe-growth, safe-conduct expansion.
- In-game links from lobby + table to help/bounty/conduct/docs.
- Docs: FUTURE-PROOF, TIMELOCKS, QUANTUM, BUG-BOUNTY,
  RESPONSIBLE-PLAY, COMMUNITY. Real sats still locked.

## Core fix (BETA) — 2026-12-16 night, commit 5d9a791
- No new features. User-tested core loop only: iPhone table/lobby layout
  fixed (chips one row, BET & DEAL on first screen, no overlaps),
  SIT HERE seat selection works, one REBET & DEAL that actually deals,
  plain-words status, insurance decline action name fixed, dark menu
  drawer with close, favicon 404 gone.
- Website: insert-coin overlay removed; Pages embeds the live Genesis
  solo table with fake sats (offline fallback kept). Server CSP
  frame-ancestors allows Pages only.
- Proof + broken->fixed table: docs/CORE-FIX-2026-12-16.md.
  Zero JS errors desktop+iPhone; CI + Pages green. Real sats locked.

## Perfect pass (BETA) — 2026-12-16 night
- Mobile lobby hero/PLAY first; mobile table fits, controls reachable.
- HUD unclipped, arc clear of dealer bubble, one green primary BET & DEAL,
  quiet MIN/MAX/RE-BET/CLEAR, SIT HERE seats, player BUST stamp, muted
  DEALER WINS, quick chat hidden in solo, Esc closes drawer/modals.
- Bet timer: table only (solo relaxed), no expiry loop.
- Pages lightweight (48KB), playable fake sats, midnight check set.
- docs/REAL-SATS-RUNBOOK.md: funding-day channel/inbound plan. Real sats
  still gated; no funding tonight.

## Frontend rebuild (BETA) — lobby + table from scratch

- Steam-style library lobby, championship mode cards, blue oval felt table; core loop first, widgets/modals behind clean navigation.
- Bet timer ring/bar with honest auto-decision; seat selection spots; dealer speech bubble; BLACKJACK/bust/push celebrations, coin rain, quick chat.
- Missions/Profile/VIP/Prime/Rankings/Inbox/Starter/Cashier modals, one dark chrome. Sats only.
- **BETA labelled in UI and docs; real sats gated.**

## v14.1.0 — 2026-12-16 (simple lobby + widgets, health version 14)

Proper lobby setup, much simpler, user-friendly above all: one hero
("Play blackjack. That's it."), one clear next step, big labeled
PLAY SOLO / PLAY AT THE TABLE buttons, first-time guidance, simple
games list. Advanced features as 12 plain-words live widgets (identity,
wallet, node, hi-scores, hosted tables, catalog, proof, VIP,
responsible play, relays, invite, settings) — drag/order, hide/show,
sizes, collapse, layout persisted on device. Mobile stack, iPad grid,
desktop dashboard. 286 live features. Table untouched.

## v14.0.0 — 2026-12-16 (90s arcade × modern app, health version 14)

100 GUI improvements (docs/GUI-100.md, registry gui14_001-100; 272 live
features): neon marquee/cabinet bezel, CRT scanlines toggle, insert-coin
start + attract mode + VS DEALER, hi-score table, chiptune WebAudio
(muted default), combo popups, spring/60fps motion, one-thumb, plain
words, reduced-motion/contrast. Lobby+table+iPhone/iPad+website.
All features/Nostr/settings preserved; stuck-round + own-record bugfix
carried. DISCUSSIONS.md seed posts added; docs index completed.

## v13.0.0 — 2026-12-16 (iPhone + iPad + website, health version 13)

PNG icons/splash, install coach, safe-area, one-thumb iPhone table,
iPad split layout, offline shell v2, session handoff, NIP-46-first
iOS identity, Web Push/badging/wake lock, design-matched website,
Capacitor shell + docs/IOS.md. 172 live features, 151 tests.

## v12.0.0 — 2026-12-16 (NOSTR release, health version 12)

All Nostr features in Blackjack, other games with Nostr, platform
with Nostr, future-proofing for Nostr. 152 live features, 142 tests.

- Relay pool (NIP-11/42/45/65), REQ query, offline publish queue.
- NIP-44 v2 + NIP-19 entities in stdlib; signer abstraction.
- All-signer login: NIP-07, NIP-46 bunker, NIP-55 Android, read-only.
- Profiles/follows, registry over relays + NIP-89, badges (NIP-58),
  standings/proof events, DM invites (NIP-17/59), live chat (NIP-53),
  zaps (NIP-57) + nutzaps (NIP-61) honest gates, presence (NIP-38),
  social graph (NIP-18/22/25/51/78), NIP-98, `GET /api/nostr`.

## v11.0.0 — 2026-12-16 (Tier-1 table pack, health version 11)

Patterns from the best blackjack platforms, Bitcoin-mapped. No copied
assets, text or branding — mechanics only. All sats, NIP-07 + guest,
dealer laptop/Core/LND, SHA-256 proof, open source, GitHub-first,
all-settings parity.

- **Multi-hand solo 1–5 hands** vs dealer, per-hand bets,
  CLEAR/UNDO/DOUBLE-all, REBET/2xREBET (`/api/solo/deal {hands:[bets]}`,
  back-compat single bet).
- **Speed:** pre-decision queue (`/api/pre-decision`), auto-decisions
  + strategy autopilot (`/api/auto-settings`), honest timeout decision
  (stand 12+, hit ≤11, decline insurance; `/api/timeout-decision`),
  DEAL NOW (`/api/deal-now`).
- **Infinite shared hand:** unlimited players, one shared hand, own
  decisions/bets (`/api/infinite/bet|deal|decide|timeout`, state in
  `/api/state`).
- **Limit tiers 21/210/2100/21000 + variants classic/speed/infinite/
  salon:** dealer config (`/api/dealer/table-config`), registry
  announce + lobby cards + `/api/games` carry tier/variant.
- **Side bets:** Any Pair, Hot 3, Bust It, Dealer Pair added;
  computed RTP/edge published at `GET /api/odds` + odds panel.
  Deferred settlement for hole-card bets (no information leak);
  Bust It voids/refunds if the dealer never plays out.
- **Live stats HUD + 200-round history** (`/api/stats/history`),
  click-to-replay + proof verify (`/api/stats/replay`).
- **Provably-fair drawer** (`/api/proof/drawer`) + editable client
  seed (`/api/client-seed`) feeding entropy automatically.
- **Solo autoplay** with mandatory caps (`/api/solo/autoplay/*`),
  server-side bounded, strategy autopilot.
- **Responsible play:** deposit/loss/wager limits day/week/month
  (decrease instant, increase +24h), reality check, session timer,
  time-out/self-exclusion, dashboard (`/api/responsible/*`), enforced
  in bet/deposit paths.
- **VIP/XP + rakeback:** edge-weighted XP, levels/titles, rakeback %
  of theoretical edge, claim timer, dealer promo pool with
  hash-chained ledger (`/api/vip`, `/api/vip/claim`,
  `/api/dealer/promo/fund`).
- Registry **128 live features** (was exactly 100); CI assertion is
  now `registry >= 100`. **122 tests** (103 + 19).
- Note: `.github/workflows/ci.yml` cannot be pushed by the GitHub
  integration (workflow scope) — the staging copy is updated to the
  generic `>= 100` assertion and needs a web-UI update on GitHub.

## v10.1 patch — 2026-12-16 (still v10, health version 10)

- **Play Solo vs Dealer:** one player against the dealer, deals
  instantly - no waiting for other seats or a round timer. Separate
  per-player session (`POST /api/solo/deal` / `/api/solo/action`,
  empty-body deal = instant rebet) running the same engine: hit /
  stand / double / split / surrender / insurance / side bets, same
  guest+NIP-07, anyone/invite and play/real gates, same SHA-256
  proof recording. Solo never disturbs a multiplayer round (seats,
  rail bets, waitlist untouched) and works while one is in play.
  Prominent **Play Solo vs Dealer** in the lobby catalog card
  (`/blackjack?solo=1`) and on the table. Feature registry stays
  exactly 100 (parity row: "Multiplayer 5 seats + Solo vs Dealer").
- 90 tests (71 + 19).

## v10.0.0 — 2026-12-16

HGX Arcade platform release. GitHub is the star of the show.

- **Lobby-first:** `/` is the HGX Arcade games lobby (identity NIP-07
  first, dealer node status, games catalog, hosted tables);
  blackjack at `/blackjack`. Catalog-driven: adding a game is data.
- **Branding:** HGX Arcade (games division of HGX Engineering);
  website in `website/` for GitHub Pages; everything links GitHub.
- **Feature parity:** every feature in ALL settings, live matrix at
  `GET /api/features`.
- **100 live features:** registry + docs/FEATURES-100.md — strategy
  hints, achievements, ELO, tournaments, QR codes, exports, audit
  log, backups, PWA/offline, security headers, structured logs.
- **GitHub complete:** CI + Pages workflows, issue/PR templates,
  docs index, TESTING.md, fresh-clone boot verified.
- 87 tests (68 + 19).

## v9.0.0 — 2026-12-16

Lobby + Genesis Table + advanced Bitcoin GUI.

- **Play via website:** `/lobby` lists all hosted games, public and
  private (locked, invite required, details redacted). Signed
  heartbeat registry, decentralized — any table can run one.
- **Genesis Table:** the first table, pinned first in every lobby,
  seeded by default, running on its dealer's own Bitcoin Core + LND +
  laptop, worldwide over Tor and https.
- **Advanced GUI:** Bitcoin orange on near-black, hash rain, chain
  strip with block cubes, shoe-commitment hash ring, coin chips,
  phase bar, particle wins — simple surface, all features in tabs.
- 79 tests.

## v8.1.0 — 2026-12-16

New table GUI: premium blue-ice oval felt, dealer arc, five seats,
tap-to-add chips, one plain-words next-step action dock, huge action
buttons, and every feature in tidy tabs (Rail, Tips & Wall, Waitlist,
Cashier, Social, Proof, Dealer & Fedi). Mobile-first, single file,
all 41 API endpoints unchanged.

## v8.0.0 — 2026-12-16

Sovereignty + federation.

- **Anyone or invite-only, per game:** dealer setting; invite codes
  hashed at rest, revocable, expiring; non-invited viewers still see
  all state and proof — transparency never closes.
- **Dealer runs Bitcoin Core + LND locally:** live node-check
  (own mempool/Core tip + LND via cashier or direct REST), PASS/FAIL
  attestation public; real sats gated on the dealer's own node.
  Best practice for players: run your own node + LND and verify the
  block height against it.
- **Start a Fedi inside the game:** founding wizard for exactly
  4 trusted guardians, 3-of-4, NIP-07 invites/accepts, DKG checklist,
  per-guardian compose snippet, hash-chained founding transcript;
  completed federation links in-game. The game coordinates founding;
  DKG/consensus run in fedimintd, honestly stated.
- 73 tests.

## v7.0.0 — 2026-12-16

The proof version. Don't trust the table — verify it.

- **Decks provable by SHA-256:** shoe seed commitment and full ordered
  deck hash published before the first card; seed + deck revealed at
  reshuffle; exact shuffle algorithm documented and replayable.
- **Provable shuffle entropy:** server seed commitment + player/guest
  entropy contributions + Bitcoin block hash mixed into the final seed,
  transcript public, `POST /api/proof/verify` replays it for anyone.
- **Hands hash-chained:** every settled hand SHA-256 chained to the
  previous (cards, bets, payouts, commitments, timestamp, block height).
- **Payments hash-chained:** every ledger entry chained the same way;
  public proof feeds and one-click chain verification, PASS/FAIL.
- **Named after the block:** every game is `Block <height> · Round N`,
  stamped with UTC timestamp, block height and hash from the Bitcoin
  tip (operator's own mempool supported); all history placed to its
  block height. Proof panel public to table, dealer, players, guests
  and viewers; round proof published to Nostr.
- 66 tests.

## v6.0.0 — 2026-12-16

Tips, Wall of Fame, guest NIP login, history-priority waitlist.

- **Tips:** guests send sats to players at the table with a message,
  instant and ledger-recorded; announced and published to Nostr.
- **Wall of Fame:** top tippers all-time/weekly, biggest tip, most-tipped
  player, display names for Nostr players.
- **Guest NIP login:** per-browser guest identity with own balance;
  NIP-07 login migrates guest balance + history to the npub, once.
- **Waitlist by history:** queue ranked by total hands played, then
  account age — not first-come-first-served. Auto-seated in priority
  order when seats open.
- **Transparency:** Bitcoin-only (sats only), MIT open source, every
  version accessible — see docs/TRANSPARENCY.md and docs/VERSIONS.md.
  Health/state expose the transparency block.
- 59 tests.

## v5.0.0 — 2026-12-16

Rail betting: guests bet on the players.

- Spectators/guests (and seated players on other seats) bet on seated
  players before the deal: win/lose 1.9x, blackjack 9x, bust 3.5x,
  push refunds win/lose picks. Never your own seat, never after cards.
- Escrowed, capped (21-2,100 per bet, 21,000 exposure per seat),
  settled automatically with the round, ledger-recorded, restart-safe
  refunds. Standings gain rail net/wins.
- 52 tests: rail payout matrix, rejections, exposure cap, guest-vs-seated
  HTTP flow, plus all v2-v4 regression.

## v4.0.0 — 2026-12-16

The social table: flex, post, comment, standings.

- **Flex posts:** one tap turns a settled hand into a post (net, bet,
  result, side-bet hits, honest play/real label, hashtags). Idempotent
  per hand, ownership enforced.
- **Share on X** via pre-composed intent URL (no API keys) and **Share on
  Nostr** as a kind-1 note from the table key.
- **Flex card:** server-generated 1200x630 SVG share image, frozen
  blue/gold theme, download + attach to your post.
- **Comments + likes** on every flex, delete-own, rate-limited.
- **Standings:** all-time/weekly/daily, play and real separated — rank,
  win rate, net, biggest win, streak, blackjacks, points = net + wins x 21.
- 42 tests: flex/idempotence/ownership, X encoding, card SVG, comments,
  likes, standings windows/streaks, plus all v2/v3 regression.

## v3.0.0 — 2026-12-16

The multiplayer, ecash table.

- **5-seat multiplayer rounds** vs one dealer hand: take a seat, any seated
  player deals, turns run seat by seat, dealer plays once, every seat
  settles. Spectators cannot act. Solo play unchanged.
- **Surrender** (first action, half back), **side bets** Perfect Pairs
  (6:1/12:1/25:1) and 21+3 (5:1 to 100:1), rebet, table chat, leaderboard.
- **Cashu bearer ecash rail**: deposit by melting a token at the mint,
  withdraw as a fresh blind-signed token (pure-Python BDHKE, V3 tokens
  in/out, V4 decode). Players arrive and leave holding bearer ecash, not
  an account IOU. Replay-locked deposits, escrow + auto-refund withdrawals.
- **Fedimint gateway rail**: deposit/withdraw through an operator gateway
  joined to a federation; ecash stays with the guardians, the table sees
  only the Lightning leg.
- 37 tests: multiplayer accounting, side-bet matrix, surrender, chat,
  leaderboard, Cashu blind/unblind + token round-trip + replay, Fedimint
  mock gateway, plus all v2 regression suites.


## v2.0.0 — 2026-12-16

First open-source release.

- Server-authoritative blackjack: six-deck shoe, dealer stands on all 17s,
  blackjack 3:2, double, split to 4 hands, insurance.
- Provably fair shoe: SHA-256 seed commitment, revealed at reshuffle.
- Nostr: NIP-07 login (per-player balances tied to npub), kind-1 result
  publishing to operator-chosen relays, pure-Python BIP-340.
- Lightning: LNbits cashier deposits/withdrawals with idempotent crediting,
  escrow and auto-refund, built-in caps.
- Private games: optional table access code, Docker + Caddy/Tor deploy guide.
- 17 tests: integration, accounting, access code, Nostr login, rigged-shoe
  scenarios.

@basementjarvisu · basementjarvisunleashed@gmail.com

## v17.0.0-beta — Bitcoin-only update
100 Bitcoin-only features (85 live / 15 roadmap), registry 317, /api/bitcoin17, lobby section. Only Bitcoin, self-sovereign, MIT open source for life, no middleman, all verified, scales as Bitcoin scales.

## 2026-12-18 — Frontend issues #11, #26–#29 fixed

- Lobby semantic design tokens (exact values), hosted-table loading/empty/error/retry states, and narrow-screen heat-map scrolling with sticky headers and preserved scroll.
- Table screen-reader announcements, visible focus, focus handoff across renders, keyboard action order, and reduced-motion support.
- Lobby sections moved back inside `<body>`; no API, game-logic, or money-format change. Proof: [docs/FRONTEND-FIXES-2026-12-18.md](docs/FRONTEND-FIXES-2026-12-18.md).
- Release v19.0.0-beta (prerelease); Discussion #39; Wiki Spectator Rail; ci.yml health 19 + spectator19 compile; every menu accounted.

## Security — CodeQL #40 (2026-12-18)
SSRF guard on player-influenced fetches, log redaction, exact-host test assertions; sovereign command-line alert documented false positive. See docs/CODEQL-AUDIT-40.md. 194/194 tests.

## Dependabot #107 + #108 merged (2026-12-21)
- PR #107 docker/setup-buildx-action 3 -> 4 merged 6c4496f, checks 11/11 green.
- PR #108 actions/deploy-pages 4 -> 5 merged cece621, checks 7/7 green; Pages deploy run #63 success.
- No open PRs remain. Issue #14 stays open: signet drill not run, operator-only.
- Real sats LOCKED node+LND only, exits never gated.
