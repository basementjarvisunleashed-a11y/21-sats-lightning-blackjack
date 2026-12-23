
## Seed: Sovereignty wiring gaps 1-4 — PR #151 merged b30b46c
Acer 46aa659 recreated, counts 79/21, real sats LOCKED node+LND only.
# GitHub Discussions — HGX Arcade

Community home for 21 Sats Lightning Blackjack / HGX Arcade.
Repo: https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack

## Status (verified 2026-12-21 America/Toronto)

Discussions are enabled on the repo and the seed posts below are live
on the Discussions tab (Announcements / Q&A / Ideas / Show and tell).
This file remains the canonical seed text for re-posting or for a fork.


## Seed — Announcements: "Amp 100/100/100 complete — PR #148 merged"
PR #148 merged 873ad88. 100 AI features documented 0 live / 100
roadmap (docs/FEATURES-100-AI.md, v20 spec only), drift guard in
CI, 289 tests. Honest counts: bitcoin 79/21, sovereign 79/21,
rail 35/65, spectator 84/16, AI 0/100. Real sats LOCKED — dealer
Bitcoin node + LND locally only, exits never gated.
HGX Arcade · HGX Engineering · Jarvis
@basementjarvisu · basementjarvisunleashed@gmail.com

## Categories

| Category | Format | For |
|---|---|---|
| Announcements | Announcement | Releases (v14, v15…), Genesis Table status |
| Q&A | Question / answer | Help running your own table, node/LND, Nostr signers |
| Ideas | Open-ended | New games, GUI, features — Bitcoin/Nostr mapped |
| Show and tell | Open-ended | Your table, your cabinet, your hi-score |
| General | Open-ended | Everything else arcade |

## Seed post 1 — Announcements: "v14 is live: 90s arcade × modern app"

Insert coin. HGX Arcade v14 ships 100 GUI improvements: neon marquee,
cabinet bezel, CRT scanlines (toggle), insert-coin start screen, attract
mode, VS DEALER splash, hi-score table, chiptune bleeps (muted by default),
combo popups — fused with a modern smooth app (60fps, spring easing,
one-thumb, plain words, reduced-motion respect). 272 live features,
registered at `/api/features`, documented in `docs/GUI-100.md`.

Play: https://hgx.tailde0a74.ts.net/ · Solo: `/blackjack?solo=1`
Run your own: `docker compose up -d --build` → http://localhost:2121
Bitcoin only, sats only, MIT, your keys, your node.

## Seed post 2 — Q&A: "How do I run my own table? (start here)"

Clone, `docker compose up -d --build`, open http://localhost:2121.
Play sats work immediately, guest or Nostr (NIP-07/46/55/read-only).
Real sats need your own Bitcoin Core + LND + Lightning liquidity —
the dealer node check gates them honestly; exits are never gated.
Ask below with your OS, Docker/Python version, and `/api/health` output
(no keys, seeds, macaroons or xpubs — ever).

## Seed post 3 — Ideas: "What game joins the arcade next?"

Blackjack is live; Poker/Roulette/Dice are catalogued coming-soon.
Propose games that start with NIP + Bitcoin, run off the dealer's
laptop/node/LND, are provably fair, and keep feature parity across
guest/NIP, anyone/invite, play/real, local/world. See docs/PLATFORM.md
and docs/SDK.md before proposing — then pitch mechanics, not branding.

## Seed post 4 — Show and tell: "Show us your cabinet"

Post your table: lobby screenshot, hi-score, node setup, onion/funnel
address if public. Genesis Table runs on a laptop in Toronto over
Tailscale Funnel + Tor. Yours can run anywhere Bitcoin runs.

## Seed post — Announcements: "v19 spectator rail is live (Issue #13)"

👀 **v19 Spectator Rail: 100 spectator features, 84 live / 16 roadmap.**
Watch on a 30-second delay with the hole card hidden — anti-collusion
by construction (no shoe order, balances, or identities leak; rail
bets aggregate-only). Settled hands replay step by step with the proof
hash recomputed, plus a sats-only share card. Rail etiquette: no


pressure, exits open, do not signal seated players. Guests spectate;
a Nostr signer only proves replay ownership. Docs:
docs/FEATURES-100-SPECTATOR.md · API `/api/spectator19`.
Play sats fake; real sats gated. Your keys. Your node. Your table.

## Seed post — Announcements: "Unsloth GUI handshake — standing protocol"

🤝 **The local LLM makes the GUI; Jarvis does the handshake.** Every
frontend pass built in Unsloth Studio on the operator laptop now goes
through one standing protocol: fetch from the Acer sandbox, verify
against main (no merge if not newer — no regressions), fix integration
bugs, PR + merge after all checks, publish website/GitHub/Discussions/
Wiki/board, deploy Genesis, report proof + honest gaps. Protocol:
docs/UNSLOTH-GUI-HANDSHAKE.md. Real sats unchanged: only way is dealer
Bitcoin node (Core RPC verified) + LND (direct REST verified) locally,
absolutely no exceptions; exits never gated; #14 live signet drill
still gates real sats.

## Seed post — Announcements: "Unsloth 24/7 status sync — Jarvis fetches the profile"

