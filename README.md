![21 Sats Lightning Blackjack - HGX Arcade](assets/banner.svg)  > **Wiki:** [Home](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/wiki) - [Getting Started](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/wiki/Getting-Started) - [Counting](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/wiki/Counting-Prediction-Engine) - [Heatmap](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/wiki/Heatmap) - [Responsible Play](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/wiki/Responsible-Play) - [GitHub checklist](docs/GITHUB-CHECKLIST.md) - [Discussions](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/discussions/22) - [Social preview](https://basementjarvisunleashed-a11y.github.io/21-sats-lightning-blackjack/21-sats-social-preview.png) - [Presentation audit #11](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/issues/11) 

# HGX Arcade — 21 Sats Lightning Blackjack

## Self-sovereign degeneracy.

**Self-sovereign betting. Self-sovereign gambling.** That is the thesis,
and the main reason this exists: **incentivize everyone to run their
own Bitcoin node + LND + Nostr.** Every table is a reason to spin up
Core, open channels, run a relay, a watchtower, a Fedimint, a BTCPay
Server — and get paid in sats for hosting the game yourself. No central
casino. No custodial house. Your node, your keys, your table, your rules.
Degeneracy, but sovereign: the house is you.

**HGX Arcade** (the games division of **HGX Engineering**) presents an
open-source Bitcoin games platform. Everything starts with **NIP +
Bitcoin**: Bitcoin node + Lightning games + Nostr. Every game runs off
the dealer's own laptop / local setup, next to their own Bitcoin Core
+ LND. Bitcoin only, sats only, MIT, transparent website + git, every
version accessible.

## 🤯 v20 INSANE — packaged local Qwen4 9B (SPEC, not built)

**Roadmap only, audit gate first.** v20 packages the entire build
with a small local **Qwen4 9B** model — counting-engine voice,
coach, narrator, operator assistant — no cloud AI, exact math stays
exact, model never on the money path, fallback = today's engine.
Future models orchestrate in behind one interface. **100 AI
features: 0 live / 100 roadmap**, honestly counted.
[docs/V20-INSANE-AI-SPEC.md](docs/V20-INSANE-AI-SPEC.md)
**Train your Qwen (spec):** opt-in, local-only training/fine-tune
features from your own node + LND + gameplay — real-sats hands the
premium signal, consent per category, no seeds/passwords ever in
any dataset, eval/backtest gate before any adapter activates.
[docs/V20-QWEN-TRAINING-SPEC.md](docs/V20-QWEN-TRAINING-SPEC.md)

## 🔥 The prediction engine — the reason this game exists

**HGX Engineering math, inside HGX Arcade.** A live card-counting +
prediction model runs at all times: a real-time **heat map** showing the
% chance of everything about to happen — next card by rank/suit/class,
dealer bust, blackjack, insurance, stand/hit/double EV for every total
against every upcard, side-bet and rail-bet probabilities. Seven counting
systems (Hi-Lo, KO, Omega II, Hi-Opt II, Zen, Mentor, Wong Halves), exact remaining-composition
math, Illustrious 18 deviations, Kelly sizing, calibration scoring.
Viewers, guests, players and bettors always know the odds — exact odds,
honestly labelled, never fake certainty. This is the foundation of the
entire platform: [docs/COUNTING-PREDICTION-V18.md](docs/COUNTING-PREDICTION-V18.md)
· live API `/api/count18/heatmap` · lobby heat map auto-refreshes every
5 seconds.

> **Roadmap (not live): a smaller Qwen4 ~9B model, built into the
> platform as the counting engine's local narration/coaching runtime**
> — on the dealer's own laptop, next to Core + LND, optional and off
> by default. Exact math stays exact: every percentage is computed by
> the deterministic engine; the model only explains verified numbers,
> never generates them. No weights bundled or downloaded. Full plan,
> architecture, privacy, performance targets, fallback ladder, and
> proof gates: [docs/QWEN9B-COUNTING-ENGINE.md](docs/QWEN9B-COUNTING-ENGINE.md).


![status](https://img.shields.io/badge/status-v18.0.0%20final-brightgreen)
![license](https://img.shields.io/badge/license-MIT-blue)
![python](https://img.shields.io/badge/python-3.11%2B%20stdlib%20only-yellow)
![bitcoin](https://img.shields.io/badge/bitcoin-lightning-orange)
![nostr](https://img.shields.io/badge/nostr-NIP--07%2F46%2F55-purple)
![features](https://img.shields.io/badge/registry-350-f7931a)
![current](https://img.shields.io/badge/current-v19.0.0--beta%20Spectator%20Rail-8a2be2)
![tests](https://img.shields.io/badge/tests-286%20passed-brightgreen)
![codeql](https://img.shields.io/badge/CodeQL-0%20open%20%2F%2016%20closed-brightgreen)
![local-llm](https://img.shields.io/badge/local%20buildout-Qwen4--35B%20in%20Unsloth-orange)
![real-sats](https://img.shields.io/badge/real%20sats-LOCKED-red)

> **Status 2026-12-20: v19.0.0-beta Spectator Rail current · v18.0.0 latest final — counting + prediction engine live** on
> Genesis Table, GitHub and Pages — health version 19, registry 350 (v20 operator rehearsal kit + Issue #14 signet drill runbook, PR #63 merged 2026-12-20; live drill not run, real sats locked).
> Hi-Lo/KO/Omega II/Wong Halves, exact next-card odds, exact dealer
> distribution + EV, Illustrious 18, Kelly ramp, calibration scoring:
> [docs/COUNTING-PREDICTION-V18.md](docs/COUNTING-PREDICTION-V18.md),
> blind-tested on holdout shoes: [docs/COUNTING-BLIND-TEST-V18.1.md](docs/COUNTING-BLIND-TEST-V18.1.md) (58,500 predictions, Issue #12).
> Two feature hundreds define this game:
> **[100 self-sovereign features (v15): 79 live / 21 roadmap](#100-self-sovereign-features-v15)**
> and **[100 Bitcoin-only features (v17): 79 live / 21 roadmap (audit-corrected)](#100-bitcoin-only-features-v17)**.
> **Final release, no longer beta.** Real sats remain gated until the
> operator funds LND and passes the proof cycle; play sats everywhere. Core-fix proof:
> [docs/CORE-FIX-2026-12-16.md](docs/CORE-FIX-2026-12-16.m
>
> d).

## ⚡ EPIC UPDATE — 2026-12-20: a local LLM builds the arcade, Jarvis ships it

> **The buildout is now sovereign too.** A **local Qwen4-35B-A3B-GGUF model
> running in Unsloth Studio** (project **"21 Sats (frontend)"**, on the
> dealer's own laptop — no cloud model, no API bill, no third party in the
> loop) does the frontend buildout locally, around the clock. **Jarvis**
> (Joint-Ambient-Ready-Variance-Intelligence-System) runs the handshake on
> every pass: fetch the sandbox read-only → verify the hash against `main`
> (**never merge a copy that is not newer**) → fix/integrate → tests →
> branch + pull request + checks → merge only when green → publish
> website / GitHub / Discussions / Wiki / board → deploy Genesis → report
> proof **and** honest gaps. Automation never merges unattended; every
> GitHub write is a branch, a PR, and green checks.
>
> The contract between the two machines is
> [`STATUS.json`](STATUS.json) — states `working` / `ready_for_handover` /
> `blocked` / `idle`, canonical in the Unsloth sandbox, mirrored at repo
> root. No status file means **WATCH, never SYNC**. Protocol:
> [docs/UNSLOTH-GUI-HANDSHAKE.md](docs/UNSLOTH-GUI-HANDSHAKE.md) ·
> [docs/UNSLOTH-STATUS-SYNC.md](docs/UNSLOTH-STATUS-SYNC.md).
> At this update the local model's last verified state was **idle** after
> its full-house audit handover; a further GUI pass is **not** claimed
> done or deployed until it flips to `ready_for_handover` and passes the
> hash check — that restraint is the system working as designed.

### Where everything stands (verified 2026-12-21)

| Surface | Truth |
|---|---|
| Current build | **v19.0.0-beta Spectator Rail** · health version 19 |
| Latest final | **v18.0.0** — counting + prediction engine |
| Feature registry | **350** enumerated features |
| Tests | **286 passed** (problems v1-v20 audit, PR #137) |
| Code scanning | **CodeQL 0 open / 16 closed** |
| Main head at this update | `873ad88` (PR #148 amp AI-100 merged; amp 100/100/100 complete; counts bitcoin 79/21, sovereign 79/21, AI 0/100; no open PRs) |
| Open issues | **#14 only** — v20 sovereign operator signet drill, **not run yet** |
| Real sats | **🔒 LOCKED** — see the law below |

### Honest live vs roadmap counts (audit-corrected, never inflated)

| Hundred | Live | Roadmap |
|---|---:|---:|
| v19 Spectator | **84** | 16 |
| v16 Rail-side | **35** | 65 |
| v15 Sovereign | **79** | 21 |
| v17 Bitcoin-only | **79** | 21 |

### The December 19–20 ship chain (every one a PR, every one checked)

- **#49** local GUI at `/gui` · **#51** everywhere audit · **#53** GUI
  Wallet tab (faucet / ledger / withdraw; deposits honestly locked)
- **#56** Unsloth GUI handshake protocol · **#58** 24/7 STATUS.json sync
  · **#60** STATUS live reconcile
- **#62** full-house audit fixes (local model audited everything, HIGH:
  none; 219/219 tests) · **#63** Issue #14 exact signet drill runbook ·
  **#65** signet runbook published everywhere
- **#67** epic Dec 20 local-Qwen buildout · **#69** GUI link contrast
  · **#71** betting lockdown (244/244) · **#73** mirror cleanup —
  repo `gui.html` single source of truth · **#78** frontend polish
  (Deal dead-end on phase=done fixed) + Genesis proof + signet
  preflight, evidence screenshots in docs/assets/ · **#79**
  publish · **#81** STATUS idle — Pass 5 complete · **#82** publish
  · **#84** Pass 4 live signet drill readiness (Tor up, Core signet
  IBD ~79% header pre-sync, LND staged, deviations recorded) ·
  **#85** publish · **#87** signet Phase 2 watch (IBD 19.0% blocks
  @ 00:11:11Z, ETA ~00:47 UTC, deviation 2 closed, LND A/B
  commands ready for operator) · **#88** publish · **#91** signet
  Core SYNCED (336,099/336,099, IBD=false @ 01:25:20Z, LND A/B
  pre-flight verified; reconciles conflicted #90, closed
  superseded) · **#92** publish · **#95** HgX keyboard handover
  (evidence doc sec 8-9 exact LND A/B commands + faucet plan;
  reconciles conflicted #93, closed superseded) · **#97** handover
  publish · **#98** seamless pipeline (laptop → GitHub → website →
  Genesis one loop, one check tool, 253/253 tests) · **#100**
  seamless publish · **#101** STATUS idle ack (reconciles
  conflicted #96 onto current main, closed superseded; local Qwen
  idle, awaiting HgX/Jarvis paste) · **#103** STATUS idle ack
  publish · **#105** Dependabot docker/build-push-action 6→7
  (merged 250854a) · **#106** Dependabot
  actions/upload-pages-artifact 3→5 (merged e338c33).
  Dependabot **#107** docker/setup-buildx-action 3→4 and
  **#108** actions/deploy-pages 4→5 merged 2026-12-21 (`6c4496f` / `cece621`, checks 11/11 and 7/7);
  Pages deploy run #63 success; no open PRs remain.
  Issue #14 stays open, signet drill not run.
  · **#110** seamless
  handshake v2 no-intervention (STATUS mirror both files, stale
  working >2h detection, auto-handshake plan; only human gates =
  approval card / seeds / blocked-mainnet-funding; merged beb59b9,
  checks 10/10, 261/261 tests) · **#114** handshake v2 heavily documented everywhere (merged 9bbdbf4, checks 10/10; published #118) · **#115/#119** Qwen4 9B counting-engine roadmap, not live (reconciled) · **#116** GUI strategy-hint sidebar fix + switchTab guard + verification evidence (merged 435a689, checks 10/10) · **#117** v20 INSANE spec (packaged Qwen4 9B + 100 AI features, 0 live / 100 roadmap) · **#121** v20 Qwen training spec (opt-in local training, spec only) · **#125/#126/#128** Qwen4 9B counting-engine roadmap (not live) · **#130** GUI accessibility publish · **#131** STATUS idle sync — local Qwen synced through 7825de2, nothing new to push, awaiting paste (merged 66f13e8, checks 10/10) · **#134** versions 1→20 memory + platform architecture map by local Qwen (merged 348f0b5, checks 10/10; [docs/VERSIONS-1-20-MEMORY-ARCHITECTURE.md](docs/VERSIONS-1-20-MEMORY-ARCHITECTURE.md)) · **#137** problems v1→v20 audit by local Qwen: MED cashu withdraw exit-gate violation fixed (exits never gated, all 4 withdraw paths re-verified clean), LOW VERSIONS.md v11 stale row fixed, honest-count drift + website Registry 340 reported with exact fixes (merged 19a03e9, checks 14/14, 286 passed; [docs/PROBLEMS-V1-20-AUDIT.md](docs/PROBLEMS-V1-20-AUDIT.md)) · **#140** local Qwen/Unsloth coverage audit — every local-Qwen pass covered on GitHub + website (merged 7c7a6d9, checks 10/10) · **#141** honest-count recount + website Registry 350 + row-vs-header guard — bitcoin17 79/21, sovereign 79/21, rail16 35/65, spectator19 84/16 (merged 53c2864, checks 10/10) · **#142** coverage/honest publish · **#107/#108** Dependabot merged + **#144** publish (main 13365a8, no open PRs) · **#146** Unsloth triple-check every local-Qwen pass accounted (merged 6956d4b) · **#148** amp AI-100 complete — docs/FEATURES-100-AI.md 0 live / 100 roadmap, drift guard, 289 tests (merged 873ad88; counts corrected bitcoin 79/21, sovereign 79/21, not 87/83).

### 🔒 The real-sats law (unchanged, absolute)

**The entire and only way to play 21 Sats with real sats is to run a
Bitcoin node + LND Lightning. Absolutely no exceptions.** The dealer's
own Bitcoin Core (RPC verified) + LND (direct REST verified), locally —
no tip source, no hosted cashier, no mock, no config flag substitutes.
Deposits stay locked until LND is funded (today: 30,000 sats on-chain,
0 channels), inbound liquidity exists, and the 2,100-sat proof cycle
passes on the operator's word. **Exits are never gated.** Play sats are
fake, free, and never convert.

### Honest gaps (named before anyone has to find them)

- Issue #14 signet drill **Core SYNCED, handover staged
  (PR #95), drill not run**: blocks == headers == 336,099,
  IBD=false @ 2026-12-21T01:25:20Z, 10/10 onion peers; LND A/B
  pre-flight verified, not started — HgX keyboard start +
  lncli create + faucet (watch doc sections 8-9) and live
  drill evidence still gate v20.
- Genesis `/gui` deployed, but the dealer stack was down at last audit
  (funnel 502) — live `/gui` on Genesis is **not yet verified** until the
  manual Tor → Core → LND unlock → Docker routine runs.
- Binaries unsigned; physical iPhone / controller / Steam Deck
  tap-through still owed; protect-main ruleset awaits operator sudo
  confirmation; one rotated-key history purge still pending its push.

**HGX Arcade · HGX Engineering · Jarvis** — your keys, your node, your
table, your model.

## 🤝 Seamless handshake v2 — the build runs itself (2026-12-21)

**HgX never intervenes in routine passes.** The local
**Qwen4-35B-A3B in Unsloth Studio** builds on the dealer's laptop
24/7; **Jarvis** polls its `STATUS.json` + open PRs every 15 minutes,
verifies, merges only green PRs, publishes
GitHub/Discussions/Wiki/board/website, deploys Genesis
hash-verified, and reports proof plus honest gaps. Full reference:
[docs/SEAMLESS-PIPELINE.md](docs/SEAMLESS-PIPELINE.md) ·
[docs/UNSLOTH-GUI-HANDSHAKE.md](docs/UNSLOTH-GUI-HANDSHAKE.md) ·
[docs/UNSLOTH-STATUS-SYNC.md](docs/UNSLOTH-STATUS-SYNC.md) ·
tool `tools/seamless_pipeline.py` (schema `seamless-pipeline/2`).

- **STATUS mirror:** sandbox-root and repo-copy `STATUS.json` must be
  **identical** at every checkpoint; divergence is reported, newest
  `updated_utc` wins, re-mirroring is plan step one. Future
  timestamps (>5 min) are flagged as dishonest clocks.
- **Stale detection:** `working` checkpoint older than **2h** or
  `ready_for_handover` older than 12h = **STALE**, surfaced once
  with its age, nothing merged on stale evidence (the 2026-12-21
  full audit sat `working` ~12.5h; v2 catches that at 2h). `idle`
  never goes stale.
- **Auto-handshake plan:** green+clean PR → merge + publish +
  Genesis + report; conflicting → reconcile onto current main, close
  superseded; failing → fix on branch, **never merge red**; pending
  → wait silent; SYNC with no PR → verify/tests/secret-scan/PR.
  NO-CHANGE/WATCH/idle polls are silent.
- **Only three human gates:** (1) GitHub approval card (platform
  gate), (2) seeds/passwords at HgX's keyboard only, (3)
  blocked/mainnet/funding decisions. Everything else is automatic.
- **Proof:** PR #110 merged `beb59b9`, checks 10/10, **261/261
  tests** (+8); publish PR #112 merged `59c5d9b`. Honest limits: the
  tool is read-only and plans — the poll executes; it cannot
  checkpoint STATUS for Qwen, wake a sleeping Acer, or see work
  never written to STATUS/PRs; workflow-file PRs (#107/#108) still
  need the owner's UI merge (App 403, no `workflows` permission).
- **Real sats LOCKED** throughout: only dealer Bitcoin node (Core
  RPC verified) + LND (direct REST verified) locally, absolutely no
  exceptions; exits never gated; play sats fake.

## v19 Spectator Rail — delayed view, anti-collusion, replay

**100 spectator features: 84 live / 16 roadmap, honest** (Issue #13).
Watch on a **30-second delay** (15s operator floor) with the hole card
hidden: whitelist redaction means no shoe order, balances, tokens, or
raw pubkeys ever reach the rail, and rail bets show aggregate-only.
Settled hands **replay** step by step — upcard, hidden hole, seat
hands, dealer reveal, settlement — with the proof hash recomputed and
a sats-only share card. Rail etiquette: no pressure, exits open, do
not signal seated players. Guests spectate; invite-only tables hide
the rail; a signer only proves replay ownership. Lobby + table panels
with aria-live narration, colour+number totals, keyboard controls.
API `/api/spectator19/*` · docs
[FEATURES-100-SPECTATOR.md](docs/FEATURES-100-SPECTATOR.md).
Play sats fake. **Only way real sats run: dealer runs a Bitcoin node (Core RPC verified) + LND (direct REST verified) locally. No bypass, no cashier-only, no public-tip, no mock.**

## Call for frontend contributors - help fix the front end

**Fork it, fix one surface, open a PR.** The table, lobby and Pages site are vanilla HTML/CSS/JS with no build step, and the overhaul is sliced into mentored slices (first four completed in-house 2026-12-18, see [frontend fixes](docs/FRONTEND-FIXES-2026-12-18.md)): [#26 design tokens](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/issues/26), [#27 aria-live + focus](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/issues/27), [#28 heat-map narrow screens](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/issues/28), [#29 lobby empty/loading/error states](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/issues/29). Start with [docs/FRONTEND-OVERHAUL.md](docs/FRONTEND-OVERHAUL.md) (architecture, API contracts, design system) and [CONTRIBUTING](CONTRIBUTING.md); ask in [Discussions](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/discussions) before a large change.  **Recognition, honestly:** merged contributors are credited by name/handle in the PR, release notes and a Discussions shout-out, and get a real review with mentoring on the slice. **Bounty, honestly:** there is currently **no cash or sats bounty fund and no payment is promised** for these issues - please do not start work expecting one. If the operator ever funds a bounty, the amount, currency and acceptance terms will be written on that issue *before* work begins. Play sats only; real sats stay gated (see below). Backend Bitcoin/Lightning/Nostr roadmap work continues in parallel ([#14](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/issues/14)); v19 spectator rail ([#13](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/issues/13)) shipped 2026-12-18.

## Contents

- [Play now](#play-now)


## Project status & every GitHub menu (updated 2026-12-20)

No blank tabs, no ignored menus — start anywhere:

- **Code** (this page) — README front door; deep reference in [`docs/`](docs/), art in [`assets/`](assets/)
- **[Issues](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/issues)** — seed work #11–#15, each with acceptance criteria and a dated status comment
- **[Pull requests](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/pulls)** — Dependabot + docs PRs reviewed for CI, diff, and risk before merging; risky majors are held on their PR with the reason and the unblock path
- **[Discussions](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/discussions)** — Announcements, Q&A, Ideas, Show and tell
- **[Actions](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/actions)** — CI, CodeQL, Pages, and Release workflows
- **[Projects](https://github.com/users/basementjarvisunleashed-a11y/projects/2)** — Roadmap & Release Board (Todo / In Progress / Done, kept honest)
- **[Wiki](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/wiki)** — guided tour: Getting Started, Counting, Heatmap, Responsible Play, FAQ, Glossary, Frontend Overhaul (14 pages)
- **[Social preview](https://basementjarvisunleashed-a11y.github.io/21-sats-lightning-blackjack/21-sats-social-preview.png)** - repo Settings preview + website og:image/twitter:image; announcement in [Discussions #22](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/discussions/22), audit in [#11](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/issues/11)
- **[Frontend overhaul](docs/FRONTEND-OVERHAUL.md)** - fork/fix readiness: architecture, API contracts, design system; completed first slices [#26](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/issues/26)-[#29](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/issues/29); start at [CONTRIBUTING](CONTRIBUTING.md)
- **Backend Bitcoin roadmap continues** - [#14 Sovereign operator](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/issues/14) + [#13 Rail side](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/issues/13); 79 live / 21 roadmap, only way real sats run is dealer Bitcoin node (Core RPC verified) + LND (direct REST verified) locally - absolutely no exceptions
- **[Security](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/security)** — private vulnerability reporting, Dependabot, CodeQL, secret scanning (see [`SECURITY.md`](SECURITY.md))
- **[Releases](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/releases)** — versioned downloads

**Latest maintenance (2026-12-18):** v18.1 blind-test re-run landed (#32, closes #12): 58,500 holdout predictions, seven systems with 0 count mismatches, heatmap cells scored (rank Brier 0.918912 vs 0.923077 base), EV/Kelly reported straight as not validated — [docs/COUNTING-BLIND-TEST-V18.1.md](docs/COUNTING-BLIND-TEST-V18.1.md), announced in [Discussions #33](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/discussions/33). Dependabot holds cleared with proof, not vibes: #31 added a Python 3.12/3.15 CI matrix, a docker smoke job (build + run + `/api/health`), and a release dry run mirroring release.yml artifact names/paths; then #17 merged download-artifact 4 -> 8 paired with upload-artifact v7 (`merge-multiple: false` pinned), and #18 merged python 3.12-slim -> 3.15-slim with release `python-version` aligned to 3.15. Each merged PR passed 14/14 checks.

**Previous maintenance (2026-12-17):** Dependabot #16–#21 reviewed end to end — CI-exercised / Node-24-only majors merged with CI re-verified on `main`; untested risky majors held with reasons. Seed issues #11–#15 worked/commented and the project board updated. Full summary is posted in Discussions.
- [Run it yourself (60 seconds)](#run-it-yourself-60-seconds)
- [100 self-sovereign features (v15)](#100-self-sovereign-features-v15)
- [100 Bitcoin-only features (v17)](#100-bitcoin-only-features-v17)
- [v18: counting + prediction engine](#v18-counting--prediction-engine)
- [v14: 90s arcade × modern app](#v14-90s-arcade--modern-app)
- [The platform (v11)](#the-platform-v11)
- [Discussions](#discussions)
- [Money rails](#money-rails)
- [Identity](#identity)
- [Proof](#proof)
- [Host your own table](#host-your-own-table)
- [Formats, controllers + Steam Deck](#formats-controllers--steam-deck)
- [Docs](#docs) · [docs index](docs/README.md) · [website](website/index.html)
- [License](#license)

## Play now

- **World lobby (games list first):** https://hgx.tailde0a74.ts.net/
- **Genesis Table (blackjack):** https://hgx.tailde0a74.ts.net/blackjack
- **Unsloth GUI handshake:** every local-LLM GUI pass ships via [docs/UNSLOTH-GUI-HANDSHAKE.md](docs/UNSLOTH-GUI-HANDSHAKE.md) — fetch, verify, fix, PR, merge, publish everywhere, Genesis deploy
- **Seamless pipeline:** laptop → GitHub → website → Genesis in one loop — 15-minute STATUS/PR poll (silent on no-change), one check (`tools/seamless_pipeline.py`) for laptop decision, website anchor/law/footer, Genesis hash, secret scan, and a generated Discussions/Wiki/board/Pages publish checklist ([docs/SEAMLESS-PIPELINE.md](docs/SEAMLESS-PIPELINE.md))
- **Unsloth 24/7 status sync:** Unsloth runs 24/7 locally; Jarvis fetches its sandbox `STATUS.json` + hash manifest, builds a status profile, and syncs only on ready + changed ([docs/UNSLOTH-STATUS-SYNC.md](docs/UNSLOTH-STATUS-SYNC.md), `tools/unsloth_status.py`). Live since 2026-12-20: sandbox file maintained by the local LLM (idle at last fetch, NO-CHANGE vs main), published mirror at repo-root [`STATUS.json`](STATUS.json) on main (`0f6fa3f`)
- **Alternative GUI table:** `/gui` (single-file `gui.html` with Wallet tab — faucet/ledger/withdraw, responsible-play panel; same API + HttpOnly-cookie auth; play sats fake, real sats only via dealer Bitcoin node + LND locally — absolutely no exceptions)
- **Genesis Table over Tor:** http://2fjt3w2qmdkerrmssfd6sicix3gnnaq4vhz7du7sry4j3wz2bj4yitid.onion/blackjack
- **Play straight off GitHub (offline, play sats):**
  [`play-offline.html`](play-offline.html) — download it and open it in
  any browser, or load the raw file:
  https://raw.githubusercontent.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/main/play-offline.html
  (save it locally first; browsers serve raw HTML as text). A GitHub
  Pages workflow (`.github/workflows/pages.yml`) publishes the static
  play page when Pages is enabled in repo settings.

The Genesis Table is live while its dealer's laptop + node are up —
that is the point: no central casino server, ever.

## Run it yourself (60 seconds)

```bash
git clone https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack.git
cd 21-sats-lightning-blackjack
docker compose up -d --build
# open http://localhost:2121        <- HGX Arcade games lobby
# blackjack table: http://localhost:2121/blackjack
```

No Docker? Pure Python standard library, zero dependencies:

```bash
python3 server.py
# open http://localhost:2121
```

You get the full platform immediately: lobby-first games catalog,
NIP-07 login (guest fallback), dealer node status, hosted-tables
registry, and 21 Sats Lightning Blackjack — **Play Solo vs Dealer**
instantly (one player, no waiting for seats) or five-seat
multiplayer, dealer stands on all 17s, blackjack 3:2, double, split, surrender, insurance,
six side bets with published RTP, rail betting, tips + Wall of Fame,
history waitlist, flex posts to X/Nostr, comments, standings, and
SHA-256 proof for decks, hands and payments, every round named after
its block height.

## 100 self-sovereign features (v15)

<!-- v15: every claim below maps to code or a labelled roadmap item. -->

**Why:** the point of 21 Sats is to incentivize everyone to run
their own Bitcoin node + LND + Nostr. These 100 features are that
incentive, built into the game and platform: 10 categories × 10,
**79 live / 21 roadmap**, honest count — roadmap is designed and
documented, never claimed live. Full list with per-feature status
and endpoints: [docs/FEATURES-100-SOVEREIGN.md](docs/FEATURES-100-SOVEREIGN.md).
Live API: `GET /api/sovereign` (filter `?category=&status=`).

| Category | What it means | Examples (live) |
|---|---|---|
| **Node** | Your Core is the referee | own-Core node-check gates real sats, block-height-named games, Tor-first onion table, node health score, halving/supply clock, fee planner |
| **Lightning** | Your LND is the cashier | own-LND real-sats lock, channel planner (reserve + minimum + fee), watchtower + BTCPay + LNbits self-host, inbound-liquidity planner, BOLT11 parser |
| **Custody** | Your keys never leave you | seed never asked/recorded, watch-only xpub accounting, CLTV/CSV timelock calculator, address checker, backup checklist, proven key-rotation runbook |
| **Nostr** | Your identity is your keypair | NIP-07 + NIP-46 bunker login, guest→npub migration, signed standings/proofs, own strfry relay, NIP-58 badges, gift-wrapped DM invites, zaps/nutzaps |
| **Proof** | Don't trust, verify | SHA-256 committed shoe, hand + payment hash chains, standalone chain verifier, editable client seed, published side-bet RTP, quality audit score |
| **Privacy** | No KYC, no tracking | guest play, no third-party trackers, onion access, operator privacy grade, Cashu ecash, own Fedimint federation, data export/delete |
| **Self-host** | Run it anywhere | one-command install, Docker/GHCR, EXE/ZIP/macOS/Linux/extension builds, installable PWA, Steam Deck + controllers, offline play, health badge |
| **Community** | Reputation you own | operator quality/health/uptime score, score-ranked lobby registry, sovereignty ladder + score, bug bounty in sats, donations to development only, federated lobbies |
| **Safety** | Degen responsibly | deposit/loss/wager limits, time-out/self-exclusion (exits never blocked), reality check, gambling help lines in-game, bet caps + timer, anti-collusion audit |
| **Future-proof** | Built to outlast us | honest quantum roadmap, address hygiene, export-manifest hashing, thesis manifesto in this README |

**Sovereignty ladder:** Guest → Verifier → Player → Node runner →
Dealer → Guardian → Builder (`GET /api/sovereign/ladder`, personal
score at `/api/sovereign/score`). Every rung is a reason to spin up
more of your own stack.

**Roadmap (21, labelled not live):** hold-invoice escrow, multisig
treasury, BOLT12, PSBT/hardware signer, DLC settlement, reproducible
+ signed releases, CoinJoin/silent payments, Miniscript/Ark/RGB/
BitVM/covenants, pruned/satellite/mesh paths, gitleaks CI.

## v18: counting + prediction engine

Actively guess the next card — with exact math, not magic. Seven counting
systems (Hi-Lo, KO with pivot/key count, Omega II + Hi-Opt II with ace
side counts, Zen, Mentor, Wong Halves) with published BC/PE/IC, running + true count, penetration, exact remaining
composition, exact next-card rank/suit/class probabilities, exact dealer
final-total distribution and stand/hit/double EV by recursion over the
remaining shoe, exact insurance EV, Illustrious 18 + Fab Four deviation
indices, Kelly bet ramp, Brier/log-loss calibration scoring, training
drills and a shoe-tracking tape. Lobby shoe tracker included.
Full write-up: [docs/COUNTING-PREDICTION-V18.md](docs/COUNTING-PREDICTION-V18.md)
· API: `/api/count18/analyze?seen=2s,3h,4d,5c,6s&hand=10,6&dealer=10`.
Honest limit: the best single-rank guess is usually under 10% — counting
shifts odds at the margins, it does not see the future.

## 100 Bitcoin-only features (v17)

**Why:** make this the only blackjack game that is truly only
Bitcoin — self-sovereign, completely open source for life, no
middleman, all verified — and lock in the Bitcoin ecosystem so the
game scales forever as Bitcoin scales. 10 categories × 10,
**79 live / 21 roadmap (audit-corrected)**, honest count. Full list:
[docs/FEATURES-100-BITCOIN-ONLY.md](docs/FEATURES-100-BITCOIN-ONLY.md).
Live API: `GET /api/bitcoin17` (`/denomination /supply /scale
/verify /no-middleman /ecosystem`).

| Category | What it means | Examples (live) |
|---|---|---|
| **Bitcoin-only** | Sats are the only unit | sats-only denomination, no fiat balances/pricing, no altcoins, no stablecoins, play vs real sats clearly separated, 21,000 free play sats |
| **Node** | Your Core verifies everything | dealer runs own Core, sync gate for real sats, block-height games, mempool tip in proof, Tor peering, pruned-node path, one-command stack |
| **Lightning scale** | Your LND settles | own LND, Lightning deposits, withdrawals never gated, channel + inbound planners, watchtower client/server, BOLT11 parser |
| **Custody** | No one holds your coins | seed never asked, watch-only BTCPay, Sparrow cold path, multisig + timelock designs, Cashu mint + Fedimint self-host |
| **Verification** | Every hand provable | committed shoe, hash-chained hands/payments, signed Nostr settlements, proof-verify endpoint, signed registry heartbeat, open RTP tables |
| **Open source forever** | Free for life, forkable | MIT, public from day one, every version accessible, fork-your-own-table rights, stdlib-only core, public Docker + all-platform releases |
| **No middleman** | No casino in the middle | no central registry (any table is a registry), guest play no account, Nostr-key identity, direct Lightning settlement, operator is the house, no platform rake, onion access |
| **Ecosystem** | The whole Bitcoin stack | BTCPay, LNbits, RTL, Cashu, Fedimint, Nostr relay/strfry, Bisq/Sparrow companion docs |
| **Scaling** | Grows as Bitcoin grows | stateless spectator rail, federated registries, table sharding by operator, published load targets, health/quality scores, Lightning routing path |
| **Future-proof** | Ready for what's next | honest quantum roadmap, address hygiene, RGB-refusal policy (Bitcoin only means Bitcoin only), 100-year open-source charter |

**Roadmap (21, labelled not live):** hold-invoice escrow, BOLT12,
PSBT/hardware signer, reproducible + signed releases, DLC, Ark,
silent payments, Miniscript, covenant vaults, BitVM,
satellite/mesh, post-quantum migration triggers, prediction-market
scale.

Registry 350 (`GET /api/features`), health version 19. Real sats
remain gated until LND funding + proof cycle; play/fake sats now.

## v14: 90s arcade × modern app

Insert coin. Neon marquee, cabinet bezel, CRT scanlines (toggle, persisted),
attract mode, VS DEALER splash, hi-score table, chiptune bleeps (**muted by
default**), combo popups — fused with a modern smooth app: 60fps transforms,
spring easing, one-thumb dock, plain words, reduced-motion/contrast respect.
**100 GUI improvements**, each registered in `GET /api/features`
(`gui14_001`–`gui14_100`, 317 live features total) and documented in
[docs/GUI-100.md](docs/GUI-100.md). Lobby + table + iPhone/iPad + website.

**v14.1 Steam-style library lobby + widgets:** top nav, games sidebar (favorites/search/categories), hero banner, giant green PLAY, last played/play time, Activity/Friends/Notes/Achievements panels, plus simple lobby + widgets: one hero, one next step, big PLAY SOLO / PLAY AT THE TABLE buttons, and every advanced feature as a plain-words widget card you can drag, resize, hide, and collapse — layout saved on your device. Design standard: [docs/DESIGN.md](docs/DESIGN.md). See [docs/PLATFORM.md](docs/PLATFORM.md#lobby-widgets-v141--simple-front-door-advanced-dashboard).

### Subsections
- **Start:** insert-coin screen once per session, skippable, never blocks `?solo=1`
- **Cabinet:** marquee chase lights, bezel, coin-door credit plate
- **Sound:** WebAudio chiptune, toggle persisted, off until you turn it on
- **Scores:** HI-SCORE dock button reads live standings; your record is yours
- **Access:** keyboard Enter/Esc, focus rings, ARIA, 48px tap targets

## Discussions

Questions, ideas, show-and-tell and announcements live in GitHub Discussions
(seed posts + categories in [DISCUSSIONS.md](DISCUSSIONS.md)). Bugs go to
Issues; security reports follow [SECURITY.md](SECURITY.md) — never public.

## The platform (v11)

Stable URL scheme — adding a game is data, not redesign:

| URL | What |
|---|---|
| `/` and `/lobby` | HGX Arcade games lobby (identity → node → games → hosted tables) |
| `/blackjack` (alias `/table`) | 21 Sats Lightning Blackjack |
| `/gui` (alias `/gui.html`) | Alternative single-file GUI table (local frontend build, 2026-12-19) |
| `/<game>` | future games (Poker, Roulette, Dice are catalogued coming-soon) |
| `/api/games` | games catalog (catalog-driven lobby) |
| `/api/features` | feature-parity matrix + 172-feature registry |
| `/api/registry/games` | hosted tables, public + private |
| `/api/health`, `/status`, `/api/metrics` | health + metrics |
| `/offline`, `/manifest.webmanifest`, `/sw.js` | PWA + offline play |

- **Platform spec:** [docs/PLATFORM.md](docs/PLATFORM.md) — how to add
  a future game (catalog entry, `/<game>` route, shared NIP-07
  identity, sats rails, proof chains, registry `game_id` announce,
  feature-parity requirement, run on your own laptop/node/LND).
- **Game SDK:** [docs/SDK.md](docs/SDK.md) ·
  plugin manifest schema at `GET /api/plugins/schema`.
- **172 features, all live:** [docs/FEATURES-100.md](docs/FEATURES-100.md)
- **100 self-sovereign features (79 live / 21 roadmap, honest):** [docs/FEATURES-100-SOVEREIGN.md](docs/FEATURES-100-SOVEREIGN.md) — API `/api/sovereign`
  — the v10 hundred plus the v11 Tier-1 pack below.
- **100 AI features (0 live / 100 roadmap, honest — v20 spec only, audit gate first):** [docs/FEATURES-100-AI.md](docs/FEATURES-100-AI.md)
- **Feature parity:** every feature works in ALL settings —
  anyone + invite (invited), guest + NIP-07, play + real sats,
  local + world (funnel/onion), lobby + table. The matrix is live at
  `GET /api/features`; honest gates only (real sats need the dealer
  node PASS + liquidity, invite play needs a redeemed invite, fedi
  guardians are trusted npubs, proof stays public in private games).
- **Testing:** [docs/TESTING.md](docs/TESTING.md) — suite counts,
  coverage areas, fresh-clone boot verification. CI runs the suites
  on every push (`.github/workflows/ci.yml`).


### v13 iPhone + iPad + website

Installable PWA masterpiece: PNG icon/splash set, Add to Home Screen
coach, safe-area hardening, one-thumb iPhone table, iPad split-view
table + lobby grid, offline shell v2 (/api never cached), one-time
session handoff Safari<->installed app, NIP-46-first iOS identity,
Web Push + badging + wake lock (installed app + HTTPS only),
design-matched website, Capacitor shell in `capacitor/` +
[docs/IOS.md](docs/IOS.md) with honest App Store gates (5.3.4).
172 live features, 151 tests.

### v12 NOSTR release

Relay layer + NIP-44 v2 (stdlib), all-signer login (NIP-07 / NIP-46
bunker / NIP-55 Android / read-only npub), kind-0 profiles + follows,
registry over relays (kind-30078 + NIP-89 handler), NIP-58 badges,
standings/proof events, NIP-17/59 gift-wrapped DM invites, NIP-53
live table chat, NIP-57 zaps + NIP-61 nutzaps with honest gates,
NIP-38 presence, NIP-98 HTTP auth, live compliance matrix at
`GET /api/nostr`. Full spec: [docs/NOSTR.md](docs/NOSTR.md).

### v11 Tier-1 table pack

Patterns from the best blackjack platforms, mapped to Bitcoin — no
copied assets, text or branding; mechanics only. All sats, NIP-07 +
guest, dealer laptop/Core/LND, SHA-256 proof, open source,
all-settings parity (anyone/invite-invited, guest/NIP, play/real with
honest gates, local/world).

1. **Multi-hand solo (1–5 hands)** vs the dealer, per-hand bets,
   CLEAR / UNDO / DOUBLE-all bet controls, REBET and 2x REBET
   (`POST /api/solo/deal {hands:[bets]}`, single-bet back-compat).
2. **Speed:** pre-decision queue, auto-decisions (auto hit/stand/
   insurance), basic-strategy autopilot (same engine as the hint),
   published honest decision on timeout (stand 12+, hit ≤11, decline
   insurance), **DEAL NOW** to skip the betting wait.
3. **Infinite shared hand:** unlimited players, one shared starting
   hand, each player's own bet and decisions settled vs the dealer.
4. **Limit tiers + variants:** tiers 21 / 210 / 2,100 / 21,000 sats
   (max = 1000× tier), variants classic / speed / infinite / salon —
   dealer-set, announced to the lobby, shown on lobby cards and in
   `/api/games`.
5. **Extra side bets:** Any Pair, Hot 3, Bust It, Dealer Pair beside
   Perfect Pairs + 21+3, with **computed RTP/edge published** at
   `GET /api/odds` and in the table odds panel (exact fresh-6-deck
   enumeration; infinite-deck recursion for Bust It, stated).
6. **Live stats HUD + 200-round history:** round slugs, dealer
   totals, streaks, hot/cold ranks, win-rate; click a hand to replay
   it and verify its hash-chain proof.
7. **Provably-fair drawer + editable client seed** per player feeding
   the shuffle entropy automatically every shoe.
8. **Solo autoplay:** N hands, base bet, on win/loss reset or +x%,
   stop on profit/loss/balance/count — caps mandatory, runs
   server-side, responsible limits still apply.
9. **Responsible play:** deposit/loss/wager limits (sats, rolling
   day/week/month; decrease instant, increase delayed 24h), reality
   check (time + net), session timer, time-out/self-exclusion,
   dashboard — enforced in bet and deposit paths; exits never gated.
10. **VIP/XP + rakeback:** edge-weighted XP, levels/titles, rakeback
    as a % of theoretical edge back to balance, 30-minute claim
    timer, dealer-funded promo pool with a hash-chained public ledger
    (claims pay only while the pool covers them — no fake money).

Registry then: 172 live features. Current registry: **350 live features**
(`GET /api/features`), health version **18** (v18 counting/prediction; v15 sovereign + v16 rail + v17 Bitcoin-only carried).

## Money rails

Play sats and real sats are separate ledgers. Real sats move through
the dealer's own infrastructure only:

- **Lightning** via the dealer's LNbits cashier wallet on their LND.
- **Cashu** bearer ecash (full BDHKE, melt deposit / mint withdrawal).
- **Fedimint** gateway Lightning leg (when the dealer runs gatewayd).

Real-sats play is gated by the dealer node check: the dealer must
prove they run Bitcoin Core + LND locally. Withdrawals and exits are
never gated. Rake-free: the house takes no cut of rail bets or tips.

## Identity

NIP-07 first (Alby, nos2x, any signer), guest fallback. Balances
follow your npub; guest balances migrate to your npub once when you
connect. Login in the lobby carries straight to the table. No
accounts, no passwords, no email. Settled hands, flexes and round
proofs publish to Nostr relays from the table's own key.

## Proof

Decks are SHA-256-committed before the first card, shuffled with
multi-party entropy (server commitment + player/guest seeds + Bitcoin
block hash), and revealed at reshuffle for recomputation. Hand and
payment histories are hash-chained. Anyone — player, guest, viewer —
can verify at `/api/proof`, `/api/proof/verify-chain`, and in the
table's Proof tab, in public and private games alike.

## Host your own table

Anyone can host a private or public game on their own laptop and
announce it to lobbies (signed Nostr kind-30078 heartbeat, `game_id`
included). See [docs/DEPLOY.md](docs/DEPLOY.md) for VPS + Caddy, Tor
onion, and Tailscale Funnel exposure, and `.env.example` for every
setting. Per-game anyone/invite access, hashed invites, dealer node
attestation, and an in-game Fedimint founding wizard (4 trusted
guardians, 3-of-4) are built in.

## Formats, controllers + Steam Deck

Open source (MIT) in every format — full matrix and honest gates in
[docs/PACKAGING.md](docs/PACKAGING.md):

- **Play now, no install:** Pages website (fake sats), Genesis Table
  lobby/solo, Tor onion, or `play-offline.html` from the repo.
- **Run your own:** source (`python3 server.py`, stdlib only),
  `./install.sh`, or Docker (`docker compose up -d --build`).
- **Packaged builds (published):** GitHub Releases carry Windows
  EXE/ZIP, macOS and Linux binaries, a browser-extension ZIP
  (`extension/`, MV3, load-unpacked) and a Docker/GHCR image —
  latest [v18.0.0](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/releases/tag/v18.0.0)
  (v15–v17 beta releases also published, kept for history). Binaries are unsigned
  (SmartScreen/Gatekeeper warnings) and
  play-sats-only by default. iPhone/iPad/Android: installable PWA
  (no App Store / Play Store build claimed).
- **Controllers:** Gamepad API, auto-detected with on-screen prompts —
  Xbox, PlayStation DualShock/DualSense, Switch Pro/Joy-Con, Logitech,
  Steam Deck. D-pad/stick navigate, confirm presses the focused pill,
  back opens/closes the menu, top button = BET/DEAL, triggers adjust
  the bet. Touch/mouse/keyboard always work too.
- **Steam Deck:** 1280x800 layout fits one screen, touch + gamepad
  work; play the Pages/Genesis link with zero install, or add your
  own local table as a Non-Steam Game (steps in
  [docs/PACKAGING.md](docs/PACKAGING.md#steam-deck--every-screen)).
  No AppImage/Flatpak yet.

## v18.0.0 final — play sats now, only way real sats run is dealer Bitcoin node (Core RPC verified) + LND (direct REST verified) locally - absolutely no exceptions

**Play on the website with fake (play) sats:** https://basementjarvisunleashed-a11y.github.io/21-sats-lightning-blackjack/ — embedded playable table, no real sats. Live Genesis Table: https://hgx.tailde0a74.ts.net/blackjack?solo=1

## Docs

[Packaging/formats/controllers/Deck](docs/PACKAGING.md) ·
[Self-host](docs/SELF-HOST.md) · [API](docs/API.md) · [Architecture](docs/ARCHITECTURE.md) ·
[Deploy](docs/DEPLOY.md) · [Platform](docs/PLATFORM.md) ·
[SDK](docs/SDK.md) · [100 sovereign](docs/FEATURES-100-SOVEREIGN.md) ·
[100 Bitcoin-only](docs/FEATURES-100-BITCOIN-ONLY.md) · [100 AI](docs/FEATURES-100-AI.md) · [v11 features](docs/FEATURES-100.md) ·
[Testing](docs/TESTING.md) · [Transparency](docs/TRANSPARENCY.md) ·
[Versions](docs/VERSIONS.md) · [Changelog](CHANGELOG.md) ·
[Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) ·
[Support](SUPPORT.md) · [Code of Conduct](CODE_OF_CONDUCT.md)

Every version v1–v18 stays accessible by commit/zip — see
[docs/VERSIONS.md](docs/VERSIONS.md). History is append-only.

## License

MIT — see [LICENSE](LICENSE). Copyright HGX Engineering.

**HGX Arcade · HGX Engineering · Jarvis**
Jarvis — Joint-Ambient-Ready-Variance-Intelligence-System · X @BasementJarvisU · @hgxengineering

@basementjarvisu · basementjarvisunleashed@gmail.com
![21 Sats Lightning Blackjack - HGX Arcade](assets/banner.svg)


> **Latest:** PR #157 merged 49b7a39 — overnight loops 4-9 (Acer aa2f832): logger, replay guards, count18 fuzz, a11y guard, 319 tests. Counts 79/21, registry 350, real sats LOCKED node+LND only.


## Final Loop10 — PR #161 merged

**PR #161 merged d04e32e** — Loop10 final guard: counting18 non-finite/overflow (322 tests, 10 checks passed). Rejects bool/NaN/inf/negative/non-finite inputs before math; overflow-safe shoe/bet. Final HGX update (#160), published to Discussions, Wiki, project board and Pages. Real sats gated; play sats now.
