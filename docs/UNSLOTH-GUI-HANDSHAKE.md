# Unsloth GUI Handshake — standing protocol (2026-12-19)

HgX's standing order, 2026-12-19 21:43 America/Toronto: the local LLM in
Unsloth Studio on the Acer makes the GUI / frontend; Jarvis does the
handshake and gets it done properly. **Every time** Unsloth and the local
LLM make a GUI, Jarvis updates the website, GitHub, and everything else.
This document is that protocol. It applies to every future GUI pass, not
just the two already shipped (PR #49 `/gui` surface, PR #53 Wallet tab).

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
E:\unsloth\studio\Unsloth\studio\sandbox\<LOCALID>\21-sats-gui\gui.html        (standalone source copy)
E:\unsloth\studio\Unsloth\studio\sandbox\<LOCALID>\PR-description*.md
E:\unsloth\studio\Unsloth\studio\sandbox\<LOCALID>\MUSE-HANDOVER.md
```

Also check for a `gui-push-kit.zip` or similar bundle in the sandbox — it
may be newer than the loose files. `D:\unsloth models` is model weights
only, never the GUI. Fetch over the direct Acer access (tailnet SSH,
key-only); announce-then-act for anything consequential; read-only fetch
needs no announcement beyond the report.

## The handshake, step by step

1. **Fetch.** Pull `gui.html` (both copies), `server.py` if present,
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

## Passes completed under this protocol

| Date | Pass | PR | Proof |
|---|---|---|---|
| 2026-12-19 | `/gui` surface from local build | #49 merged `570996d` | 203/203 tests, 11/11 checks, Discussion #50 |
| 2026-12-19 | Wallet tab + responsible play | #53 merged `0213e1b` | 205/205 tests, 10/10 checks, Discussion #54 |
| 2026-12-19 | Everywhere audit (website/GitHub/local GUI) | #51 merged `349edf0` | 350 registry, CodeQL 0 open / 16 closed, Discussion #52 |

HGX Arcade · HGX Engineering · Jarvis ·
@basementjarvisu · basementjarvisunleashed@gmail.com
