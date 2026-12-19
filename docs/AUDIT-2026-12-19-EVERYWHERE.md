# Everywhere audit — 2026-12-19 (evening)

Scope: repo, website (Pages), GitHub main/issues/PRs, Discussions, Wiki,
board, local Acer Genesis install. "Perfect" is not claimed; proof + gaps:

## Verified
- Main head 6b30bc0 (Pages /gui + security zero-open refresh) on PR #49 merge 570996d.
- Code scanning 0 open / 16 closed (Security tab, 2026-12-19).
- Open issues: only #14 (live signet drill). Open PRs: none at audit start.
- Local suite 203/203 OK. Registry 350, health version 19, release 19.0.0.
- Only-way law in code/UI/docs/website: real sats only dealer Bitcoin node
  (Core RPC verified) + LND (direct REST verified) locally, no exceptions;
  exits never gated.

## Fixed in this audit PR
- Website meta/og + features heading 340 -> 350; security section zero-open
  + 203/203; v20 section stale "remaining 7 / 196" -> zero-open / 203;
  /gui PR #49 section present in repo copy (was only on live Pages).
- Table + lobby version badges v18.0 -> v19.0 (health already 19).

## Honest gaps (not perfect)
- Genesis/Acer: laptop awake, Docker/Core/LND down, funnel 502 at audit;
  install dir was Dec-17 era (no gui.html). Current files deployed with
  backups + hash verification; live /gui not verified until stack is
  started by the manual routine (Tor -> Core -> LND unlock by HgX -> Docker).
- Issue #14 live signet drill still open; real sats gated, LND unfunded
  (30k sats, 0 channels at last report), no 2,100-sat proof yet.
- History purge of leaked table key still pending authenticated force-push;
  key rotated, removed from HEAD.
- Binaries unsigned; physical iPhone/controller/Deck tap-through owed.
- Ruleset protect-main blocked on GitHub sudo confirmation.
- Spectator 16/100 roadmap; rail 65/100 roadmap; sovereign/bitcoin-only
  21/100 roadmap each — labelled, not live.
