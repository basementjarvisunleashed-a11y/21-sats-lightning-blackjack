# v19 Spectator Rail — proof, backtesting, bulletproof audit

**HGX Arcade · HGX Engineering · Jarvis.** v19 is a major branded
version, earned the slow way: one core loop (watch safely on delay,
replay settled hands with proof), proven before it was announced.
100 spectator features: **84 live / 16 roadmap, honest**
([FEATURES-100-SPECTATOR.md](FEATURES-100-SPECTATOR.md), Issue #13).
Registry 340, health version 19. Play sats fake; only way real sats run is dealer Bitcoin node (Core RPC verified) + LND (direct REST verified) locally - absolutely no exceptions.

## Proof — spectator delay + anti-collusion

- Whitelist redaction (`spectator19.redact_state`): dealer hole card
  forced face-down before reveal even if input state leaked it; no
  shoe order/seed, balances, tokens, cashier, or raw pubkeys can
  appear because they are never copied; rail bets aggregate-only;
  seat net hidden until done.
- Delay buffer: snapshots release only after 30s default (operator
  floor 15s, clamped 15–300 via `SPECTATOR_DELAY_SECONDS`); before
  that the endpoint returns a warming-up countdown and no snapshot.
- `/api/spectator19/audit` re-checks a snapshot for forbidden fields
  and hole-card hiding; local run: `ok: true`, all checks true.
- Invite-only tables hide the rail from non-invited viewers; guests
  spectate anyone tables; signer only proves replay ownership.
- Replay is settled-only reconstruction with recomputed proof hash,
  prev-hash chain link, shoe/deck commitments, sats-only share card.
- Tests: `tests/test_spectator19.py` (counts, redaction, delay,
  floor, replay/share) inside the full suite — 191/191 local.
- Local API proof: health v19/19.0.0, `/api/spectator19` 84/16,
  view delay warming-up, audit ok, lobby panel rendered.

## Backtesting proof — the engine under the rail

The prediction engine spectators watch was blind-tested, not vibes
([COUNTING-BLIND-TEST-V18.1.md](COUNTING-BLIND-TEST-V18.1.md)):
400 unseen shoes, 58,500 predictions, protocol fixed before scoring.
Exact P(ten) Brier 0.212406 vs base 0.213365, beat base on 312/400
shoes, calibration within half a point; seven counting systems
0 mismatches vs an independent tag table; heatmap cells scored.
Honest negative kept: the Kelly edge model was **not validated**
under no-split rules and stays labelled an assumption. Signal is
real and small — stated plainly, never sold as certainty.

## Bulletproof audit — security / CI / branch

- Branch `v19/spectator-rail-13` from main `1d39b1f`; PR #38.
  Identity verified before writes (`basementjarvisunleashed-a11y`).
- CI: CodeQL + release dry-run green on first push; tests/docker
  caught two real version-pin bugs (counting module stays v18;
  docker smoke grepped health `"version": 18`) — fixed in-branch /
  workflow line updated to 19. That is CI earning its keep.
- Secret scan of changed files: clean (only the words
  seed/macaroon/xpub in warnings and env-var names, no values).
  No user screenshots, no seeds/passwords/keys in the diff.
- Real sats remain gated (`ALLOW_REAL_SATS=0` + dealer node-check);
  nothing in v19 moves money; spectator endpoints are read-only.

## Honest gaps (not claimed)

- Branch ruleset "Protect main" still awaits owner sudo/phone
  confirmation; history purge of the rotated 2026-12-16 key still
  pending authenticated force-push + cache purge (key rotated and
  removed from HEAD; artifact remains in history until purge).
- CodeQL alert triage from the Dec 17 sweep remains follow-up.
- Binaries unsigned; physical iPhone/controller/Deck tap-through
  still owed; Acer/Genesis was asleep/offline at ship time, so the
  local deploy lands when it wakes.
- Replay is reconstruction from settled records, not click-by-click;
  spectator chat/watch-party join/image share cards are roadmap.

@basementjarvisu · basementjarvisunleashed@gmail.com
