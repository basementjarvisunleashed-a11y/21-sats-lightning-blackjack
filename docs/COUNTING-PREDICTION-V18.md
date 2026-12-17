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

## Live heat map — % chance of everything, always

`GET /api/count18/heatmap?seen=...&hand=10,6&dealer=10` returns, in one
call (~35 ms): next-card rank x suit probability cells, stand-EV heat
grid (player totals 12-21 x dealer upcards 2-A), hit-bust probability
per total, dealer distribution per upcard, and every outcome that
matters to viewers/guests/players/rail bettors: P(next ten/ace/low),
P(blackjack next two), dealer bust vs 6/10, insurance verdict, action
EVs, deviation advice, Kelly bet. The lobby renders it as a live heat
map auto-refreshing every 5 seconds from the shoe tracker.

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
Health version 18, release 18.0.0 final, registry 330. Real sats stay gated until the operator proof cycle.

@basementjarvisu · basementjarvisunleashed@gmail.com

## Chronological evolution: from desk calculators to exact composition

| Era | Milestone | What it added | Limit it hit |
|---|---|---|---|
| 1956 | Baldwin, Cantey, Maisel, McDermott — "The Optimum Strategy in Blackjack" (Four Horsemen of Aberdeen) | First mathematically correct basic strategy, desk calculators | Fresh-deck aggregate; no memory of dealt cards |
| 1962 | Edward Thorp, *Beat the Dealer* (IBM 704) | Ten-Count: composition changes expectation; counting is born | Ten-count hard to run at table speed |
| 1963/1966 | Harvey Dubner Hi-Lo, in Thorp's revised edition; Julian Braun's computer work | +1/0/−1 point count a human can actually keep | One number compresses the whole shoe |
| 1971 | Lawrence Revere, *Playing Blackjack as a Business* | Player-friendly charts, Revere Point Count | Still linear tags |
| 1975 | Stanford Wong, *Professional Blackjack* | Wong Halves (BC 0.99), full index tables, back-counting ("Wonging") | Fractional tags, hard for humans |
| 1979 | Peter Griffin, *The Theory of Blackjack* | Effect-of-removal; BC/PE/IC machinery to grade any count | Analytic, not a table system |
| 1980s | Hi-Opt I/II (Humble/Cooper), Omega II (Carlson), Zen + Red Seven (Snyder) | Level-2 tags, ace side counts, PE up to 0.67 | Complexity vs tiny gain in shoe games |
| 1994 | Arnold Snyder, *The Blackjack Shuffle Tracker's Cookbook*; George C, *Shuffle Tracking for Beginners* (1996) | Slug/segment tracking mathematics | Weak shuffles only; two-pass/CSM kill it |
| 1997 | Don Schlesinger, *Blackjack Attack* | Illustrious 18 + Fab Four (80–85% of index EV), SCORE | Indices are Hi-Lo approximations |
| 1998 | Fuchs & Vancura, KO | Unbalanced count, no true-count division | PE only ~0.55 |
| 2004 | David McDowell, *Blackjack Ace Prediction* | Ace sequencing popularised | Snyder showed parts of its math faulty |
| Modern | Computer perfect/composition-dependent strategy | Exact remaining-composition recursion: dealer dist, action EV, next-card odds — no tag compression at all | Needs a computer; unseen cards still unknown |
| **v18 here** | **HGX counting + prediction engine** | 7 systems with BC/PE/IC, exact composition EV/heatmap, indices, Kelly, calibration scoring, slug + ace-sequence models with honest limits, live UI | Same honest limit: odds, never certainty |

## Systems compared (published BC / PE / IC)

| System | Level | BC | PE | IC | Best for |
|---|---|---|---|---|---|
| Hi-Lo | 1 | 0.97 | 0.51 | 0.76 | All games, learnable |
| KO | 1 unbalanced | 0.98 | 0.55 | 0.78 | Shoe, no division |
| Omega II | 2 | 0.92 | 0.67 | 0.85 | Playing decisions + ace side count |
| Hi-Opt II | 2 | 0.91 | 0.67 | 0.91 | Insurance + playing, ace side count |
| Zen | 2 | 0.96 | 0.63 | 0.85 | Balanced all-round |
| Mentor | 2 | 0.97 | 0.62 | 0.80 | Balanced all-round |
| Wong Halves | 3 | 0.99 | 0.56 | 0.72 | Betting accuracy ceiling |
| Exact composition (v18) | computer | — | — | — | No compression: the shoe itself is the count |

BC = betting correlation, PE = playing efficiency, IC = insurance
correlation (Griffin effect-of-removal). Shoe-game edge comes mostly
from bet variation, so BC dominates; PE matters more in 1–2 deck games.
The BC gap Hi-Lo→Wong Halves is 0.02 — real, small, and exactly why a
computer should just use the exact composition instead of better tags.

## Shuffle tracking + ace sequencing (modelled, honest)

`/api/count18/segments` reports slug richness per segment;
`/api/count18/ace-sequence` models key-card windows. Literature limits:
each riffle roughly doubles slug length and halves density (two riffles
practical ceiling), modern two-pass shuffles and continuous shufflers
destroy the map, sequencing adjacency survives only weak shuffles, and
it is easy to fool yourself into an edge that is not there. Knowing an
ace comes first is worth ~50% — if it actually lands first.

Blind/stress results: [COUNTING-BLIND-TEST-V18.md](COUNTING-BLIND-TEST-V18.md)

## Sources

- Systems/efficiencies: https://www.qfit.com/card-counting.htm ·
  https://www.blackjackinfo.com/card-counting-efficiency-calculator/ ·
  https://casinogamessimulator.com/blackjack/card-counting/
- Illustrious 18 / Fab Four (Schlesinger, via Wizard of Odds):
  https://wizardofodds.com/games/blackjack/card-counting/high-low/ ·
  https://www.twentyonetrainer.com/illustrious-18
- Composition-dependent exact EV: https://www.oddsofblackjack.com/research/methodology ·
  https://www.ryanhmckenna.com/2023/06/deriving-perfect-strategy-for-blackjack.html
- Shuffle tracking / ace sequencing: https://en.wikipedia.org/wiki/Shuffle_track ·
  https://www.lasvegasadvisor.com/gambling-with-an-edge/shuffle-tracking-ace-sequencing/
- History: https://payoutcompass.com/games/blackjack/history/ ·
  https://blackjackhana.com/resources/history-of-card-counting/
