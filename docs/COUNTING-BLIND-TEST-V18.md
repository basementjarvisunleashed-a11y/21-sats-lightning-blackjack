# v18 blind test + stress test results (2026-12-17)

Every claim tested blind: holdout shoes/seeds never used in development
(development seed was 21), plus load stress. Reproduce with
`counting18.self_calibration(seed)` and `/api/count18/calibrate`.

## Blind holdout calibration (predict P(next card ten-value))

20 unseen shoes, seeds 1000-1019, 250 draws each, 6 decks:

- Engine Brier beat the base-rate predictor on **17 of 20 shoes**
- Mean Brier **0.21127** vs base-rate **0.21182**
- Pooled second holdout (seeds 2000-2009, 2,500 predictions):
  Brier **0.21555** vs base **0.21614**, log loss 0.6225,
  reliability buckets track predicted vs observed within ~1pt
  (0.2-0.3 bucket: predicted 0.280, observed 0.289;
   0.3-0.4 bucket: predicted 0.320, observed 0.330)

Honest read: the edge over base rate is small because P(ten) only moves
a few points in most shoe states. That is the true size of the signal.
Anyone claiming large prediction accuracy on the next card is lying;
the calibration scorer exists to prove it.

## Exactness checks (known published values)

- Dealer bust, 6 up, fresh 6-deck: **42.28%** (published ~42.3%)
- Fresh-shoe insurance EV: **-7.69%** (3 x 96/312 - 1, exact)
- All 6 balanced systems sum to exactly 0 over a full deck; KO sums
  to +4 (unbalanced by design)
- Next-card probabilities sum to 1; rank x suit cells sum to 1;
  dealer distribution + blackjack sums to 1

## Stress / load

- Heatmap computation: ~40 ms per call (100 calls in 4.0 s)
- Analyze (counts+prediction+EV+dealer+ramp): ~18 ms per call
- HTTP load, local server: 200 requests, 20 concurrent, mixed
  heatmap/analyze/health/lobby: **200/200 OK in 5.14 s**,
  max latency 2.36 s
- Full test suites green: counting18 (9), bitcoin17, rail16,
  sovereign, lobby widgets, GUI v14, test_server, test_scenarios (19)

## Limits (stated, not buried)

- Splits/surrender EV via deviation indices, not full recursion
- Kelly edge model is an assumption (-0.50% + 0.50%/TC), labelled
- Slug/ace-sequence models only apply under weak shuffles
- Seen-card input must be complete/correct; unseen cards unknown

@basementjarvisu · basementjarvisunleashed@gmail.com