🔄 **Unsloth runs 24/7; Jarvis fetches the status profile.** The local
LLM maintains one STATUS.json in its sandbox (working /
ready_for_handover / blocked / idle); Jarvis fetches it read-only with
a SHA-256 manifest, builds a status profile, and decides: NO-CHANGE
(silent), WATCH (still working — never merge half-written work), SYNC
(ready + hash changed + gui differs from main → full handshake PR),
BLOCKED/STALE (surfaced, never guessed). Tool:
tools/unsloth_status.py; design: docs/UNSLOTH-STATUS-SYNC.md. Real
sats unchanged: only way is dealer Bitcoin node (Core RPC verified) +
LND (direct REST verified) locally, absolutely no exceptions; exits
never gated; #14 live signet drill still gates real sats.

## Seed post — Announcements: "STATUS.json is live — status-sync loop closed"

✅ **STATUS.json is live on GitHub main (`0f6fa3f`, 2026-12-20).** The
local LLM in Unsloth now maintains STATUS.json in its sandbox
(working / ready_for_handover / blocked / idle); Jarvis fetched it
read-only, validated the schema, and profiled NO-CHANGE — sandbox
gui.html exactly equals main, so correctly nothing merged. The
repo-root STATUS.json on main is the published mirror; the canonical
merge signal remains the sandbox file + hash manifest Jarvis fetches.
Next GUI pass flips working → ready_for_handover and the handshake
runs: verify, fix, PR, merge after checks, publish everywhere.
Design: docs/UNSLOTH-STATUS-SYNC.md. Real sats unchanged: only way is
dealer Bitcoin node (Core RPC verified) + LND (direct REST verified)
locally, absolutely no exceptions; exits never gated; #14 live signet
drill still gates real sats.

## House rules

- No seeds, private keys, macaroons, xpubs, or passwords — ever, anywhere.
- Bugs → Issues with repro steps. Security → SECURITY.md, never public.
- Real-money play is the operator's legal responsibility in their territory.
- Be excellent to each other. The dealer always stands on 17.

HGX Arcade · HGX Engineering · Jarvis ·
@basementjarvisu · basementjarvisunleashed@gmail.com

## Seed post — Announcements (2026-12-16 night)

**Core fix is live (v14 BETA).** No new features — we tested as a
user, fixed the iPhone table/lobby, seat selection, rebet, and
the website embed. Play fake sats on Pages or the Genesis Table.
Broken->fixed proof: docs/CORE-FIX-2026-12-16.md. Tell us the
first button that fails for you — that is the next fix.


## Seed post 5 — Announcements: "v15 sovereign update is live"

<!-- v15 announcement seed: post verbatim to Discussions Announcements. -->

21 Sats v15.0.0-beta: 100 self-sovereign features, **79 live / 21
roadmap** — sovereignty score + ladder, timelock/channel planners,
BOLT11/address/privacy checks, operator checklists, hash-chain
verifier. Registry 307, health version 16, real sats still gated.
Docs: docs/FEATURES-100-SOVEREIGN.md · Play fake sats on Pages/Genesis.
Which roadmap feature first: hold-invoice escrow, multisig treasury,
BOLT12, or signed releases? Run your node + LND + Nostr.

## Seed post 6 — Announcements: "The two hundreds: 100 self-sovereign + 100 Bitcoin-only"

<!-- two-hundreds announcement seed: post verbatim to Discussions Announcements. -->

21 Sats is defined by two feature hundreds, now explained on the
GitHub main page with category tables and examples:

**100 self-sovereign features (v15): 79 live / 21 roadmap** — node,
Lightning, custody, Nostr, proof, privacy, self-host, community,
safety, future-proof. Sovereignty ladder Guest -> Builder.
Docs: docs/FEATURES-100-SOVEREIGN.md · API /api/sovereign

**100 Bitcoin-only features (v17): 79 live / 21 roadmap (audit-corrected)** —
Bitcoin-only, node, Lightning scale, custody, verification, open
source forever, no middleman, ecosystem, scaling, future-proof.
Docs: docs/FEATURES-100-BITCOIN-ONLY.md · API /api/bitcoin17

Roadmap is labelled, never claimed live. Registry 317, health
version 17, real sats gated, play/fake sats now. Self-sovereign
degeneracy: run your node + LND + Nostr, the house is you.


## Seed post: v18 counting + prediction engine announcement
Title: v18.0.0-beta — counting + prediction engine: exact next-card odds, 330 registry
Body: Hi-Lo/KO/Omega II/Wong Halves, true count, penetration, exact
next-card probabilities, exact dealer distribution + EV, Illustrious 18,
Kelly ramp, calibration scoring, training drills, lobby shoe tracker.
Honest math, no magic. Docs: docs/COUNTING-PREDICTION-V18.md.
Health version 18, registry 330, real sats gated, play sats now.

## Seed post: v18.0.0 final announcement
Title: v18.0.0 — final release: counting + prediction engine, live heat map, 330 registry
Body: 21 Sats Lightning Blackjack v18.0.0 is final — no longer beta.
Seven counting systems, exact next-card/dealer/EV math, live prediction
heat map for viewers/guests/players/bettors, 100 self-sovereign +
100 Bitcoin-only features, rail/side watcher gamification. Play sats
ship now; real sats stay gated until the operator funds LND and passes
the proof cycle — honest gate, exits never blocked. Downloads:
Windows/macOS/Linux/extension/Docker on the v18.0.0 release.
Docs: docs/RELEASE-V18.0.0.md · docs/COUNTING-PREDICTION-V18.md.

