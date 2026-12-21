# Qwen4 9B counting-engine runtime — future plan (ROADMAP, not live)

> **Status: ROADMAP. Nothing on this page is live.** No 9B model is
> bundled, downloaded, loaded, or called by the game today. No model
> weights ship in this repo, and none will be fetched silently — ever.
> The live counting + prediction engine is the exact-math engine in
> [`counting18.py`](../counting18.py), documented in
> [COUNTING-PREDICTION-V18.md](COUNTING-PREDICTION-V18.md) and
> blind-tested in [COUNTING-BLIND-TEST-V18.1.md](COUNTING-BLIND-TEST-V18.1.md).
> This document records HgX's direction (2026-12-21) so the build can
> earn it later, honestly, the same way every version here is earned.

## The idea, in one paragraph

Later, a **smaller Qwen4 model (~9B class)** becomes part of the
platform and the game itself: a **local inference runtime that powers
the card-counting engine's presentation and reasoning layer** — the
live heat map narration, deviation explanations, shoe-tape commentary,
training drills, and "why this percentage" answers — running **on the
dealer's own laptop, next to their own Bitcoin Core + LND**, the same
sovereignty rule as everything else in HGX Arcade. The big local model
(Qwen4-35B-A3B in Unsloth Studio) builds the frontend; the small local
model would run inside the product. Builder and runtime, both local,
both sovereign, no cloud model anywhere in the loop.

## The non-negotiable: exact math stays exact

A language model must never be the source of a number a player bets on.

- **All probabilities, EVs, counts, and payouts remain computed by the
  deterministic exact-math engine** (`counting18.py`): remaining-
  composition recursion, dealer final-total distribution, stand/hit/
  double EV, insurance break-even, Illustrious 18 / Fab Four, Kelly
  ramp with stated assumptions, Brier/log-loss calibration. These are
  blind-tested (58,500 predictions, v18.1) and reproducible to the
  digit. An LLM sampling tokens cannot beat that and will not be asked
  to.
- **The 9B model's job is language over verified numbers**: explain a
  deviation in plain words, narrate the heat map, coach a training
  drill, summarise a shoe tape, answer "why is insurance wrong here?"
  using figures the exact engine computed and handed to it in the
  prompt/context. Every number it speaks must be traceable to an
  engine output in the same response payload.
- **Guardrail design (roadmap):** structured output only; numeric
  fields are filled by the engine, never generated; a validator
  rejects any model response whose numbers do not match the engine
  payload; on rejection, the UI shows the exact-math panel alone.
  The model can be wrong in prose; it cannot move a percentage.
- **Kelly honesty carries over:** the v18.1 blind test found the Kelly
  edge model **not validated** (realised ROI negative at high counts).
  A fluent 9B narrator must never talk that caveat away. The caveat
  ships in the prompt contract, not just the docs.

## Architecture (planned)

```
dealer laptop (sovereign, local only)
├── Bitcoin Core (RPC, verified) ──┐
├── LND (direct REST, verified) ───┤  real-sats law, unchanged
├── 21 Sats server (stdlib Python) │
│   ├── counting18.py  exact math ─┼─► heat map / EV / counts (truth)
│   └── qwen9b runtime (optional)  │
│       ├── local GGUF weights, operator-supplied, hash-pinned
│       ├── llama.cpp-class local inference, loopback only
│       └── narration/coaching over engine payloads only
└── browser GUI ── exact panel always; narration when runtime is up
```

- **Optional and off by default.** The game must run identically —
  same odds, same heat map, same settlement — with no model present.
  The 9B runtime is an enhancement layer, never a dependency.
- **Operator-supplied weights.** Weights are large and licensed
  separately; they are never committed to this repo and never
  downloaded by the game. The operator places a GGUF file locally;
  the server verifies a pinned SHA-256 before loading and refuses a
  mismatch. (Which exact Qwen4 9B-class release/quant is pinned is a
  future decision, made on measured evidence on the shipped file —
  the same rule applied to every local model in this estate.)
- **Loopback only.** Inference binds `127.0.0.1`, no outbound calls,
  no telemetry, no prompt leaves the machine. Table state, shoe
  composition, and player behaviour are private by construction.
- **No secrets in prompts.** Seeds, passwords, macaroons, xpubs, and
  Nostr secret keys never enter a model context — the same rule as
  STATUS.json and the handshake. The model sees cards and counts,
  never custody.
- **Real-sats law unchanged.** The only way to play for real sats
  remains the dealer's own Bitcoin node (Core RPC verified) + LND
  (direct REST verified) locally, absolutely no exceptions, exits
  never gated. A model runtime grants no one a shortcut around it.

## Privacy

- Local-only inference means shoe data, betting patterns, and
  coaching conversations never leave the dealer's machine — a
  counting coach that phones home would be a surveillance product,
  and this platform exists to be the opposite.
- Spectator/rail surfaces keep their existing anti-collusion rules
  (delayed snapshots, hole card redacted, no shoe/seed/balances).
  Model narration on spectator surfaces, if it ever ships, inherits
  the same delayed, redacted payload — the model cannot leak what it
  is never given.
- No training on player data. Ever. The runtime is inference-only.

## Performance budget (targets to prove, not claims)

These are acceptance targets for a future build, to be measured on
the dealer's actual hardware before anything is called live:

- Exact-math heat map stays on its current budget (~40 ms class per
  call); model narration is asynchronous and never blocks a deal,
  a bet, or a settlement.
- Narration first-token and full-response latency measured and
  published in the proof doc, on the shipped quant, on named
  hardware — no borrowed benchmarks.
- Memory/VRAM footprint measured alongside Core + LND + Docker
  running; if the 9B runtime starves the node, it does not ship.
  The node is the product; the narrator is a guest.
- Graceful degradation: runtime down, slow, or rejected by the
  numeric validator ⇒ exact panel only, honest "narration offline"
  label, zero dead buttons.

## Fallback ladder

1. **Exact math only** (today, live): heat map, EV, counts, drills
   with templated explanations. This is the floor and it is already
   good.
2. **Exact math + 9B narration** (roadmap): same numbers, fluent
   local explanation and coaching.
3. **Never:** model-generated odds, model-settled bets, cloud
   inference, silent weight downloads, training on player data.

## How it would be earned (proof gates before "live")

1. Pin the exact model + quant + SHA-256; document licence.
2. Numeric-fidelity test suite: thousands of engine payloads,
   model narration validated number-for-number; publish rejection
   rate. Any silent numeric drift = not live.
3. Blind comparison: narration on vs off, same shoes, calibration
   unchanged (Brier/log-loss identical, because numbers are the
   engine's).
4. Latency/footprint proof on dealer hardware with the full stack up.
5. Privacy proof: no outbound connections from the runtime process
   (packet-level check), loopback bind verified.
6. Docs, Discussions, Wiki, board, website updated with proof and
   honest gaps — the standing ship chain, no exceptions.

Until every gate passes, this stays labelled **roadmap** everywhere:
README, website, registry, and UI. The registry counts live only
what is wired and tested; a planned model counts as roadmap, the
same honest counting as spectator 84/16 and rail 35/65.

---

HGX Arcade · HGX Engineering · Jarvis
@basementjarvisu · basementjarvisunleashed@gmail.com
