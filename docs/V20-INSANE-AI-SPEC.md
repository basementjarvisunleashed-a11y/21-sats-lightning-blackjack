# v20 INSANE — packaged local Qwen4 9B + model orchestration (SPEC)

> **Status: SPEC / ROADMAP ONLY — NOT BUILT.** HgX order 2026-12-21:
> "Version 20 is to have the entire build be packaged in with a small
> 9b qwen 4 and then make it so in the future other models can be
> orchestrated in and come up with 100 AI features with my build.
> This is the insane version 20."
>
> **Audit gate first:** no v20 build starts until the full audit
> before v20 lands and its findings are fixed or explicitly accepted.
> Issue #14 (live signet drill) also remains open. Nothing in this
> document is live, shipped, or downloadable today. Current truth
> stays v19.0.0-beta Spectator Rail, v18.0.0 latest final, registry
> 350, real sats LOCKED.

## The insane idea, plainly

The entire build ships as one sovereign package: game + lobby +
counting/prediction engine + a **small local Qwen4 9B model** running
on the dealer's own machine. No cloud AI, no API key, no account.
The model is part of the platform — the counting engine's voice,
coach, narrator and operator assistant — while **exact math stays
exact**: the model explains numbers the deterministic engine computed;
it never invents odds, balances, or payouts.

Later, other local models can be **orchestrated in** behind the same
interface: swap, route, vote, or specialize (small fast model for
chat, bigger model for analysis) without rewriting the game.

## Honest count

**100 AI features: 0 live / 100 roadmap.** Foundations that ARE live
today and that v20 builds on: counting18 exact composition/EV/heatmap,
blind-tested calibration, spectator rail, seamless handshake v2,
operator20 rehearsal kit. None of those is an AI-model feature, so
none is counted in the 100.

## Architecture (planned)

- **Inference sidecar:** local runtime (GGUF-class, llama.cpp-style)
  beside the server, loopback only, no outbound calls. Model file
  pinned by SHA-256 in the release manifest; unsigned/unpinned model
  files refused.
- **Counting runtime:** server computes exact counts/EV/heatmap first;
  model receives only the computed state + question, answers in plain
  words, cites the numbers it was given. If model output contradicts
  engine numbers, engine wins and the answer is discarded/regenerated.
- **Fallback exact math:** model absent, slow, crashed, or disabled =
  game fully playable, heatmap/EV/counts unchanged, AI panels show
  honest "local model not running" state. AI is never on the money
  path: bets, escrow, settlement, withdraw never call the model.
- **Orchestration interface:** one internal API (chat / explain /
  summarize / classify) with model registry, router policy, context
  budget, cache, timeout, and per-feature kill switches. Future
  models register behind it; no feature hard-codes a model name.
- **Tool sandbox:** model may read public table state and docs; it
  gets no seeds, macaroons, cookies, wallet, shell, or network.
  Any action it suggests is executed only by deterministic code after
  the same validation as a human click.

## Packaging (planned)

- **Exe/app:** Windows installer + macOS/Linux bundles with game,
  sidecar runtime, and optional model download-or-bundle choice
  (model size stated honestly before download; offline install path
  documented). Binaries signed or honestly labelled unsigned.
- **Docker:** compose profile `ai` adds the sidecar container,
  loopback-bound, resource limits set; default profile stays lean
  with no model.
- **Zip/source:** MIT source as today; model weights are NOT in git —
  fetched from a pinned, hash-verified location or supplied by the
  operator. Licence of weights stated separately from MIT code.
- **Hardware honesty:** minimum/recommended RAM/VRAM per quant
  published with measured tokens/sec on named hardware; CPU-only
  mode supported with slower, labelled expectations.

## Privacy / no cloud

Prompts, hands, and chat stay on the dealer's machine. No telemetry,
no cloud fallback, ever — if the local model is down, AI features
are down, honestly. Logs redact secrets; model context never
contains seeds/passwords/macaroons/tokens. Spectator AI sees only
the delayed, redacted spectator view.

## Safety / responsible play

AI coach must never encourage chasing losses, must surface limits/
breaks/help resources, and must label estimates as estimates.
Kelly/edge language keeps the v18.1 honesty: edge model not
validated. No AI feature gates exits; withdrawals never blocked.

## 100 AI features (0 live / 100 roadmap)

### Counting engine runtime (10)

1. local inference sidecar — roadmap
2. shoe-state narrator — roadmap
3. count explainer — roadmap
4. deviation coach — roadmap
5. insurance explainer — roadmap
6. heat-map narrator — roadmap
7. ace-density alerts — roadmap
8. penetration advisor — roadmap
9. bet-ramp explainer — roadmap
10. session count recap — roadmap

