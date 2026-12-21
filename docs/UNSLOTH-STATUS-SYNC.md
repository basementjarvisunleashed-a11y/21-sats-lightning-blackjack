# Unsloth 24/7 status sync — Jarvis fetches, decides, updates everywhere

HgX's order, 2026-12-19 21:47 America/Toronto: Unsloth is going to be
running 24/7, so Jarvis will have to go in and get a status profile — a
text or JSON file, whatever is needed — to update the Git, the website,
the project, and everything, as Unsloth does all the work locally.

This document is that design, implemented. It extends the standing
handshake in [UNSLOTH-GUI-HANDSHAKE.md](UNSLOTH-GUI-HANDSHAKE.md): that
doc says *how* a GUI pass ships; this one says *how Jarvis knows* a pass
exists, is finished, or is blocked, without HgX having to relay it.

## Live state (verified 2026-12-20)

The loop is closed end-to-end. HgX pasted the standing STATUS.json duty
into the Unsloth `21 Sats (frontend)` chat on 2026-12-20; the local LLM
wrote `<sandbox>\STATUS.json` (state `idle`, schema valid, honest
timestamp), Jarvis fetched it read-only and profiled **NO-CHANGE**
(sandbox gui.html CRLF-normalized hash exactly equals main — correctly
nothing merged). The local LLM then also published the file to the repo
root on GitHub `main` as commit `0f6fa3f` ("Add STATUS.json for Jarvis
status-sync handshake (state: idle)"), directly on top of the PR #58
merge `eca9b46`; Jarvis verified main head, file contents, and schema
against the contract in this doc.

Two copies, one signal:

- **Canonical:** `<sandbox>\STATUS.json` on the Acer — the live file the
  local LLM maintains and Jarvis fetches read-only. This is the merge
  signal; decisions are made from the fetched profile + hash manifest.
- **Published mirror:** `STATUS.json` at the repo root on GitHub — a
  public snapshot of the last published state. It proves the contract is
  live; it never by itself triggers a merge, and a stale mirror never
  overrides a fresher sandbox fetch.

Process note, recorded honestly: `0f6fa3f` landed by direct push to
`main` from the Acer (`gh` credential helper), not via pull request.
The content was verified correct, so it stands — but the standing order
is unchanged: every future change, including STATUS.json updates that
ship with a GUI pass, goes through a branch + pull request + checks +
merge, documented and published everywhere. `gh` auth on the Acer is a
transport, not a bypass. No secret value is in STATUS.json or was
fetched; the validator refuses secret-looking keys.

## The one-file contract: `STATUS.json`

The local LLM in Unsloth Studio maintains **one small JSON file** in its
sandbox root. Jarvis fetches that file plus a hash manifest of the
handover files. Nothing else is required from the Acer side.

```text
E:\unsloth\studio\Unsloth\studio\sandbox\<LOCALID>\STATUS.json
```

Template (also printed by `tools/unsloth_status.py template`):

```json
{
  "schema": "unsloth-status-file/1",
  "project": "21 Sats (frontend)",
  "model": "Qwen4-35B-A3B-GGUF",
  "state": "working",
  "task": "one line: what this GUI pass is doing",
  "summary": "what changed so far, plain words",
  "next": "what happens next / what Jarvis should do on handover",
  "blocked_reason": "",
  "files": ["21-sats-lightning-blackjack-main/gui.html"],
  "updated_utc": "2026-01-01T00:00:00+00:00"
}
```

Local LLM duties (write this into its instructions / handover brief):

| Moment | `state` | Also update |
|---|---|---|
| Pass starts | `working` | `task`, `updated_utc` |
| Checkpoint / file written | `working` | `summary`, `files`, `updated_utc` |
| Pass finished, files final | `ready_for_handover` | `summary` (required), `next`, `updated_utc` |
| Stuck / crashed / needs HgX | `blocked` | `blocked_reason` (required), `updated_utc` |
| Nothing running | `idle` | `updated_utc` |

Rules: no secrets ever in STATUS.json (the validator refuses
secret-looking keys outright); paths are sandbox-relative; `updated_utc`
is honest — a stale "ready" is treated as STALE, not trusted.

## Designations and exact paths

| Designation | Exact value |
|---|---|
| Unsloth project / chat | `21 Sats (frontend)` |
| Local model (2026-12-19) | `Qwen4-35B-A3B-GGUF` in Unsloth Studio |
| Sandbox root (verified 2026-12-19) | `E:\unsloth\studio\Unsloth\studio\sandbox\__LOCALID_3hfavln\` — LOCALID may change per session; search, don't assume |
| Status file (canonical) | `<sandbox>\STATUS.json` — live, maintained by local LLM, fetched read-only |
| Status file (published mirror) | `STATUS.json` at repo root on GitHub `main` (first published `0f6fa3f`, 2026-12-20) |
| GUI deliverable | `<sandbox>\21-sats-lightning-blackjack-main\gui.html` |
| Standalone GUI copy | ~~`<sandbox>\21-sats-gui\gui.html`~~ deleted 2026-12-20 (stale mirror); repo `gui.html` is the single source of truth |
| PR draft / handover | `<sandbox>\PR-description*.md`, `<sandbox>\…\MUSE-HANDOVER.md`, `gui-push-kit.zip` if newest |
| Not the GUI | `D:\unsloth models` = model weights only |
| Jarvis staging | `~/workspace/bitcoin-bot/lightning-blackjack-repo/` |
| Last-synced profile | Jarvis staging, beside the snapshot sync record; never pushed as-is |
| GitHub | `basementjarvisunleashed-a11y/21-sats-lightning-blackjack`, `gui.html` at repo root → `/gui` |
| Website | GitHub Pages, source `website/index.html`, sections `#gui-*`, `#unsloth-*` |
| Project board | https://github.com/users/basementjarvisunleashed-a11y/projects/2 |
| Genesis installation | `E:\Bitcoin-Stack\Lightning-Blackjack\`, container `blackjack-server` `127.0.0.1:2121` |
| Fetch route | Tailnet SSH, key-only, read-only (`~/workspace/jarvis-ssh/connect.py` ProxyCommand) |

## The fetch → decide → update loop

```text
Unsloth + local LLM work 24/7 on the Acer
        │  writes gui.html / PR-description*.md / MUSE-HANDOVER.md
        │  maintains STATUS.json (working → ready_for_handover / blocked)
        ▼
FETCH ──── Jarvis, read-only SSH: STATUS.json + handover file list,
        │  sizes, mtimes, SHA-256 (raw + CRLF-normalized).
        │  Trigger: HgX says so, a screenshot/path arrives, or a
        │  scheduled read-only check HgX has approved (see Cadence).
        ▼
PROFILE ── tools/unsloth_status.py profile <fetched-dir>
        │    --last <last-synced-profile.json> --main-gui gui.html
        │  schema unsloth-status/1: state, task, summary, manifest,
        │  diff_vs_last, gui_changed_vs_main, decision + reasons
        ▼
DECIDE ─── NO-CHANGE  hash == last synced        → silent, stop
        │  WATCH      working / no STATUS.json   → record profile, stop
        │  BLOCKED    blocked / invalid status   → surface to HgX
        │  STALE      ready but STATUS.json old  → verify, don't trust
        │  SYNC       ready + hash changed + gui differs from main
        ▼
HANDSHAKE  docs/UNSLOTH-GUI-HANDSHAKE.md steps 2–10, unchanged:
        verify non-negotiables → fix → integrate → tests/smoke →
        PR → checks → merge → Discussions/Wiki/board/website →
        Genesis deploy → report proof + honest gaps
        ▼
RECORD ─── profile becomes the new last-synced profile; its
           manifest_hash is quoted in the PR body and Discussion
```

Decision exit codes (`tools/unsloth_status.py check`): `0` SYNC,
`3` NO-CHANGE, `5` WATCH, `6` BLOCKED, `7` STALE, `2` error — a
scheduler wrapper branches on these and stays silent on NO-CHANGE/WATCH.

## Why each gate exists

- **Hash beats mtime and prose.** Touching a file, or the local LLM
  *saying* it changed, never triggers a merge. Only a normalized-content
  hash change versus the last synced profile does.
- **No STATUS.json = WATCH, never SYNC.** A 24/7 worker is often
  mid-write. Without an explicit `ready_for_handover`, Jarvis records
  the profile and waits — a half-written `gui.html` never ships.
- **Ready but gui equals main = NO-CHANGE.** Main already carries
  integration fixes on top of the sandbox source (2026-12-19: ledger
  order, CSS var). Merging the sandbox copy back would regress them.
- **Stale ready = verify.** If STATUS.json says ready but has not been
  touched in `--stale-hours` (default 12), the pass may have been
  abandoned or superseded; Jarvis re-fetches / asks before syncing.
- **Invalid status = BLOCKED, surfaced.** Bad state, missing summary,
  or a secret-looking key stops the loop loudly instead of guessing.
- **Profile is evidence, not authority.** SYNC starts the handshake; it
  never merges by itself. Tests, PR checks, and HgX's GitHub approval
  card still gate every write. Automation never merges unattended.

## Cadence (24/7 without noise)

- **Canonical trigger today:** HgX's word ("go get the gui"), a
  screenshot, or a path — exactly as the first three passes ran.
- **Scheduled check, when HgX approves one:** read-only fetch +
  profile, at a modest cadence (15–30 min is plenty for GUI passes),
  silent on NO-CHANGE and WATCH, one message on SYNC-ready or BLOCKED,
  and the GitHub write still waits for HgX's approval card. No silent
  polling of the Acer is added without his explicit order naming the
  schedule; this doc is the design ready for that order.
- **Debounce:** if a fetch lands mid-write (hash differs between the
  listing and the file read, or STATUS.json flips state during fetch),
  discard the profile and re-fetch once; never sync a torn snapshot.
- **Acer asleep / SSH unreachable:** record "unreachable", stay silent
  unless HgX asked; the next check reconciles by hash, so nothing is
  lost — the manifest is the memory.

## What "update everything" means on SYNC

Every SYNC pass updates, in order: repo staging → PR (branch
`frontend/gui-<slug>`, body from `PR-description*.md` corrected) →
merge after checks → README/CHANGELOG/DISCUSSIONS seed → Discussions
announcement → Wiki Home → project board Done + status → website
(Pages section, fetch-verified live) → Genesis deploy with backups +
SHA-256 verify (live only when the stack is up) → last-synced profile
recorded → report to HgX with proof table and honest gaps. No small
menus ignored; counts and badges current; CodeQL re-verified 0 open
from the Security tab, never from CI alone.

## Standing rules that bind every sync

- Only-way law: real sats only when the dealer runs a Bitcoin node
  (Core RPC verified) + LND (direct REST verified) locally. Absolutely
  no exceptions. Exits never gated; deposits honestly locked; DEMO
  fake sats loudly labelled.
- No seeds, passwords, macaroons, xpubs, Nostr secret keys, cashier
  config, or table data ever fetched, recorded, or pushed. STATUS.json
  and profiles carry paths, hashes, and state only.
- HgX's screenshots never go on GitHub — only the design derived.
- Fetch is read-only; sandbox originals are never modified by Jarvis.
- "Perfect" is HgX's word to say; Jarvis reports proof + named gaps.

HGX Arcade · HGX Engineering · Jarvis ·
@basementjarvisu · basementjarvisunleashed@gmail.com

Seamless loop: this protocol is one leg of the laptop → GitHub →
website → Genesis pipeline in [SEAMLESS-PIPELINE.md](SEAMLESS-PIPELINE.md)
(15-minute poll, one check tool, generated publish checklist).

## Mirror + checkpoint cadence (2026-12-21, seamless v2)

- Qwen writes **both** STATUS files — sandbox root and repo copy
  `21-sats-lightning-blackjack-main/STATUS.json` — **identical**,
  every checkpoint. `tools/seamless_pipeline.py mirror` verifies;
  divergence reports newest-wins and the auto plan re-mirrors.
- Checkpoint at least every **2 hours** while `working`
  (honest UTC `updated_utc`); older is STALE and surfaces once.
  `ready_for_handover` older than 12h is STALE. `idle` never stale.
- Routine passes need no HgX intervention: poll → plan → merge
  green → publish everywhere → report. Human gates only: approval
  card, seeds/passwords, blocked/mainnet/funding. See
  [SEAMLESS-PIPELINE.md](SEAMLESS-PIPELINE.md) v2.

## Status contract — heavy reference (2026-12-21, handshake v2)

The mirror + cadence rules above are enforced by
`tools/seamless_pipeline.py` (`mirror` subcommand and inside every
`check`). The complete contract:

| Rule | Detail |
|---|---|
| Two files, one truth | Sandbox-root + repo-copy `STATUS.json` byte-identical; repo-root `STATUS.json` on main is the published mirror |
| States | `working` → `ready_for_handover` / `blocked` → `idle`; no other states, no skipped checkpoints |
| Cadence | Every state change + at least every 2h while `working`; honest UTC `updated_utc` |
| Divergence | Reported with both timestamps; newest wins; re-mirror is plan step one |
| Dishonest clock | `updated_utc` >5 min in the future is flagged, never trusted |
| Stale | `working` >2h or `ready_for_handover` >12h = STALE (exit 7), surfaced once; `idle` never stale |
| Absence | No STATUS.json = WATCH, never SYNC; absence is not readiness |
| Secrets | Secret-looking keys refused by the validator; paths/hashes/state only |
| Decisions | NO-CHANGE silent · WATCH silent · SYNC handshake · BLOCKED surface · STALE surface once |

Worked failures this contract now catches mechanically: root-idle /
repo-working mirror divergence (2026-12-20), and the ~12.5h
`working` full-audit stall with no checkpoint (2026-12-21) — caught
at 2h under v2 instead of by HgX asking "what's next".

Full reference: [SEAMLESS-PIPELINE.md](SEAMLESS-PIPELINE.md).

HGX Arcade · HGX Engineering · Jarvis
@basementjarvisu · basementjarvisunleashed@gmail.com
