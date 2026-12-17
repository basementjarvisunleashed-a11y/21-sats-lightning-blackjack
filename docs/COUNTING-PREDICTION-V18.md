# v18 — Counting + Prediction Engine

The best prediction engine possible is **exact math over what remains**.
Nobody can know the next card. What can be known — exactly, with no
infinite-deck shortcuts — is the remaining composition of the shoe and
every probability that follows from it. That is what `counting18.py`
computes, and every claim it makes can be checked with the calibration
scorer instead of believed.

## Counting systems (all four, running + true count)

| System | Tags | Notes |
|---|---|---|
| Hi-Lo | 2–6:+1, 7–9:0, T/A:−1 | Balanced; true count = RC ÷ decks left |
| KO | 2–7:+1, 8–9:0, T/A:−1 | Unbalanced; IRC = 4−4·decks, key count, pivot +4 |
| Omega II | 2,3,7:+1, 4,5,6:+2, 8:0, 9:−1, T:−2, A:0 | Balanced; ace side count with adjustment |
| Wong Halves | 2:+.5, 3,4,6:+1, 5:+1.5, 7:+.5, 8:0, 9:−.5, T/A:−1 | Balanced, fractional tags |

Plus: deck penetration, decks remaining, ten-density, ace-density, and a
card-by-card shoe-tracking tape (`/api/count18/tape`).

## Prediction (exact, composition-dependent)

- **Next card:** exact probability of every rank, suit, and value class
  (low 2–6 / neutral 7–9 / ten-value / ace), best-guess rank + class with
  their honest probabilities (best single rank is usually under 10%),
  P(blackjack in next two cards).
- **Dealer:** exact final-total distribution (17–21, blackjack, bust) by
  recursion over the remaining composition. Fresh 6-deck, dealer 6 up:
  bust 42.28% — matches published tables.
- **EV:** exact stand / hit / double EV per unit, recomputing the dealer
  distribution as cards are drawn; P(bust if hit), P(improve if hit).
  Splits/surrender are handled by the deviation indices, labelled as such.
- **Insurance:** exact EV = 3·P(ten in hole) − 1; break-even at P = 1/3.
  Fresh shoe: −7.69% (decline). Rich shoe flips it positive.

## Decisions

- **Illustrious 18 + Fab Four** deviation indices evaluated at the
  current Hi-Lo true count, with per-hand advice.
- **Kelly bet ramp:** edge model stated openly (−0.50% base, +0.50% per
  true count, variance 1.26), full/half-Kelly sizing in sats, unit ramp,
  table min/max caps. Negative edge = minimum bet or walk away.

## Calibration — proof, not promises

`/api/count18/calibrate` runs a deterministic self-test: predict P(ten)
before each draw from a real shuffled shoe, then score with **Brier
score, log loss, and reliability buckets** against the base rate. Any
prediction claim — ours or anyone's — should survive this test or be
ignored. Seed 21, 200 draws: Brier 0.1988 vs base-rate 0.1948 (that shoe
ran ten-poor; variance is real and reported, not hidden).

## Training

`/api/count18/train?seed=N` deals a deterministic drill (same seed = same
drill for every student) with quiz + answers: running/true/KO counts,
P(next ten), most likely rank. The lobby has a live shoe tracker: type
seen cards, press **Count + predict**.

## API

```
GET /api/count18                              engine capabilities
GET /api/count18/analyze?seen=2s,3h,4d&hand=10,6&dealer=10
GET /api/count18/counts?seen=...&decks=6
GET /api/count18/predict?seen=...
GET /api/count18/dealer?seen=6s&dealer=6
GET /api/count18/ev?seen=10s,6h,10d&hand=10,6&dealer=10
GET /api/count18/insurance?seen=...
GET /api/count18/deviations?tc=3&hand=10,6&dealer=10
GET /api/count18/ramp?tc=3&bankroll=210000
GET /api/count18/calibrate?seed=21&draws=200
GET /api/count18/train?seed=21&cards=12
GET /api/count18/tape?seen=...
```

Seen cards use rank+suit (`As`, `10h`, `Kd`); suit is optional.
Health version 18, registry 327. Real sats stay gated in beta.

@basementjarvisu · basementjarvisunleashed@gmail.com
