# Copilot / agent instructions - 21 Sats Lightning Blackjack

HGX Arcade. Bitcoin-only, provably fair, counting + prediction + heatmap, Nostr, self-host node/LND.

> **GUI handover note (2026-12-19):** the new `gui.html` front end is complete and audited —
> see `MUSE-HANDOVER.md` at repo root for the full feature-coverage audit, the Wallet tab
> (faucet/ledger/withdraw), and the platform-standard additions (responsible-play panel,
> skip link, high-contrast + forced-colors support, theme-color). Do not regenerate or
> replace `gui.html` without preserving these.
>
> **Standing handshake (2026-12-19):** every GUI the local LLM makes in Unsloth
> Studio on the Acer goes through `docs/UNSLOTH-GUI-HANDSHAKE.md` — Jarvis
> fetches, verifies, fixes, PRs, merges, publishes website/GitHub/Discussions/
> Wiki/board, deploys Genesis. No merge if the Acer file is not newer than main.
>
> **24/7 status sync (2026-12-19):** Unsloth runs 24/7; the local LLM maintains
> `STATUS.json` in its sandbox root and Jarvis fetches it + a hash manifest,
> builds a status profile (`tools/unsloth_status.py`), and syncs only on
> ready_for_handover + hash changed + gui differs from main. Design:
> `docs/UNSLOTH-STATUS-SYNC.md`. No STATUS.json = WATCH, never merge.
> Live 2026-12-20: sandbox STATUS.json maintained by the local LLM;
> repo-root `STATUS.json` on main (`0f6fa3f`) is the published mirror —
> canonical signal is the sandbox fetch + hash manifest. All future
> changes via branch + PR + checks; Acer `gh` auth is transport, not
> a direct-to-main bypass.

> **Seamless pipeline (2026-12-20):** laptop → GitHub → website →
> Genesis is one loop (`docs/SEAMLESS-PIPELINE.md`). Jarvis polls
> STATUS + open PRs every 15 minutes (silent on no-change), runs
> `tools/seamless_pipeline.py check` for every update, merges only
> green PRs, publishes Discussions/Wiki/board/Pages from the
> generated checklist, deploys Genesis hash-verified. Main moved
> under a branch = reconcile onto current main, never force-push.

> **Seamless handshake v2 (2026-12-21):** no-intervention loop —
> `tools/seamless_pipeline.py` schema `seamless-pipeline/2`: both
> STATUS files mirrored identical (newest wins), `working` >2h /
> `ready_for_handover` >12h = STALE surfaced once, auto-handshake
> plan (green merge+publish, conflict reconcile, red fix never
> merge, pending silent). Poll executes the plan; only human gates
> = approval card, seeds/passwords, blocked/mainnet/funding.
> Heavy reference: `docs/SEAMLESS-PIPELINE.md`.

## Non-negotiables
- Fake sats by default; real sats GATED. Never open real-sats paths, never add custody, never handle seeds/nsec/macaroons.
- Honest status: roadmap is not live. Feature promotion requires code + tests + registry docs + /api/features + Wiki together.
- No dark patterns. Limits, cool-off, self-exclusion, exits never blocked. Responsible-play wording preserved.
- No secrets in code, issues, PRs, logs, or screenshots. Original art only (assets/), no copied casino art, no user screenshots without consent.
- No blank tabs/sections: empty, loading, error, and help states ship with every surface.

## Engineering
- Python stdlib / zero-dependency server; Docker path must keep working. Read README, docs/ARCHITECTURE.md, docs/TESTING.md first.
- Counting math (counting18.py): seven systems, EV/Kelly/deviations - show shoe state in tests, blind-test before claiming numbers.
- Accessibility: colour + number (never colour alone), keyboard, screen-reader labels, contrast on blue felt.
- Small focused PRs, test evidence, responsible-play impact, rollback notes. CODEOWNERS review for engine/security paths.

## Links
Wiki, docs/README.md, docs/GITHUB-CHECKLIST.md, Discussions - link them, do not duplicate stale claims.