### Player coach (10)

11. basic-strategy tutor — roadmap
12. mistake review — roadmap
13. EV plain-words — roadmap
14. bankroll coach — roadmap
15. tilt detector — roadmap
16. session planner — roadmap
17. drill generator — roadmap
18. quiz mode — roadmap
19. hand replay narrator — roadmap
20. goal tracker — roadmap

### Spectator AI (10)

21. rail commentator — roadmap
22. crowd sentiment summary — roadmap
23. highlight picker — roadmap
24. replay captions — roadmap
25. watch-party host — roadmap
26. leaderboard narrator — roadmap
27. rivalry tracker — roadmap
28. moment detector — roadmap
29. clip title writer — roadmap
30. spectator Q&A — roadmap

### Dealer/operator (10)

31. table health summary — roadmap
32. liquidity advisor — roadmap
33. channel planner chat — roadmap
34. fee explainer — roadmap
35. backup reminder — roadmap
36. restore drill coach — roadmap
37. log summarizer — roadmap
38. alert triage — roadmap
39. capacity planner — roadmap
40. operator runbook chat — roadmap

### Nostr/community (10)

41. event summarizer — roadmap
42. DM draft helper — roadmap
43. zap thank-you drafts — roadmap
44. tournament announcer — roadmap
45. rules explainer — roadmap
46. moderation assist — roadmap
47. translation — roadmap
48. accessibility summaries — roadmap
49. FAQ bot local — roadmap
50. community digest — roadmap

### Security/privacy (10)

51. secret-scan explainer — roadmap
52. permission reviewer — roadmap
53. phishing spotter — roadmap
54. config auditor — roadmap
55. privacy grade coach — roadmap
56. threat-model chat — roadmap
57. update verifier — roadmap
58. dependency explainer — roadmap
59. incident summarizer — roadmap
60. redaction helper — roadmap

### Self-host/packaging (10)

61. install wizard chat — roadmap
62. hardware checker — roadmap
63. model picker — roadmap
64. quant advisor — roadmap
65. offline updater — roadmap
66. diagnostics bundle — roadmap
67. GPU/CPU profiler — roadmap
68. storage planner — roadmap
69. migration helper — roadmap
70. uninstall/export helper — roadmap

### Model orchestration (10)

71. model registry — roadmap
72. router policy — roadmap
73. fallback chain — roadmap
74. A/B evaluator — roadmap
75. prompt versioning — roadmap
76. tool-call sandbox — roadmap
77. context budgeter — roadmap
78. cache manager — roadmap
79. multi-model vote — roadmap
80. specialist agents — roadmap

### Responsible play (10)

81. limit coach — roadmap
82. break reminders — roadmap
83. loss-chasing detector — roadmap
84. cool-off planner — roadmap
85. help-resource guide — roadmap
86. session reflection — roadmap
87. affordability prompts — roadmap
88. self-exclusion guide — roadmap
89. reality checks — roadmap
90. supportive check-ins — roadmap

### Future games (10)

91. poker coach — roadmap
92. roulette explainer — roadmap
93. dice strategy lab — roadmap
94. game designer assist — roadmap
95. NPC dealer personas — roadmap
96. tournament director — roadmap
97. quest generator — roadmap
98. achievement narrator — roadmap
99. cross-game profile — roadmap
100. arcade concierge — roadmap

## Build order (after audit gate)

1. Audit findings fixed/accepted; Issue #14 drill evidence.
2. Sidecar + model pinning + fallback states, behind a flag.
3. Counting explainer/coach on exact engine numbers; blind-test
   model explanations against engine truth (contradiction rate).
4. Packaging exe/docker/app with hash manifest + hardware table.
5. Orchestration registry/router; second model proof.
6. Feature hundreds shipped in labelled tranches, counts updated
   honestly each release; v20 earned, branded, backtested.

Training programme: [V20-QWEN-TRAINING-SPEC.md](V20-QWEN-TRAINING-SPEC.md)
— opt-in local training from node + LND + gameplay, consent/
privacy, eval/backtest gate. Spec only, same audit gate.

## Non-goals

No cloud AI. No model on the money path. No fake certainty. No
real-sats change: only way real sats run is dealer Bitcoin node
(Core RPC verified) + LND (direct REST verified) locally,
absolutely no exceptions; exits never gated. Play sats fake.

HGX Arcade · HGX Engineering · Jarvis
@basementjarvisu · basementjarvisunleashed@gmail.com
