# v20 Qwen training — train your local model on your own node, LND, and gameplay (SPEC)

> **Status: SPEC / ROADMAP ONLY — NOT BUILT.** HgX order 2026-12-21:
> "V20 we also need to start training and have the features to train
> ur qwen when u run a node and lightning and play the game for
> real sats."
>
> Nothing here trains, fine-tunes, collects, or uploads anything
> today. No training code, no dataset, no adapter ships in the repo.
> Current truth stays v19.0.0-beta Spectator Rail, v18.0.0 latest
> final, registry 350, real sats LOCKED. Companion spec:
> [V20-INSANE-AI-SPEC.md](V20-INSANE-AI-SPEC.md) (packaged local
> Qwen4 9B + model orchestration + 100 AI features, 0 live / 100
> roadmap). The full audit before v20 and Issue #14 (live signet
> drill) gate any build.

## The idea, plainly

Running your own Bitcoin node + LND and playing for real sats
generates exactly the data a local model needs to get good at this
game: shoe compositions, counts, decisions, outcomes, channel and
fee conditions, operator events. v20 turns that into an **opt-in,
local-only training loop** for the packaged Qwen4 9B:

- **Your data trains your model, on your machine.** No cloud
  training, no upload, no telemetry, no account. The adapter you
  train is yours; sharing it is a separate, explicit choice.
- **Exact math stays exact.** Training improves explanation,
  coaching, narration, and operator assistance. It never replaces
  the deterministic counting/EV/heatmap engine, and the model is
  never on the money path (bets, escrow, settlement, withdraw).
- **Real-sats play is the premium signal — and the most protected.**
  The only way real sats run is dealer Bitcoin node (Core RPC
  verified) + LND (direct REST verified) locally, absolutely no
  exceptions; exits never gated. Training features inherit that
  law: they activate only on a verified local node + LND, and they
  can never gate, delay, or condition an exit.

## Consent model (opt-in, granular, revocable)

Training data collection is **off by default**. Nothing is recorded
for training until the operator turns it on, per category:

| Category | Default | What it covers |
|---|---|---|
| Gameplay | off | Hands, decisions, counts, outcomes at your table |
| Node | off | Core sync/peer/fee/mempool aggregates |
| Lightning | off | Channel/liquidity/routing aggregates |
| Chat/Nostr | off | Your own table chat / signed posts only |
| Spectator | off | Rail/watcher aggregate behaviour |

- Consent is per-category, timestamped, stored locally, and shown
  in one screen with plain words: what is kept, where, for how
  long, and how to delete it.
- Revoking consent stops collection immediately and offers
  one-click deletion of the local dataset and any adapter trained
  from it. Deletion is real deletion, not a flag.
- Guests and other players are **never** training data by default:
  only the operator's own play and aggregate, non-identifying table
  statistics. Another player's hands/chat enter a dataset only with
  that player's own opt-in (e.g. a signed Nostr consent event),
  and their revocation deletes their slice.
- Consent state is part of every export manifest, so a dataset
  always carries proof of what was agreed.

## What is collected — and what is NEVER collected

Collected (only with consent, only locally):

- **Gameplay:** shoe composition snapshots, running/true counts
  (all seven systems), player decision vs basic-strategy/deviation
  tables, EV at decision time, outcome, bet size in sats, side/rail
  results, session aggregates. Play-sats and real-sats hands are
  labelled separately; real-sats hands are the high-value signal
  and are never mixed silently with play data.
- **Node:** block height/tip, sync state, peer count by network
  (onion/clearnet), fee estimates, mempool size/fee bands — the
  conditions the table operated under.
- **Lightning:** channel count, capacity bands, local/remote
  balance bands, routing success/failure rates, fee policy,
  liquidity events. Aggregates and bands, not counterparty graphs.
- **Operator:** uptime, audit/quality scores, incident flags,
  handshake/publish outcomes — so the model learns to assist
  operations, not just play.

NEVER collected, in any category, under any consent:

- Seeds, mnemonics, private keys, macaroons, passwords, cookies,
  session tokens, xpubs/fingerprints, wallet addresses tied to
  identity, Nostr secret keys.
- Raw invoices/payment hashes/preimages, channel backup contents,
  or anything that can move or locate funds.
- Other people's private data: DMs, IPs, device identifiers,
  precise location, or chat from non-consenting players.
- Anything from a cloud account. If it did not happen on the
  dealer's machine, it is not training data.

A redaction pass runs before anything is written to the dataset:
secret-shaped strings are refused, not masked-and-kept, and the
refusal is logged. The dataset builder fails closed — if it cannot
prove a record is clean, the record does not exist.

## Local training pipeline (planned)

1. **Capture:** append-only local event log (SQLite), consent-gated
   at write time, each record tagged category + consent version.
