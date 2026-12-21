# Unsloth GUI Handshake — standing protocol (2026-12-19)

HgX's standing order, 2026-12-19 21:43 America/Toronto: the local LLM in
Unsloth Studio on the Acer makes the GUI / frontend; Jarvis does the
handshake and gets it done properly. **Every time** Unsloth and the local
LLM make a GUI, Jarvis updates the website, GitHub, and everything else.
This document is that protocol. It applies to every future GUI pass, not
just the two already shipped (PR #49 `/gui` surface, PR #53 Wallet tab).

> **24/7 status sync (2026-12-19 21:47 ET):** Unsloth runs 24/7; how
> Jarvis knows a pass is ready/blocked — STATUS.json contract, status
> profile, decision gates, cadence — is
> [UNSLOTH-STATUS-SYNC.md](UNSLOTH-STATUS-SYNC.md), implemented in
> `tools/unsloth_status.py`.

## Roles

| Party | Job |
|---|---|
| **HgX** | Commissions the GUI pass in Unsloth, says "go get the gui", approves GitHub write cards promptly, runs the manual stack routine (Tor → Core → LND unlock → Docker) when Genesis must go live. |
| **Local LLM (Unsloth Studio, Acer)** | Builds/edits the frontend in its sandbox; leaves `gui.html`, any `server.py` hunks, `PR-description*.md`, and `MUSE-HANDOVER.md` notes in the sandbox folder. |
| **Jarvis** | Fetches, verifies, fixes, integrates, PRs, merges, publishes everywhere, deploys to Genesis, reports proof + honest gaps. Never claims "perfect/done" without proof HgX can repeat. |

## Where the GUI lives on the Acer

Unsloth sandbox (path segment may change per session — search, don't assume):

```text
E:\unsloth\studio\Unsloth\studio\sandbox\<LOCALID>\21-sats-lightning-blackjack-main\gui.html
E:\unsloth\studio\Unsloth\studio\sandbox\<LOCALID>\PR-description*.md
E:\unsloth\studio\Unsloth\studio\sandbox\<LOCALID>\MUSE-HANDOVER.md
```

Also check for a `gui-push-kit.zip` or similar bundle in the sandbox — it
may be newer than the loose files. `D:\unsloth models` is model weights
only, never the GUI. Fetch over the direct Acer access (tailnet SSH,
key-only); announce-then-act for anything consequential; read-only fetch
needs no announcement beyond the report.

## The handshake, step by step

1. **Fetch.** Pull `gui.html` (repo copy — single source of truth; the
   standalone `21-sats-gui` mirror was deleted 2026-12-20), `server.py` if present,
   `PR-description*.md`, `MUSE-HANDOVER.md`, and any push-kit zip.
   Record size, mtime, SHA-256 for each.
2. **Compare against main.** CRLF-normalized diff vs the repo `gui.html`.
   - If the Acer file is identical to main, or older, or main already
     carries integration fixes on top of it: **do not merge** — merging
     would regress. Report "not newer" with the diff proof (this happened
     2026-12-19 21:43; correct outcome was no merge).
   - If newer: the diff is the increment. Verify it is additive/clean;
     flag any unrelated drift (stale snapshot missing operator20, SSRF
     hardening, etc. — the sandbox copy must be rebased onto current
     main, never the reverse).
3. **Verify the non-negotiables in the new GUI:**
   - Only-way law: real sats only when dealer runs a Bitcoin node
     (Core RPC verified) + LND (direct REST verified) locally.
     Absolutely no exceptions. Real-sats toggle disabled until
     `/api/health` proves `dealer_node.real_sats_allowed`.
   - Exits never gated. Deposits honestly locked until the operator
     proof cycle. DEMO/fake sats loudly labelled, never convert.
   - Auth: HttpOnly cookies, `credentials: "same-origin"`, no tokens in
     web storage, legacy-key scrub present, no Bearer headers.
   - No secrets, no user screenshots, original art only, sats only.
   - Responsible-play panel + helplines preserved; accessibility:
     skip link, aria-live, keyboard play, focus-visible, reduced
     motion, contrast/forced-colors, colour + number never colour alone.
   - Server truth only: GUI never deals, settles, or invents balances.
4. **Fix integration bugs, don't ship them.** Known classes from the
   first two passes: ledger ordering (server newest-first →
   `rows.slice(0,30)`), undefined CSS vars, unescaped HTML in
   card/result rendering, stale branch names/file counts in the PR
   description. Note every fix in the PR body.
5. **Integrate in staging** (`~/workspace/bitcoin-bot/lightning-blackjack-repo/`):
   `gui.html` at repo root, `server.py` hunks additive only
   (`STATIC_GUI` + `/gui` route after `/blackjack`), Dockerfile +
   packaging launcher ship it, tests added/extended
   (`tests/test_gui_surface.py`), `MUSE-HANDOVER.md` updated,
   `.github/muse-instructions.md` note updated, CHANGELOG,
   DISCUSSIONS seed, README line, website section.
6. **Prove locally:** full test suite green (state the count), smoke
   `/api/health`, `/gui`, `/gui.html`, `/blackjack`, `/lobby` all 200,
   health version + `real_sats_allowed: false`, secret scan clean.
7. **PR + merge.** Branch `frontend/gui-<slug>`, push via GitHub
   connector (approval card — HgX taps promptly; a timeout means
   nothing pushed, say so), PR body from the local LLM's
   `PR-description*.md` corrected for branch/file-count/test proof,
   merge only after all checks pass (tests 3.12/3.15, docker smoke,
   CodeQL Analyze python/js/actions, release dry-run). Verify merge
   commit is main head. Post the original PR description as a PR
   comment if the body had to be rewritten, so the local LLM's record
   is preserved.
8. **Publish everywhere** (browser): Discussions announcement,
   Wiki Home section, project board Done + status update, website
   (GitHub Pages) section live and fetched to verify. No small menus
   ignored: README, docs index, About, badges, counts all current.
   CodeQL re-verified 0 open after merge; never claim zero from CI alone.
9. **Genesis deploy.** Deploy current build to
   `E:\Bitcoin-Stack\Lightning-Blackjack\` with timestamped backups,
   SHA-256 verify on the Acer. Live `/gui` is verified only when the
   stack is up (HgX manual routine: Tor → Core → LND unlock → Docker);
   until then report "deployed, live not verified" — never claim live.
10. **Report to HgX** in the room's current format (audio-only in the
    Bitcoin room until he lifts it; long audio summary when done):
    proof table, PR number, checks, test count, what changed, honest
    gaps. "Perfect" is his word to say, never echoed back as a claim.

## Standing rules that bind every pass

- Everything via pull requests, documented, commented, in Discussions;
  main page + Wiki updated every time.
- Honest live-vs-roadmap counting from the first report.
- Real sats gated until LND funding + 2,100-sat proof cycle on HgX's
  word; issue #14 live signet drill remains the gate.
- No seeds, passwords, macaroons, xpubs, or Nostr secret keys ever
  fetched, recorded, or pushed. Scrub-audit before every push;
  verify, never merely assert.
- HgX's screenshots never go on GitHub — only the design derived
  from them.
- One core loop working in HgX's hands beats any feature count.


## Exact designation + path map (verified 2026-12-19 21:46 ET)

### Designations

| Designation | Exact name |
|---|---|
| Unsloth project / chat | `21 Sats (frontend)` |
| Local model (2026-12-19 passes) | `Qwen4-35B-A3B-GGUF` in Unsloth Studio |
| Game | 21 Sats Lightning Blackjack |
| Division / parent | HGX Arcade · HGX Engineering · Jarvis |
| GitHub repo | `basementjarvisunleashed-a11y/21-sats-lightning-blackjack` |
| Genesis installation | Genesis Table — Acer `blackjack-server` container, `127.0.0.1:2121` |
| GUI surface | `/gui` (alias `/gui.html`), repo-root `gui.html` |

### Acer — Unsloth sandbox (source of truth for new GUI work)

Sandbox root (LOCALID verified 2026-12-19; re-search if it changes):
`E:\unsloth\studio\Unsloth\studio\sandbox\__LOCALID_3hfavln\`

| Path (relative to sandbox root) | Role | Verified 2026-12-19 |
|---|---|---|
| `21-sats-lightning-blackjack-main\gui.html` | **Edited repo copy — the one that matters for the PR** | 52,493 B, sha256 `fb80e791…`, 19:55 ET (PR #53 source) |
| `21-sats-lightning-blackjack-main\server.py` | Server copy; diff vs main must be only intended hunks (`STATIC_GUI` + `/gui` route) | 515,667 B, sha256 `7c210d59…` |
| `21-sats-lightning-blackjack-main\PR-description.md` | Draft PR body, first pass | 2,418 B, 18:19 ET |
| `21-sats-lightning-blackjack-main\MUSE-HANDOVER.md` | Local LLM handover note | 2,845 B, 19:59 ET |
| `21-sats-gui\gui.html` | ~~Standalone GUI source copy~~ **DELETED 2026-12-20** — stale (pre-PR #71); repo `gui.html` is the single source of truth | was 44,775 B, sha256 `897c9048…` |
| `PR-description-gui-features.md` | Draft PR body, Wallet-tab pass | 4,004 B, 19:55 ET |
| `gui-push-kit.zip` | Push bundle; check mtime — may be newest | 149,772 B, 21:31 ET |
| `21-sats\` | Stale snapshot — never rebase main onto it | 13:17 ET |
| `latest_gui.html` / `latest_server.py` / `latest_index.html` | Scratch snapshots, not deliverables | 19:22–19:28 ET |

Not the GUI: `D:\unsloth models` = model weights only (70.48 GB,
2026-12-19). Second sandbox `__LOCALID_XqG2Vd4` is unrelated scratch.

### Jarvis staging (integration)

| Path | Role |
|---|---|
| `~/workspace/bitcoin-bot/lightning-blackjack-repo/` | Repo staging tree; integrate + test here |
| `~/workspace/bitcoin-bot/lightning-blackjack-repo.muse-github-snapshot-sync.json` | Snapshot sync record (never pushed) |
| `~/workspace/bitcoin-bot/unsloth-gui-handshake-memory-note.md` | Memory note for the standing order |
| `~/workspace/jarvis-ssh/connect.py` | Acer tailnet SSH ProxyCommand (`hgx@hgx.tailde0a74.ts.net`, key-only) |

### GitHub (publish)

| Surface | Exact location |
|---|---|
| Repo | https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack |
| GUI file | `gui.html` at repo root → served `/gui` + `/gui.html` |
| Protocol | `docs/UNSLOTH-GUI-HANDSHAKE.md` |
| Handover | `MUSE-HANDOVER.md` (repo root) |
| Agent instructions | `.github/muse-instructions.md` |
| Manifest tool | `tools/gui_handover_manifest.py` + `tests/test_gui_handover_manifest.py` |
| Discussions | https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/discussions (#50 gui, #52 audit, #54 wallet) |
| Wiki | https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/wiki |
| Board | https://github.com/users/basementjarvisunleashed-a11y/projects/2 |

### Website (GitHub Pages)

| Surface | Exact location |
|---|---|
| Site | https://basementjarvisunleashed-a11y.github.io/21-sats-lightning-blackjack/ |
| Source | `website/index.html` in repo |
| GUI sections | `#gui-pr49`, `#gui-wallet-tab`, `#unsloth-gui-handshake` |

### Genesis installation (deploy target)

| Path / endpoint | Role | Verified 2026-12-19 |
|---|---|---|
| `E:\Bitcoin-Stack\Lightning-Blackjack\` | Install dir (backups `*.pre-*.bak` kept) | gui.html 45,463 B sha256 `2efcb29b…` (PR #49 era — Wallet-tab deploy pending stack-up) |
| `E:\Bitcoin-Stack\Lightning-Blackjack\server\data\` | SQLite + table Nostr key — never fetch/push | — |
| `E:\Bitcoin-Stack\Lightning-Blackjack\server\config\cashier.json` | LNbits keys, ACL HgX+SYSTEM — never print | — |
| Container `blackjack-server` | `127.0.0.1:2121`, restart `no` | down at audit; manual routine required |
| Funnel | https://hgx.tailde0a74.ts.net/ → 127.0.0.1:2121 | 502 while stack down |
| Onion | `2fjt3w2qmdkerrmssfd6sicix3gnnaq4vhz7du7sry4j3wz2bj4yitid.onion` → 127.0.0.1:2121 | Tor SocksPort 9150 |

## Synchronization path — manifest, hash, trigger

Design goal: Jarvis syncs a new GUI **only when it actually changed**,
never regresses main, and every sync is reproducible from hashes.

```text
Unsloth local LLM writes sandbox files
        │  (gui.html, server.py, PR-description*.md, MUSE-HANDOVER.md, zip)
        ▼
TRIGGER ── HgX says "go get the gui" / sends screenshot / path
        │  (manual trigger is canonical; no silent polling of the Acer
        │   without HgX's word — a scheduled hash-check may be added
        │   only on his explicit order, read-only, silent on no-change)
        ▼
FETCH ──── SSH read-only: list sandbox, record size/mtime/SHA-256
        ▼
MANIFEST ─ tools/gui_handover_manifest.py build <sandbox>
        │  schema unsloth-gui-handover/1: per-file path, size,
        │  mtime_utc, sha256 (raw), sha256_normalized (CRLF→LF);
        │  manifest_hash = sha256 of sorted "path:normalized" lines
        ▼
HASH GATE  check <new> <last-synced>  → NO-CHANGE (exit 3): stop, report
        │                               TRIGGER (exit 0): continue
        │  + gui_changed_vs_main: normalized gui.html hash vs main;
        │    identical/older → no merge, report proof (no regression)
        ▼
VERIFY ─── non-negotiables + diff additive/clean + secret scan
        ▼
FIX + INTEGRATE staging → tests/smoke proof
        ▼
PR → checks → MERGE → verify main head
        ▼
PUBLISH ── Discussions / Wiki / board / website (Pages fetch-verified)
        ▼
GENESIS ── deploy + SHA-256 verify on Acer; live only when stack up
        ▼
RECORD ─── save manifest as last-synced; update MUSE-HANDOVER.md,
           CHANGELOG, this doc's passes table; report proof + gaps
```

Rules:
- **Hash beats mtime.** Touching a file does not trigger a merge;
  only a normalized-content change does. CRLF normalization means the
  Windows sandbox copy and the repo copy hash equal when identical.
- **Manifest carries no secrets** — paths, sizes, hashes only. It is
  safe to commit alongside the PR or attach to the Discussion.
- **Last-synced manifest** lives with the sync record in Jarvis
  staging (never pushed as-is; the PR body quotes its hash).
- **Trigger honesty:** manual trigger today. Any future scheduled
  hash-check is read-only, announces only on TRIGGER, and still needs
  HgX's approval card for the GitHub write — automation never merges
  unattended.
- **Rollback:** every Genesis deploy keeps `*.pre-<date>.bak`;
  every merge is a PR, revertible; sandbox originals are never
  modified by Jarvis (fetch is read-only).

## Passes completed under this protocol

| Date | Pass | PR | Proof |
|---|---|---|---|
| 2026-12-19 | `/gui` surface from local build | #49 merged `570996d` | 203/203 tests, 11/11 checks, Discussion #50 |
| 2026-12-19 | Wallet tab + responsible play | #53 merged `0213e1b` | 205/205 tests, 10/10 checks, Discussion #54 |
| 2026-12-19 | Everywhere audit (website/GitHub/local GUI) | #51 merged `349edf0` | 350 registry, CodeQL 0 open / 16 closed, Discussion #52 |

HGX Arcade · HGX Engineering · Jarvis ·
@basementjarvisu · basementjarvisunleashed@gmail.com

Seamless loop: this protocol is one leg of the laptop → GitHub →
website → Genesis pipeline in [SEAMLESS-PIPELINE.md](SEAMLESS-PIPELINE.md)
(15-minute poll, one check tool, generated publish checklist).

## Handshake v2 — no-intervention addendum (2026-12-21)

PR #110 (merged `beb59b9`, checks 10/10, 261/261 tests) upgraded this
protocol from "Jarvis fetches when told" to a self-running loop.
HgX's order: *"build a seamless handshake between you and unsloth so
i never have to intervene"* — except approval cards and seeds.

What changed for every pass under this protocol:

- **Trigger is automatic.** The 15-minute poll (HgX-authorized
  2026-12-20, upgraded to v2 logic 2026-12-21) reads both STATUS
  files + open PRs and executes the `handshake_plan()` from
  `tools/seamless_pipeline.py check --prs-json`. Screenshots/pastes
  from HgX still work; they are no longer required.
- **Mirror duty.** Qwen writes sandbox-root and repo-copy
  `STATUS.json` **identical** at every checkpoint (≤2h while
  `working`, honest UTC). Divergence → newest wins, re-mirror first.
- **Stale is a verdict, not a vibe.** `working` >2h or
  `ready_for_handover` >12h = STALE, surfaced once; the pass is
  resumed or re-scoped, never merged on stale evidence.
- **Plan outcomes are fixed:** green+clean → merge/publish/Genesis/
  report; conflicting → reconcile onto current main + close
  superseded; failing → fix, never merge red; pending → silent wait.
- **Human gates, exhaustively:** approval card, seeds/passwords at
  HgX's keyboard, blocked/mainnet/funding. If a step needs anything
  else from HgX, the protocol — not HgX — is what gets fixed.

Full reference, decision table, CLI, failure modes, and proof
history: [SEAMLESS-PIPELINE.md](SEAMLESS-PIPELINE.md) "Heavy
documentation — handshake v2 in full".

HGX Arcade · HGX Engineering · Jarvis
@basementjarvisu · basementjarvisunleashed@gmail.com
