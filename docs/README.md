# HGX Arcade documentation index

Everything leads back to GitHub:
https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack

Start at the [README hub](../README.md), then:

| Doc | What |
|---|---|
| [PACKAGING.md](PACKAGING.md) | Every format: website, source, Docker, extension, packaged builds (release status), controllers, Steam Deck |
| [SELF-HOST.md](SELF-HOST.md) | Run your own table: node/LND/LNbits wiring |
| [CORE-FIX-2026-12-16.md](CORE-FIX-2026-12-16.md) | v14 beta core-fix: what broke, what was fixed, proof |
| [PLATFORM.md](PLATFORM.md) | Platform spec: lobby-first, stable URLs, how to add a future game, parity requirement |
| [SDK.md](SDK.md) | Game SDK: manifest, identity, rails, proof, registry |
| [FEATURES-100.md](FEATURES-100.md) | The original 100 live features, where to find each |
| [FEATURES-100-SOVEREIGN.md](FEATURES-100-SOVEREIGN.md) | 100 self-sovereign features, 79 live / 21 roadmap |
| [FEATURES-100-BITCOIN-ONLY.md](FEATURES-100-BITCOIN-ONLY.md) | 100 Bitcoin-only features, 79 live / 21 roadmap |
| [FEATURES-100-AI.md](FEATURES-100-AI.md) | 100 AI features, 0 live / 100 roadmap — v20 spec only, audit gate first |
| [GUI-100.md](GUI-100.md) | v14: 100 GUI improvements, 90s arcade × modern app |
| [QA-CHECKLIST.md](QA-CHECKLIST.md) | v14.1 final QA: foolproof, maxi-first, every-button proof |
| [DESIGN.md](DESIGN.md) | Design standard: library lobby, mode cards, blue-felt table, maxi, foolproof |
| [NOSTR.md](NOSTR.md) | v12 Nostr: signers, relays, zaps, 36-NIP matrix |
| [IOS.md](IOS.md) | v13 iPhone/iPad: PWA, Capacitor, App Store gates |
| [../DISCUSSIONS.md](../DISCUSSIONS.md) | GitHub Discussions categories + seed posts |
| [API.md](API.md) | HTTP API reference |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Server architecture, ledgers, proof design |
| [DEPLOY.md](DEPLOY.md) | Host your own table: Docker, VPS+Caddy, Tor onion, funnel |
| [TESTING.md](TESTING.md) | Test report: suites, coverage, fresh-clone verification |
| [TRANSPARENCY.md](TRANSPARENCY.md) | Open-source, Bitcoin-only, version-access principles |
| [VERSIONS.md](VERSIONS.md) | Every version v1-v15, commit + zip |
| [VERSIONS-1-20-MEMORY-ARCHITECTURE.md](VERSIONS-1-20-MEMORY-ARCHITECTURE.md) | Local Qwen memory v1-v20 + platform architecture map (PR #134) |
| [UNSLOTH-TRIPLE-CHECK-2026-12-21.md](UNSLOTH-TRIPLE-CHECK-2026-12-21.md) | Every local-Qwen/Unsloth pass accounted, handshake, gaps |
| [PROBLEMS-V1-20-AUDIT.md](PROBLEMS-V1-20-AUDIT.md) | Problems v1-v20 audit: exit-gate fix + reported drift (PR #137) |
| [GUI-ACCESSIBILITY-PASS-2026-12-21.md](GUI-ACCESSIBILITY-PASS-2026-12-21.md) | GUI accessibility: strategy-hint sidebar fix + switchTab guard (PR #116) |
| [FULL-HOUSE-AUDIT-2026-12-20.md](FULL-HOUSE-AUDIT-2026-12-20.md) | Local Qwen full-house audit (PR #62) |
| [PATH-5-FRONTEND-POLISH.md](PATH-5-FRONTEND-POLISH.md) | Frontend polish + Genesis proof + signet preflight (PR #78) |
| [AUDIT.md](AUDIT.md) | Audit notes |
| [REAL-SATS-RUNBOOK.md](REAL-SATS-RUNBOOK.md) | Real-sats operator runbook (v18.0.0: only way real sats run is dealer Bitcoin node (Core RPC verified) + LND (direct REST verified) locally - absolutely no exceptions) |
| [FUTURE-PROOF.md](FUTURE-PROOF.md) | Bitcoin tools/utilities survey, honest status per tool |
| [TIMELOCKS.md](TIMELOCKS.md) | CLTV/CSV/HTLC/vault design: escrow, operator bond, jackpot lock |
| [QUANTUM.md](QUANTUM.md) | Quantum resistance: honest position + roadmap triggers |
| [BUG-BOUNTY.md](BUG-BOUNTY.md) | Bug bounty scope, rules, safe harbour, sats rewards |
| [RESPONSIBLE-PLAY.md](RESPONSIBLE-PLAY.md) | Gambling help resources, limits, time-out, self-exclusion |
| [COMMUNITY.md](COMMUNITY.md) | Outreach + safe community growth rules |
| [DONATIONS.md](DONATIONS.md) | Donations to development only, transparency policy, no personal enrichment |
| [BRAND.md](BRAND.md) | Brand kit: HGX Arcade / 21 Sats names, look, usage |
| [SOCIAL-CAPITAL.md](SOCIAL-CAPITAL.md) | Reputation, badges, sponsor/contributor recognition |
| [SECURITY-INCIDENT-2026-12-16.md](SECURITY-INCIDENT-2026-12-16.md) | 2026-12-16 security incident record |

Repo root: [CHANGELOG](../CHANGELOG.md) ·
[CONTRIBUTING](../CONTRIBUTING.md) · [SECURITY](../SECURITY.md) ·
[SUPPORT](../SUPPORT.md) · [CODE_OF_CONDUCT](../CODE_OF_CONDUCT.md) ·
[LICENSE](../LICENSE) · [website/](../website/index.html)

HGX Arcade · HGX Engineering · Jarvis ·
@basementjarvisu · basementjarvisunleashed@gmail.com

- [COUNTING-PREDICTION-V18.md](COUNTING-PREDICTION-V18.md) — v18 counting + prediction engine (exact composition math)
- [COUNTING-BLIND-TEST-V18.1.md](COUNTING-BLIND-TEST-V18.1.md) — v18.1 blind-test re-run: 58,500 holdout predictions, seven systems, heatmap cells, EV/Kelly honest calibration (Issue #12)

## Frontend, preview, local stack (2026-12-17)

| Doc | What |
|---|---|
| [UNSLOTH-GUI-HANDSHAKE.md](UNSLOTH-GUI-HANDSHAKE.md) | Standing handshake: every Unsloth local-LLM GUI → Jarvis fetch/verify/fix/PR/merge/publish everywhere/Genesis |
| [UNSLOTH-STATUS-SYNC.md](UNSLOTH-STATUS-SYNC.md) | Unsloth 24/7: STATUS.json contract, Jarvis status profile + decision gates, fetch/update loop |
| [SEAMLESS-PIPELINE.md](SEAMLESS-PIPELINE.md) | Laptop → GitHub → website → Genesis one loop + handshake v2 heavy reference: STATUS mirror, stale detection, auto plan, decision table, CLI, failure modes, proof history |
| [FRONTEND-OVERHAUL.md](FRONTEND-OVERHAUL.md) | Frontend fork/fix readiness: surfaces, API contracts, design system, good-first issues, recognition/bounty honesty |
| [VERSIONS.md](VERSIONS.md) | Local stack / versions / platforms: every version, release assets, verification |
| [GITHUB-CHECKLIST.md](GITHUB-CHECKLIST.md) | Every GitHub tab/menu accounted for; social preview + og:image verified |
| [VERSIONS.md](VERSIONS.md) | Every version v1-v18, commit + zip; tagged releases and asset matrix |

| [FRONTEND-FIXES-2026-12-18.md](FRONTEND-FIXES-2026-12-18.md) | #11/#26–#29 proof: tokens, accessibility, heat-map scrolling, lobby states |
| [FEATURES-100-SPECTATOR.md](FEATURES-100-SPECTATOR.md) | v19 spectator rail: 100 features, 84 live / 16 roadmap, delayed view + replay (Issue #13) |


## v19 Spectator Rail (2026-12-18)

| Doc | What |
|---|---|
| [FEATURES-100-SPECTATOR.md](FEATURES-100-SPECTATOR.md) | 100 spectator features, 84 live / 16 roadmap |
| [V19-PROOF-AUDIT.md](V19-PROOF-AUDIT.md) | Bulletproof audit with honest gaps |
| [Wiki: Spectator Rail](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/wiki/Spectator-Rail) | Delayed view, anti-collusion, replay |
| [Discussion #39](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/discussions/39) | Announcement |
| [Release v19.0.0-beta](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/releases/tag/v19.0.0-beta) | Prerelease notes |
| [CODEQL-AUDIT-40.md](CODEQL-AUDIT-40.md) | Issue #40: 9 CodeQL alerts triaged + remaining-7 hardening — SSRF guard, fixed-string logging, exact-host tests, 1 documented false positive |
| [V20-OPERATOR-REHEARSAL.md](V20-OPERATOR-REHEARSAL.md) | Issue #14: v20 operator rehearsal kit + simulated drill; live signet drill is the remaining gate |
| [ISSUE14-SIGNET-DRILL-RUNBOOK.md](ISSUE14-SIGNET-DRILL-RUNBOOK.md) | Issue #14: exact signet drill runbook/checklist (Core+LND A/B/C, SCB restore, evidence template); signet only, real sats locked |

## Epic update — 2026-12-20 (local Qwen4/Unsloth buildout)

| Doc | What |
|---|---|
| [UNSLOTH-GUI-HANDSHAKE.md](UNSLOTH-GUI-HANDSHAKE.md) | Local Qwen4-35B-A3B in Unsloth Studio builds the GUI; Jarvis fetch/hash-verify/fix/PR/publish/Genesis handshake |
| [UNSLOTH-STATUS-SYNC.md](UNSLOTH-STATUS-SYNC.md) | STATUS.json contract (working/ready_for_handover/blocked/idle), decision gates, no unattended merges |
| [SEAMLESS-PIPELINE.md](SEAMLESS-PIPELINE.md) | Laptop → GitHub → website → Genesis one loop + handshake v2 heavy reference: STATUS mirror, stale detection, auto plan, decision table, CLI, failure modes, proof history |
| [FULL-HOUSE-AUDIT-2026-12-20.md](FULL-HOUSE-AUDIT-2026-12-20.md) | Local-model full-house audit + PR #62 fixes, 219/219 tests |
| [ISSUE14-SIGNET-DRILL-RUNBOOK.md](ISSUE14-SIGNET-DRILL-RUNBOOK.md) | Issue #14 exact signet checklist (PR #63/#65); drill not run, real sats LOCKED |
| [PATH-5-FRONTEND-POLISH.md](PATH-5-FRONTEND-POLISH.md) | Pass 5: Deal dead-end fix, Playwright/contrast/keyboard evidence (PR #78) |
| [GENESIS-PROOF-2026-12-20.md](GENESIS-PROOF-2026-12-20.md) | Pass 3: live Genesis table evidence; onion pending Tor, Docker down |
| [SIGNET-DRILL-PREFLIGHT-2026-12-20.md](SIGNET-DRILL-PREFLIGHT-2026-12-20.md) | Pass 4 live readiness (PR #84): Tor up, signet Core header pre-sync ~79%, LND staged, deviations recorded; Issue #14 open |
| [SIGNET-PHASE2-WATCH-2026-12-21.md](SIGNET-PHASE2-WATCH-2026-12-21.md) | Pass 4 Phase 2 watch + completion + HgX handover (PR #87/#91/#95): Core SYNCED 336,099/336,099 IBD=false @ 01:25:20Z, deviation 2 closed, LND A/B pre-flight verified not started, sec 8-9 exact HgX keyboard commands + faucet plan; STATUS ready_for_handover, Issue #14 open |
| [../STATUS.json](../STATUS.json) | Published mirror of the local model's status file |
| [../CHANGELOG.md](../CHANGELOG.md) | Epic Dec 20 entry: v19.0.0-beta current, v18.0.0 final, registry 350, CodeQL 0/16 |

Current truth (2026-12-20): main `8cefe75` (PR #95, HgX keyboard handover), Issue #14 sole open issue,
honest counts spectator 84/16 · rail 35/65 · sovereign 79/21 ·
Bitcoin-only 79/21. Only way real sats run: dealer Bitcoin node
(Core RPC verified) + LND (direct REST verified) locally — absolutely
no exceptions; exits never gated.

HGX Arcade · HGX Engineering · Jarvis
@basementjarvisu · basementjarvisunleashed@gmail.com

- [V20-INSANE-AI-SPEC.md](V20-INSANE-AI-SPEC.md) — v20 insane spec: packaged local Qwen4 9B, model orchestration, 100 AI features 0 live / 100 roadmap (spec only, audit gate first).
- [V20-QWEN-TRAINING-SPEC.md](V20-QWEN-TRAINING-SPEC.md) — v20 Qwen training spec: opt-in local training/fine-tune from your node + LND + gameplay (real sats premium signal), consent/privacy, no seeds/passwords ever, eval/backtest gate, data export (spec only, 0 live).