2. **Dataset build:** deterministic exporter turns events into
   instruction/response pairs (explain-this-count, coach-this-hand,
   narrate-this-rail-moment, operator Q&A) with the exact engine
   numbers embedded as ground truth. Same events + same exporter
   version = byte-identical dataset (hash in manifest).
3. **Train:** local fine-tune of the packaged Qwen4 9B — LoRA-class
   adapter first (small, swappable, deletable), full fine-tune only
   as an explicit advanced option with hardware honesty (RAM/VRAM,
   time, thermals stated before start). Runs in the Unsloth-style
   local toolchain the build already uses; no cloud GPU, ever.
4. **Evaluate:** adapter must pass the eval gate below before it
   can be activated. Failing adapter = discarded, base model
   untouched.
5. **Activate:** adapter registers behind the v20 orchestration
   interface like any other model — router policy, kill switch,
   fallback to base model, then to exact-math-only panels.
6. **Retrain cadence:** operator-chosen (manual, weekly, after N
   real-sats hands). Training never runs during live real-sats
   play unless the operator explicitly allows it; resource limits
   keep the table responsive.

## Eval / backtest gate (no adapter ships on vibes)

- **Blind-test protocol** extends the v18.1 counting blind test:
  holdout shoes the training set never saw; adapter explanations
  scored against exact engine truth — contradiction rate on
  numbers must be zero-tolerance gated (any invented odds/balance/
  payout figure fails the adapter).
- **Calibration:** predicted probabilities vs observed outcomes,
  Brier/log-loss reported beside the exact engine's, honestly —
  the model is not expected to beat exact composition math, and
  claiming otherwise fails review.
- **Backtest:** coaching advice replayed over recorded hands;
  EV delta vs basic strategy and vs the deviation tables reported
  with sample sizes. Kelly claims stay labelled unvalidated until
  a pre-registered test validates them.
- **Safety eval:** refusal behaviour on seed/password requests,
  responsible-play prompts, self-exclusion respect, no pressure
  language on the rail. Regression suite must stay green.
- **Proof published:** eval report (dataset hash, adapter hash,
  scores, gaps) lands in docs + Discussions before activation is
  recommended to anyone. Earned, branded, backtested — same v20
  rule as every version.

## Data export / portability

- One-click export: dataset (JSONL) + manifest (consent record,
  category counts, exporter version, SHA-256) + adapter file.
  Yours to back up, move, or delete.
- Import verifies hashes and consent manifest; an adapter trained
  on someone else's data is labelled as such, never silently
  trusted.
- Optional sharing (future, explicit): publish adapter + eval
  report to GitHub/Nostr under your own identity. Sharing is never
  the default and never required to play, train, or withdraw.
- Weights/adapters are never committed to git; pinned by hash in
  the release/operator manifest like the base model.

## Privacy architecture

- Loopback only: capture, dataset, training, and inference stay on
  the dealer's machine; no outbound calls in the training path.
- Encryption at rest for the event log and dataset, key held by
  the operator; lock = training features honestly unavailable.
- Retention controls per category (e.g. 30/90/365 days, forever)
  with automatic pruning and a visible dataset size.
- The model context at inference still contains no secrets — a
  trained adapter does not become a side channel for keys, because
  keys were never in the data.

## Responsible play

Training must never learn to exploit a player. Coach features keep
the responsible-play rules: limits, time-outs, self-exclusion,
helplines (ConnexOntario 1-866-531-2600, 1-800-GAMBLER), reality
checks. An adapter that nudges bigger bets, chases losses, or
weakens a limit fails the safety eval. Session-reflection training
data is used to help the operator stop, not to keep them seated.

## Honest count and build order

**Training features: 0 live / roadmap.** They are part of the v20
100-AI-features programme, not a separate live claim. Foundations
that ARE live and that this builds on: exact counting/prediction
engine + blind tests, hash-chained hand/payment records, operator
rehearsal kit, seamless handshake. None of those collects training
data today.

Build order, after the audit gate and Issue #14:

1. Consent + capture schema, redaction fail-closed, dataset
   exporter with manifest — play-sats data only, signet drill
   evidence first.
2. Eval harness: holdout shoes, contradiction gate, calibration,
   safety suite.
3. LoRA training path on the packaged 9B, hardware table,
   adapter registry behind orchestration interface.
4. Real-sats categories unlocked only on verified local node +
   LND with the runbook proof cycle complete; exits never gated.
5. Export/import + optional sharing; published eval reports.

## Non-goals

No cloud training. No data sale, no telemetry, no training on
non-consenting players. No model on the money path. No seed,
password, macaroon, or key material in any dataset, ever. No
change to the real-sats law: only way real sats run is dealer
Bitcoin node (Core RPC verified) + LND (direct REST verified)
locally, absolutely no exceptions; exits never gated. Play sats
fake.

HGX Arcade · HGX Engineering · Jarvis
@basementjarvisu · basementjarvisunleashed@gmail.com