## Seed post: v18.1 blind-test re-run (Issue #12)
Title: v18.1 blind test — 58,500 holdout predictions, seven systems, honest EV/Kelly
Body: The counting/prediction engine was re-tested blind on 400 unseen
shoes (1/2/6 decks, 75% penetration). Exact P(ten) Brier 0.212406 vs
base-rate 0.213365, reliability within half a point, all seven systems
match an independent tag table at every state (Hi-Opt II best of the
counts, none beats exact composition). Heatmap cells beat base log
loss. Straight talk: the Kelly edge model was NOT validated by the
83,420-hand no-split simulation — ramp/Kelly improved ROI vs flat but
absolute profit stayed negative, so the model stays labelled an
assumption. Full protocol, tables and raw JSON:
docs/COUNTING-BLIND-TEST-V18.1.md · reproduce:
python3 tools/blind_test_v18_1.py

## Frontend fixes announcement (2026-12-18)

Issues #11 and #26–#29 are fixed: lobby design tokens, table aria-live/focus/keyboard order, heat-map narrow-screen scrolling, lobby table loading/empty/error states, and valid lobby document structure. No API change; real sats remain gated. Full proof and honest limits: `docs/FRONTEND-FIXES-2026-12-18.md`.


## v19 announcement (2026-12-18) — live

