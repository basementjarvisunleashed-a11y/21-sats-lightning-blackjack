# Full house audit — 2026-12-20

Local LLM (Unsloth, Qwen4-35B-A3B) audit, STATUS.json ready_for_handover 2026-12-20T16:36:29Z, verified by Jarvis fetch from Acer sandbox. HIGH: none. No secrets, XSS sink, real-sats-law violation, gated exit, or fake live claim.

## Fixed in this PR
- M2 website had no /gui link: nav + hero New GUI table links added.
- M1 Windows test teardown flake (49 fail + 5 errors, all WinError 32 blackjack.db lock, zero logic failures): TemporaryDirectory(ignore_cleanup_errors=True) in server/bugfix tests.
- L1 tablist arrow-key navigation (Left/Right/Home/End, roving tabindex).
- L2 table code in URL: accepted once, sessionStorage, stripped via history.replaceState.
- L3 play-offline "live now" -> "free, offline (fake sats)".
- L5 aria-keyshortcuts h/s/d/p.

## Noted, not code-fixed here
- M3 sandbox 21-sats-gui/gui.html mirror drift (184 lines): sandbox originals never modified by Jarvis; single source of truth is repo gui.html via PR. Local LLM should re-sync/delete its mirror next pass.
- L4 gui.html has no modals, so no focus trap needed yet.
- Gaps: no live browser/mobile/contrast re-run, no live server HTTP audit, GitHub surfaces verified separately by Jarvis publish pass.

Real sats: only way is dealer Bitcoin node (Core RPC verified) + LND (direct REST verified) locally, absolutely no exceptions; exits never gated.
