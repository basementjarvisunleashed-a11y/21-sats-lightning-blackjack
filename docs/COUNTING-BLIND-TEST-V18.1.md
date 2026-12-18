# v18.1 blind-test re-run — Issue #12 (2026-12-18)

Larger holdout re-run of the v18 counting/prediction blind test:
seven systems, heatmap cells, EV/Kelly vs shoe state. Protocol was
fixed before scoring; every number below is reproducible:

```bash
python3 tools/blind_test_v18_1.py > docs/COUNTING-BLIND-TEST-V18.1.json
```

Raw results: [COUNTING-BLIND-TEST-V18.1.json](COUNTING-BLIND-TEST-V18.1.json).
Previous run: [COUNTING-BLIND-TEST-V18.md](COUNTING-BLIND-TEST-V18.md)
(20 shoes). This run is ~12x the predictions.

## Protocol

- **Fit seeds 5000-5059** (6 decks, not scored): each counting system's
  true-count -> P(next ten) linear map is fitted here only.
- **Holdout seeds** (never used in v18 development or fitting):
  6 decks 10000-10199 (200 shoes), 2 decks 11000-11099,
  1 deck 12000-12099 — dealt to 75% penetration,
  **58,500 predictions**, scored overall and by penetration bucket
  (0-25 / 25-50 / 50-75%) and deck count.
- At every draw, before the card falls: exact composition probabilities
  (ten / ace / low / rank / rank x suit), all seven systems'
  running/true counts checked against an independent tag table
  transcribed separately in the harness, and each system's fitted
  P(ten). Brier + log loss vs a constant base-rate predictor.
- **EV/Kelly**: basic-strategy hand simulation, seeds 20000-21999
  (2,000 shoes, 83,420 hands, 6-deck S17, BJ 3:2, double any first
  two, **no splits/surrender/insurance** — labelled simplification, so
  absolute edge is worse than full basic strategy). Flat 1u vs ramp
  vs half-Kelly (capped 12u) by pre-hand Hi-Lo true count, realised
  edge by TC bucket, shoe-cluster bootstrap 95% CIs.

## Exact composition probabilities — calibrated, small signal

P(next card ten-value), 58,500 predictions:

| Predictor | Brier | Log loss |
|---|---|---|
| Exact composition | **0.212406** | **0.615700** |
| Constant base rate (0.3086) | 0.213365 | — |

Exact beat base rate on **312/400 shoes**. By penetration the gain
grows as the shoe depletes, exactly as theory says it should:
0-25% Brier 0.214413 vs base 0.214424 (a wash — fresh shoe, almost
no information), 25-50% 0.212185 vs 0.212919, 50-75% **0.210620 vs
0.212741**. By decks: 1-deck gain is largest (0.210325 vs 0.213705),
6-deck smallest (0.212676 vs 0.213272) — fewer decks, faster
composition change. P(ace) 0.071212 vs 0.071526 and P(low 2-6)
0.235193 vs 0.236321 also beat base.

Reliability (predicted vs observed): 0.2-0.3 bucket 0.2797 vs
0.2841 (n=20,157); 0.3-0.4 bucket **0.3205 vs 0.3205** (n=38,272);
0.4-0.5 bucket 0.4209 vs 0.4463 (n=475). The two big buckets track
within half a point. Extreme buckets (P>0.5, n=33) are noise and
are reported, not hidden.

Honest read, same as v18: exact probabilities are calibrated by
construction — they are combinatorics over the remaining shoe. The
test measures the *size* of the usable signal, and it is small:
P(ten) moves a few points in most shoe states. Anyone claiming
large next-card accuracy is lying; this harness exists to prove it.

## Seven systems — independent check + fitted P(ten)

All seven systems' running counts matched the independent tag table
at every one of the 58,500 states: **0 mismatches**
(Hi-Lo / KO / Omega II / Hi-Opt II / Zen / Mentor / Wong Halves).

Fitted TC -> P(ten) maps scored on the holdout (Brier; base 0.213365,
exact composition 0.212406):

| System | Brier | Log loss |
|---|---|---|
| Hi-Opt II | **0.212567** | 0.616085 |
| Omega II | 0.212685 | 0.616379 |
| Zen | 0.212707 | 0.616417 |
| Mentor | 0.212769 | 0.616561 |
| Hi-Lo | 0.212861 | 0.616773 |
| Wong Halves | 0.212866 | 0.616788 |
| KO | 0.213089 | 0.617332 |

Every system beats base rate; none beats exact composition — a
count is a lossy compression of the shoe, and the ranking matches
published insurance/playing efficiency (level-2 systems with ace
awareness on top, KO last for ten-prediction). Differences between
adjacent systems are tiny; do not over-read them.

## Heatmap cells

- Rank multiclass: Brier 0.918912 vs base 0.923077, log loss
  2.535761 vs ln(13)=2.564949.
- Rank x suit cells (the heatmap grid): Brier 0.976533, log loss
  **3.816656 vs ln(52)=3.951244** base.
- Stand-EV grid at 25/50/75% penetration scripted states: monotonic
  in player total vs 6 at all three depths; cells sum to 1
  (rounding <=0.000012); dealer bust vs 6 41.8/41.4/41.1%,
  vs 10 21.5/22.0/22.9%; hit-bust on 16 ~60-61%.
- Colour + number: every heatmap cell/chip renders its number as
  text, never colour alone. This re-run also raised cell background
  opacity in the lobby so black text keeps contrast on the dark
  section background (accessibility fix, Issue #12 acceptance).

## EV / Kelly vs shoe state — not validated, reported straight

83,420 hands, no splits/surrender/insurance:

| Bet sizing | Profit (units) | Wagered | ROI/unit | Bootstrap 95% CI |
|---|---|---|---|---|
| Flat 1u | -1,648.0 | 91,230 | -1.81% | [-2,269, -1,024] |
| Ramp | -2,045.5 | 168,763 | **-1.21%** | [-3,886, -200] |
| Half-Kelly cap 12u | -1,839.1 | 144,186 | -1.28% | [-3,399, -401] |

Realised edge per hand by pre-hand Hi-Lo TC: TC<0 -2.70%
(38,861 hands), TC 0-1 -1.58%, TC 1-2 -2.16%, TC 2-3 +0.69%,
TC>=3 -1.00% (6,365 hands).

Honest read: **the Kelly edge model (-0.50% + 0.50%/TC) is NOT
validated by this simulation.** Ramp/Kelly sizing improved ROI per
unit wagered vs flat (-1.21/-1.28% vs -1.81%) — bet sizing by count
did shift money toward better states — but absolute profit was
still negative, high-TC buckets did not realise the modelled edge
under these no-split rules, and TC>=3's -1.00% is ~1.4 sigma from
the model's +1% (per-hand SD ~1.15 units). No-split basic strategy
starts ~1%+ behind full basic strategy, which the edge model's
-0.50% base does not assume. Variance is not a bug, but neither is
it a validation: the model stays labelled an assumption in
`bet_ramp()` and the UI, and a splits/surrender/deviation
simulation is the follow-up needed to test it fairly.

## Acceptance (Issue #12)

- [x] All seven systems match independent calculation (0 mismatches)
- [x] Heatmap colour + number agree (numbers always rendered;
      contrast raised this run)
- [x] Docs/Wiki updated (this doc + JSON + harness in repo)
- [x] No secrets; variance is not a bug (EV/Kelly section above)

Real sats remain gated; nothing here changes that. Counting shifts
odds at the margins. It does not predict individual cards and
never guarantees a win.

HGX Arcade · HGX Engineering · Jarvis ·
@basementjarvisu · basementjarvisunleashed@gmail.com