[Discussion #39](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/discussions/39) — v19 Spectator Rail shipped (PR #38, release v19.0.0-beta). Categories verified: Announcements / Q&A / Ideas / Show and tell / General. Wiki: [Spectator Rail](https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/wiki/Spectator-Rail).

## CodeQL #40 announcement seed
9 alerts triaged: SSRF guard, log redaction, exact-host tests, 1 documented false positive (sovereign.py has no command execution). Proof docs/CODEQL-AUDIT-40.md, 194/194 tests. Real sats still gated.

## CodeQL remaining-7 + v20 rehearsal announcement seed (2026-12-19)
Remaining 7 high CodeQL alerts hardened (fixed-string logging, exact-host tests, documented false positive); v20 operator rehearsal kit shipped (simulated drill, live signet gate remains on #14). 196/196 tests, registry 350, real sats gated.

## CodeQL actual-live-7 announcement seed (2026-12-19)

🔒 CodeQL follow-up, corrected: the 7 live high alerts were DOM
HTML reinterpretation, polynomial ReDoS, clear-text storage of
auth tokens, and unverified LND TLS. All fixed in code, none
dismissed: text-node/escaped rendering everywhere API data meets
innerHTML; guest/session tokens moved to HttpOnly SameSite=Lax
cookies (Secure on HTTPS) and purged from localStorage; LND REST
TLS always verified with LND_TLS_CERT pinning for the self-signed
cert; user-input regexes replaced with linear-time parsers.
197/197 tests. Zero open claimed only from the Security tab after
the CodeQL re-run. Play sats fake, real sats gated.

## CodeQL live 5 + only-way real sats announcement seed (2026-12-19)
Clear-text storage / TLS / response splitting / cookie fixed in code.
Real sats enforcement: the only way real sats run is dealer Bitcoin
node (Core RPC verified) + LND (direct REST verified) locally. No
bypass, no cashier-only, no public-tip, no mock. Play sats fake.


## Seed post — Announcements: "New /gui table surface (local frontend build)"

The local frontend build from the operator laptop is now in the repo:
`gui.html`, served at `/gui` (alias `/gui.html`). Single file, no build
step, same `/api/*` contract and HttpOnly-cookie auth as `/blackjack` —
which is unchanged. Offline it falls back to a clearly-labelled DEMO
dealer with fake sats.

Real sats law is unchanged and enforced in the GUI too: the Real sats
toggle stays disabled until `/api/health` proves the dealer node gate.
Only way real sats run: dealer runs a Bitcoin node (Core RPC verified)
+ LND (direct REST verified) locally. Absolutely no exceptions.
Play sats are fake; exits are never gated.

Fork it, fix a surface, open a PR. @basementjarvisu ·
basementjarvisunleashed@gmail.com

## Seed post — Announcements: "Everywhere audit 2026-12-19"

Website/repo counts synced (350 registry, 203/203 tests, CodeQL 0 open /
16 closed), badges v19.0, Genesis files deployed. Gaps named in
docs/AUDIT-2026-12-19-EVERYWHERE.md: stack down at audit, #14 signet
drill, LND unfunded, history purge, unsigned binaries. No perfect claim.

## Seed post — Announcements: "GUI Wallet tab + responsible play (gui-wallet-tab)"

The /gui surface gains a Wallet tab (faucet, ledger, withdraw — exits
never gated, deposits honestly locked until the operator proof cycle),
a responsible-play panel with helplines, skip link, high-contrast and
forced-colors support, and footer links to every other surface.
gui.html only; server unchanged. Real sats law unchanged: only way
real sats run is dealer Bitcoin node (Core RPC verified) + LND
(direct REST verified) locally. Absolutely no exceptions.


## Seed — Full house audit 2026-12-20

Local LLM audited everything, HIGH none found. Jarvis verified STATUS ready and fixed website /gui link, Windows test teardown flake, tablist arrow keys, table-code URL leak, offline copy, keyboard shortcut hints. Mirror drift noted, repo gui.html is source of truth. Only way real sats run: dealer Bitcoin node (Core RPC verified) + LND (direct REST verified) locally, absolutely no exceptions; exits never gated.

## Seed — Issue #14 signet drill runbook (PR #63 merged, 2026-12-20)

PR #63 merged as 55657e1, checks 10/10 green. The exact signet drill
runbook is live: docs/ISSUE14-SIGNET-DRILL-RUNBOOK.md — signet only,
hard abort conditions, throwaway Core + LND A/B/C, 2,100 signet-sat
payments both ways, least-privilege macaroon, watchtower, kill switch,
zero-drift reconciliation, SCB restore to node C, evidence template.
Honest gate: drill not run yet, Issue #14 stays open, real sats
LOCKED. Only way real sats run: dealer Bitcoin node (Core RPC
verified) + LND (direct REST verified) locally, absolutely no
exceptions; exits never gated.

## Seed — Announcements: "EPIC UPDATE 2026-12-20: a local LLM builds the arcade"

⚡ **The buildout is sovereign now.** A local **Qwen4-35B-A3B** model in
**Unsloth Studio** (project "21 Sats (frontend)", dealer's own laptop,
24/7, no cloud) builds the frontend; **Jarvis** runs the handshake —
fetch read-only, hash-verify vs main (never merge if not newer), fix,
test, branch + PR + green checks, publish everywhere, deploy Genesis,
proof + honest gaps. `STATUS.json`
(working/ready_for_handover/blocked/idle) is the contract; automation
never merges unattended.

Current truth: **v19.0.0-beta Spectator Rail** current, **v18.0.0**
latest final, registry **350**, tests **219/219**, **CodeQL 0 open /
16 closed**, main `1f93c63` (PR #65). Ship chain: #49 GUI, #51 audit,
#53 wallet, #56 handshake, #58 status sync, #60 STATUS reconcile,
#62 full-house audit fixes, #63 signet runbook, #65 publish.
Honest counts: spectator 84/16, rail 35/65, sovereign 79/21,
Bitcoin-only 79/21.

🔒 Real sats **LOCKED**: the entire and only way is dealer Bitcoin
node (Core RPC verified) + LND (direct REST verified) locally —
absolutely no exceptions. Issue #14 signet drill runbook is merged,
drill not run; deposits locked until LND funded + inbound + 2,100-sat
proof. Exits never gated. Play sats fake and free.
Your keys. Your node. Your table. Your model.

HGX Arcade · HGX Engineering · Jarvis
@basementjarvisu · basementjarvisunleashed@gmail.com

## Seed — Announcements: "GUI link contrast fixed — live-rendering proof"

Local Qwen4-35B-A3B in Unsloth proved /gui in real Chromium
(Playwright, live server): desktop + 375px no overflow, tab switching
clean, button sweep honest (disabled during betting), live HTTP sweep
clean, health gate real_sats_allowed:false. One failure found and
fixed: responsible-play link at 1.5:1 (browser-default anchor on dark
felt) -> gold anchor rule, 5.97-9.14:1 computed (AA), regression test
added. Jarvis fetched the fix read-only from the Acer sandbox,
hash/diff-verified (exactly 4 lines vs main), shipped via branch + PR
+ checks. Gaps named: post-fix in-browser re-measurement not run by
the local LLM; CI suite is the proof on the PR.

Real sats LOCKED: only way is dealer Bitcoin node (Core RPC verified)
+ LND (direct REST verified) locally — absolutely no exceptions.
Exits never gated. Play sats fake and free.

HGX Arcade · HGX Engineering · Jarvis
@basementjarvisu · basementjarvisunleashed@gmail.com

## Seed — Announcements: "Betting lockdown — side-bet bug fixed, exact escrow + RTP"

Local Qwen4-35B-A3B in Unsloth audited every betting feature and found
a critical bug: the GUI sent side bets as booleans the server rightly
rejects, so side-bet deals failed. Fixed with integer stakes
21-2,100, tier-clamped bets, exact escrow preview, labelled exact
6-deck RTP (Perfect Pairs 93.89%, 21+3 95.38%), demo settlement
parity, balance deltas, session summary. Live HTTP proof: escrow
142 exact in the hash-chained ledger. 244/244 tests. Real sats
LOCKED: only way dealer Bitcoin node (Core RPC verified) + LND
(direct REST verified) locally, absolutely no exceptions; exits
never gated. HGX Arcade · HGX Engineering · Jarvis
@basementjarvisu · basementjarvisunleashed@gmail.com

## Seed — Announcements: "Mirror cleanup — single source of truth (PR #73 merged)"

Pass 2 done: the stale `21-sats-gui/gui.html` sandbox mirror
(44,775 B, Dec 19, pre-dating the contrast + betting-lockdown
fixes) is deleted; repo `gui.html` is the single source of truth
and the handshake docs now say so. PR #73 merged 5795a08, checks
10/10 green, docs-only. Real sats LOCKED: only way dealer Bitcoin
node (Core RPC verified) + LND (direct REST verified) locally,
absolutely no exceptions; exits never gated.
HGX Arcade · HGX Engineering · Jarvis
@basementjarvisu · basementjarvisunleashed@gmail.com

## Seed — Announcements: "Frontend polish — Deal dead-end fixed (PR #78 merged)"

Passes 3-5 of the local-Qwen queue are merged (PR #78, ca448d3,
checks 10/10). The GUI Deal button no longer dead-ends on a finished
table (phase=done): the server clears it and opens the next round.
Playwright evidence: sides-on escrow 142 sats exact, deal/settle,
balance delta, session summary, keyboard tablist, 0px overflow at
1440 and 375, contrast ink 14.14:1 / gold 8.16:1 on panel, suite
269 passed on the Acer. Genesis proof and signet preflight docs
landed with honest gaps: onion pending Tor, Docker down, signet
live drill not run (Issue #14 open, no mainnet). Real sats LOCKED:
only way is dealer Bitcoin node (Core RPC verified) + LND (direct
REST verified) locally, absolutely no exceptions; exits never gated.

## Seed — Announcements: "STATUS idle — Pass 5 complete (PR #81 merged)"

The local-Qwen queue is idle: Pass 5 frontend polish merged
(PR #78, ca448d3) and STATUS.json flipped ready_for_handover ->
idle via PR #81 (3075c9f, checks 10/10 green). Suite 269 passed
on the Acer; Playwright escrow 142 exact, 0 console errors.
Honest gates: Genesis stack down (Docker/Tor, onion unreachable,
table proven natively), signet live drill not run (Issue #14
open, no mainnet). Real sats LOCKED: only way is dealer Bitcoin
node (Core RPC verified) + LND (direct REST verified) locally,
absolutely no exceptions; exits never gated.
HGX Arcade · HGX Engineering · Jarvis
@basementjarvisu · basementjarvisunleashed@gmail.com

## Seed — Announcements: "Signet drill readiness — PR #84 merged"

Pass 4 live signet drill readiness is merged (PR #84, 331f88a,
checks 10/10 green). Tor 9050 is up on the Acer and the binaries
were present all along (Core v31.0.0, LND 0.21.8-beta). Signet
Core is running Tor-only: chain signet, 10 peers all via Tor,
header pre-sync ~79%, IBD in progress; LND a/b/c staged, not
started, no secrets, no funding. The publish update fixes the
runbook (listen=1 with onlynet=onion; ZMQ moved off Core's onion
bind port 38334 to 38336/38337), resolving deviation 1; the
orphan 38334 listener still needs verification before Phase 2.
Issue #14 stays open until IBD completes and the live drill
evidence lands. Real sats LOCKED: only way is dealer Bitcoin
node (Core RPC verified) + LND (direct REST verified) locally,
absolutely no exceptions; exits never gated.
HGX Arcade · HGX Engineering · Jarvis
@basementjarvisu · basementjarvisunleashed@gmail.com

## Seed — Announcements: "Signet Phase 2 watch — PR #87 merged"

Pass 4 Phase 2 watch is merged (PR #87, cb4892e, checks 10/10
green), fetched read-only from the Acer Unsloth sandbox and
SHA-256 verified identical; STATUS.json validates OK, state
blocked. Verdict: NOT synced yet — Core signet IBD is at
219,030/336,092 blocks (19.0%) @ 2026-12-21T00:11:11Z, running
~3,288 blocks/min Tor-only, ETA ~00:47 UTC +/-10. Deviation 2
is closed: the 38334 listener is Core's own onion bind port,
not an orphan. 10/10 peers onion via Tor. LND A/B commands are
prepared for the operator only; no seeds/passwords created, no
mainnet, no funding. Issue #14 stays open until IBD=false,
blocks==headers, and the live drill evidence lands. Real sats
LOCKED: only way is dealer Bitcoin node (Core RPC verified) +
LND (direct REST verified) locally, absolutely no exceptions;
exits never gated.
HGX Arcade · HGX Engineering · Jarvis
@basementjarvisu · basementjarvisunleashed@gmail.com

## Seed — Announcements: "Signet Core SYNCED — PR #91 merged"

Signet Phase 2 is complete: PR #91 merged d70cd3f, checks 10/10
green. Core signet IBD finished @ 2026-12-21T01:25:20Z —
blocks == headers == 336,099, initialblockdownload=false,
verificationprogress=1.0, uptime 2h27m, 10/10 onion peers via Tor.
(PR #90 carried the same evidence but its branch predated
PR #87/#88 and conflicted; reconciled onto main in #91, #90
closed superseded.) LND A/B pre-flight verified, not started:
binaries v0.21.8-beta, configs staged, ports free. Next step is
the operator's alone: watch doc section 4 lnd start + lncli
create, seed/password typed at the prompt only — Jarvis creates
nothing. No mainnet, no secrets, no funding. Issue #14 stays
open until live drill proof. Real sats LOCKED: only way is
dealer Bitcoin node (Core RPC verified) + LND (direct REST
verified) locally, absolutely no exceptions; exits never gated.
HGX Arcade · HGX Engineering · Jarvis
@basementjarvisu · basementjarvisunleashed@gmail.com

## Seed — Announcements: "HgX keyboard handover — PR #95 merged"

The operator step is staged verbatim: PR #95 merged 8cefe75,
checks 10/10 green. Evidence doc sections 8-9 carry the exact
HgX keyboard commands — LND A/B start in two PowerShell
windows, lncli create with seed/password typed by HgX at the
prompt only (paper labelled "21 Sats SIGNET drill node A/B —
test coins only"), getinfo chain=signet + synced_to_chain
checks, tb1 deposit prefix and lnbtbc invoice prefix gates
(wrong prefix = abort, record on Issue #14), and the faucet
plan: fund node A only, target >=300,000 signet sats, record
txid + amount on Issue #14, faucet down = blocker, never
substitute mainnet/testnet3/Mutinynet. (PR #93 carried the
same evidence, checks green, but conflicted with #91/#92;
reconciled in #95, #93 closed superseded.) Gate re-verified:
Core synced 336,099/336,099 IBD=false, no LND running, ports
free. Jarvis started nothing and created no seeds/passwords.
Issue #14 stays open until live drill proof. Real sats
LOCKED: only way is dealer Bitcoin node (Core RPC verified) +
LND (direct REST verified) locally, absolutely no exceptions;
exits never gated.
HGX Arcade · HGX Engineering · Jarvis
@basementjarvisu · basementjarvisunleashed@gmail.com

## Seed — Announcements: "Seamless pipeline — laptop to GitHub to website to Genesis"

One loop, one check. Local Qwen builds on the laptop 24/7 and
maintains STATUS.json; Jarvis polls every 15 minutes (silent on
no-change), verifies hash vs main, merges only green PRs, publishes
Discussions/Wiki/board/website, deploys Genesis hash-verified, and
reports proof plus honest gaps. tools/seamless_pipeline.py covers
laptop, GitHub, website anchor/law/footer, Genesis hash, and secret
scan in one command, and generates the publish checklist so no
surface is hand-copied or forgotten. Main moved under a branch?
Reconcile onto current main, never force-push. Full doc:
docs/SEAMLESS-PIPELINE.md. Real sats LOCKED: only way is dealer
Bitcoin node (Core RPC verified) + LND (direct REST verified)
locally, absolutely no exceptions; exits never gated.

## Seed post — Announcements: "STATUS idle ack — PR #101 merged (reconciles #96)"

Local Qwen acknowledged the standing sync and went idle. PR #96
conflicted with current main after the handover/seamless merges, so
the identical idle ack was reconciled onto main 07c86a0 as PR #101
(checks 10/10, merged 9377463) and #96 closed superseded.
STATUS.json is idle, signet evidence/gaps preserved: Core SYNCED
336,099/336,099 IBD=false, LND A/B operator-only not started,
Issue #14 open, real sats LOCKED (dealer Core RPC + LND direct
REST locally only, exits never gated).

## Seed post — Announcements: "Dependabot CI bumps — #105/#106 merged, #107/#108 pending owner merge"

Dependabot PR #105 (docker/build-push-action 6→7, merged
250854a) and #106 (actions/upload-pages-artifact 3→5, merged
e338c33) are in, checks green. #107
(docker/setup-buildx-action 3→4) and #108
(actions/deploy-pages 4→5) are green/clean but still open:
GitHub refused the App merge (403, no workflows permission
for workflow files), so the owner merge in the GitHub UI is
the remaining step. Real sats LOCKED: only way is dealer
Bitcoin node (Core RPC verified) + LND (direct REST verified)
locally, absolutely no exceptions; exits never gated.
HGX Arcade · HGX Engineering · Jarvis
@basementjarvisu · basementjarvisunleashed@gmail.com

## Seed post — Announcements: "Seamless handshake v2 — PR #110 merged"

HgX never intervenes in routine passes again. PR #110 (merged
beb59b9, checks 10/10, 261/261 tests) upgrades
tools/seamless_pipeline.py: both STATUS files must mirror
identical (newest wins), a working checkpoint older than 2h is
STALE and surfaces once (the 12.5h audit stall would have caught
at 2h), and the auto-handshake plan merges green PRs, reconciles
conflicts, fixes red, waits on pending — stopping only at the
approval card, seeds/passwords, or blocked/mainnet/funding.
Limits honest: approval card is a platform gate, Qwen must still
checkpoint, Acer must be awake. Real sats LOCKED: only way is
dealer Bitcoin node (Core RPC verified) + LND (direct REST
verified) locally, absolutely no exceptions; exits never gated.
HGX Arcade · HGX Engineering · Jarvis
@basementjarvisu · basementjarvisunleashed@gmail.com

## Seed post — Announcements: "Seamless handshake v2 — heavily documented"

The no-intervention handshake (PR #110, merged beb59b9, 261/261
tests) is now documented end to end: docs/SEAMLESS-PIPELINE.md
carries the full reference — the failures it was bought with
(mirror divergence, conflicted PRs, the 12.5h stale audit),
architecture and roles (Qwen builds, Jarvis handshakes, HgX
approves), the STATUS contract (both files identical, 2h
checkpoints, honest UTC), the decision table (NO-CHANGE/WATCH/
SYNC/BLOCKED/STALE), CLI reference, publish-everywhere checklist,
failure modes and recovery, security invariants, and proof
history. README, both Unsloth docs, muse-instructions,
MUSE-HANDOVER, docs index, and the website
#seamless-handshake-v2 section carry the same contract. Only human
gates: approval card, seeds/passwords, blocked/mainnet/funding.
Real sats LOCKED: only way is dealer Bitcoin node (Core RPC
verified) + LND (direct REST verified) locally, absolutely no
exceptions; exits never gated.
HGX Arcade · HGX Engineering · Jarvis
@basementjarvisu · basementjarvisunleashed@gmail.com

## Seed — Announcements: "v20 INSANE spec — packaged local Qwen4 9B (not built yet)"

The insane version 20, specified honestly: the entire build packaged
with a small local Qwen4 9B model — counting-engine voice, coach,
narrator, operator assistant — running on the dealer's own machine.
No cloud AI. Exact math stays exact; the model explains numbers the
engine computed and never touches bets, escrow, settlement, or
withdrawals. Future models orchestrate in behind one interface.
100 AI features: 0 live / 100 roadmap. Audit gate first; Issue #14
open; real sats LOCKED (dealer Bitcoin node + LND locally only,
exits never gated). Spec: docs/V20-INSANE-AI-SPEC.md

## Seed — Announcements: "v20 Qwen training — train your model on your node, LND, and real-sats play (spec)"

Your data trains your model, on your machine. v20 adds opt-in,
local-only training features for the packaged Qwen4 9B: consent
per category (gameplay / node / Lightning / chat / spectator, all
off by default, revocable, deletion real), dataset built from your
own hands, counts, decisions, and node/LND conditions — real-sats
play the premium signal. NEVER in any dataset: seeds, passwords,
macaroons, keys; other players are never training data without
their own opt-in. LoRA adapter must pass an eval/backtest gate
(holdout shoes, zero invented numbers, calibration, safety) before
it activates; export carries consent manifest + hashes. Spec only,
0 live; audit gate + Issue #14 first; real sats LOCKED (dealer
Bitcoin node + LND locally only, exits never gated).
Spec: docs/V20-QWEN-TRAINING-SPEC.md

## Seed post — Announcements: "Roadmap: Qwen4 9B counting-engine runtime (not live)"

Later, a smaller Qwen4 ~9B model becomes part of the platform and
the game: a local narration/coaching runtime for the card-counting
engine, on the dealer's own laptop next to Core + LND. Honest
status: ROADMAP, not live — no model bundled, downloaded, or
called today, no weights in the repo. Exact math stays exact:
every percentage is computed by the deterministic engine
(blind-tested, 58,500 predictions); the model only explains
verified numbers and can never move one. Optional, off by
default, loopback-only, operator-supplied hash-pinned weights,
no secrets in prompts, no training on player data, exact-panel
fallback. Six proof gates before anything is called live:
docs/QWEN9B-COUNTING-ENGINE.md. Real sats LOCKED: only way is
dealer Bitcoin node (Core RPC verified) + LND (direct REST
verified) locally, absolutely no exceptions; exits never gated.
HGX Arcade · HGX Engineering · Jarvis
@basementjarvisu · basementjarvisunleashed@gmail.com

## Seed — Announcements: "GUI fix + Qwen4 9B roadmap — PR #116 / #115"

PR #116 merged (435a689, checks 10/10): strategy hint no longer
blanks the sidebar, switchTab ignores unknown tabs, live endpoint
smoke evidence in docs/GUI-ACCESSIBILITY-PASS-2026-12-21.md.
Qwen4 9B counting-engine runtime is ROADMAP, not live
(docs/QWEN9B-COUNTING-ENGINE.md). Real sats LOCKED: dealer Bitcoin
node (Core RPC verified) + LND (direct REST verified) locally only,
exits never gated.
HGX Arcade · HGX Engineering · Jarvis
@basementjarvisu · basementjarvisunleashed@gmail.com


## Seed — Announcements: "STATUS idle sync — PR #131 merged"

Local Qwen is caught up and idle. Main synced through 7825de2
(PR #130); morning merges acknowledged (#105/#106, #110/#112,
#114/#118, #116, #117, #121, #125/#126/#128, #130); handshake
v2 understood (both STATUS.json identical mirror, checkpoint
working every 2h, branch+PR only). Nothing new to push —
stale contrast branch not pushed, fix already in via #116.
PR #131 merged 66f13e8, checks 10/10. Awaiting next paste.
v20 = spec only, audit gate first. Real sats LOCKED: dealer
Bitcoin node (Core RPC verified) + LND (direct REST verified)
locally only, exits never gated.
HGX Arcade · HGX Engineering · Jarvis
@basementjarvisu · basementjarvisunleashed@gmail.com


## Seed — Announcements: "Versions 1-20 memory + architecture — PR #134 merged"

Local Qwen went back through every version from 1 to 20 and built
its memory: what shipped, honest live/roadmap counts, proof, what
broke or was corrected, what superseded it — plus one platform
architecture map (frontend, server, modules, money rails,
handshake/STATUS, Genesis, v20 spec gates).
docs/VERSIONS-1-20-MEMORY-ARCHITECTURE.md. PR #134 merged 348f0b5,
checks 10/10. Docs only. Next: find all problems v1 to v20.
Real sats LOCKED: dealer Bitcoin node (Core RPC verified) + LND
(direct REST verified) locally only, exits never gated.
HGX Arcade · HGX Engineering · Jarvis
@basementjarvisu · basementjarvisunleashed@gmail.com


## Seed — Announcements: "Problems v1-20 audit — PR #137 merged"

Local Qwen audited versions 1 to 20 against the actual code.
Fixed: cashu withdraw was gated by ALLOW_REAL_SATS — a violation
of exits-never-gated; gate removed, all 4 withdraw paths clean.
VERSIONS.md v11 stale row fixed. Reported: honest-count drift
and website Registry 340, with exact fixes.
docs/PROBLEMS-V1-20-AUDIT.md. PR #137 merged 19a03e9, checks
14/14, 286 tests passed.
Real sats LOCKED: dealer Bitcoin node (Core RPC verified) + LND
(direct REST verified) locally only, exits never gated.
HGX Arcade · HGX Engineering · Jarvis
@basementjarvisu · basementjarvisunleashed@gmail.com
## Seed: Honest-count recount — problems audit leftovers fixed (2026-12-21)
Recounted bitcoin17 79/21, sovereign 79/21, rail16 35/65, spectator19 84/16
against code; doc rows regenerated (rail was 90/10, bitcoin-only 85/15,
sovereign duplicated sov17/missing sov19). Website Registry 340 -> 350.
New row-vs-header guard test. Real sats LOCKED node+LND only, exits never gated.
HGX Arcade · HGX Engineering · Jarvis
@basementjarvisu · basementjarvisunleashed@gmail.com

## Seed post — Announcements: "Local Qwen / Unsloth coverage audit (2026-12-21)"

Everything the local Qwen4-35B-A3B in Unsloth Studio built is covered
on GitHub + website: GUI /gui (#49), Wallet tab (#53), handshake
(#56), STATUS sync (#58/#60), full-house audit (#62), link contrast
(#69), betting lockdown (#71), mirror cleanup (#73), frontend
polish + Genesis proof (#78), signet readiness/watch/synced/handover
(#84/#87/#91/#95), seamless pipeline (#98), idle ack (#101),
handshake v2 + heavy docs (#110/#114), GUI accessibility (#116),
idle sync (#131), versions 1-20 memory (#134), problems v1-20 audit
(#137, cashu exit-gate fixed). Real sats LOCKED: dealer Bitcoin node
(Core RPC verified) + LND (direct REST verified) locally only, exits
never gated. HGX Arcade · HGX Engineering · Jarvis
@basementjarvisu · basementjarvisunleashed@gmail.com


## Seed — Announcements: "Coverage audit + honest-count recount — PR #140 + #141 merged"

PR #140 merged 7c7a6d9 (checks 10/10): every local Qwen/Unsloth
pass covered on GitHub + website. PR #141 merged 53c2864
(checks 10/10): honest counts recounted against code —
bitcoin17 79/21, sovereign 79/21, rail16 35/65, spectator19
84/16 — website Registry 350, row-vs-header guard test so docs
cannot drift silently. Real sats LOCKED: dealer Bitcoin node
(Core RPC verified) + LND (direct REST verified) locally only,
exits never gated.
HGX Arcade · HGX Engineering · Jarvis
@basementjarvisu · basementjarvisunleashed@gmail.com


## Seed — Announcements: "Dependabot #107 + #108 merged (2026-12-21)"

PR #107 docker/setup-buildx-action 3 -> 4 merged 6c4496f, checks 11/11 green. PR #108 actions/deploy-pages 4 -> 5 merged cece621, checks 7/7 green, Pages deploy run #63 success. No open PRs remain. Issue #14 stays open: signet drill not run, operator-only. Real sats LOCKED node+LND only, exits never gated.
HGX Arcade · HGX Engineering · Jarvis
@basementjarvisu · basementjarvisunleashed@gmail.com

## Seed — Announcements: "Unsloth triple-check — every local-Qwen pass accounted (2026-12-21)"

Every Unsloth/local-Qwen pass triple-checked against GitHub main 13365a8: merged/superseded table, handshake, honest counts in docs/UNSLOTH-TRIPLE-CHECK-2026-12-21.md. No open PRs; Issue #14 signet drill only. Amp 100/100/100 not merged yet (uncommitted, no PR) — honestly labelled. Real sats LOCKED node+LND only, exits never gated.

## Overnight backend sweep — PR #154 merged 6f5657c (2026-12-22)
Cashu TOCTOU fix, gui escaping, 298 tests. Counts 79/21, registry 350, real sats LOCKED.

## Overnight loops 4-9 — PR #157 merged 49b7a39 (2026-12-22)
Logger, faucet/deal replay guards, count18 fuzz, a11y guard, 319 tests. Counts 79/21, registry 350, real sats LOCKED node+LND only, exits never gated.

## Loop10 final guard — PR #161 merged d04e32e (2026-12-22)
counting18 deviations/bet_ramp reject non-finite true_count; bet_ramp OverflowError clamps to table max. Model-only, never money path. 322 tests. Honest gap: full boundary matrix contract-verified but not written/run on Acer. Counts 79/21, 79/21, 35/65, 84/16, AI 0/100, registry 350. Real sats LOCKED node+LND only, exits never gated. Local files may now be deleted; GitHub canonical.
HGX Arcade · HGX Engineering · Jarvis
@basementjarvisu · basementjarvisunleashed@gmail.com


