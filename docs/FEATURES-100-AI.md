# v20 Insane AI — 100 AI features

**100 AI features: 0 live / 100 roadmap, honest.** Spec only,
audit gate first (HgX order 2026-12-21). Every row below is ROADMAP —
nothing here ships code, and nothing is counted live until proven.
Source of truth: [docs/V20-INSANE-AI-SPEC.md](V20-INSANE-AI-SPEC.md); this
doc is generated from that spec's numbered list and a guard test
(`tests/test_honest_counts.py`) fails CI if the two drift.


## Why 0 live

The live foundations (counting18 exact composition/EV/heatmap,
blind-tested calibration, spectator rail, seamless handshake v2,
operator20 rehearsal kit) are **not AI-model features**, so per the v20
spec none of them is counted in the 100. The model sidecar, orchestration
interface, and every feature below are planned, gated behind the audit
gate and honest packaging rules in the spec.

## The 100 (all roadmap)

| ID | Category | Feature | Status | Where |
|---|---|---|---|---|
| ai20_001 | counting-engine-runtime | local inference sidecar | roadmap | v20 spec (planned) |
| ai20_002 | counting-engine-runtime | shoe-state narrator | roadmap | v20 spec (planned) |
| ai20_003 | counting-engine-runtime | count explainer | roadmap | v20 spec (planned) |
| ai20_004 | counting-engine-runtime | deviation coach | roadmap | v20 spec (planned) |
| ai20_005 | counting-engine-runtime | insurance explainer | roadmap | v20 spec (planned) |
| ai20_006 | counting-engine-runtime | heat-map narrator | roadmap | v20 spec (planned) |
| ai20_007 | counting-engine-runtime | ace-density alerts | roadmap | v20 spec (planned) |
| ai20_008 | counting-engine-runtime | penetration advisor | roadmap | v20 spec (planned) |
| ai20_009 | counting-engine-runtime | bet-ramp explainer | roadmap | v20 spec (planned) |
| ai20_010 | counting-engine-runtime | session count recap | roadmap | v20 spec (planned) |
| ai20_011 | player-coach | basic-strategy tutor | roadmap | v20 spec (planned) |
| ai20_012 | player-coach | mistake review | roadmap | v20 spec (planned) |
| ai20_013 | player-coach | EV plain-words | roadmap | v20 spec (planned) |
| ai20_014 | player-coach | bankroll coach | roadmap | v20 spec (planned) |
| ai20_015 | player-coach | tilt detector | roadmap | v20 spec (planned) |
| ai20_016 | player-coach | session planner | roadmap | v20 spec (planned) |
| ai20_017 | player-coach | drill generator | roadmap | v20 spec (planned) |
| ai20_018 | player-coach | quiz mode | roadmap | v20 spec (planned) |
| ai20_019 | player-coach | hand replay narrator | roadmap | v20 spec (planned) |
| ai20_020 | player-coach | goal tracker | roadmap | v20 spec (planned) |
| ai20_021 | spectator-ai | rail commentator | roadmap | v20 spec (planned) |
| ai20_022 | spectator-ai | crowd sentiment summary | roadmap | v20 spec (planned) |
| ai20_023 | spectator-ai | highlight picker | roadmap | v20 spec (planned) |
| ai20_024 | spectator-ai | replay captions | roadmap | v20 spec (planned) |
| ai20_025 | spectator-ai | watch-party host | roadmap | v20 spec (planned) |
| ai20_026 | spectator-ai | leaderboard narrator | roadmap | v20 spec (planned) |
| ai20_027 | spectator-ai | rivalry tracker | roadmap | v20 spec (planned) |
| ai20_028 | spectator-ai | moment detector | roadmap | v20 spec (planned) |
| ai20_029 | spectator-ai | clip title writer | roadmap | v20 spec (planned) |
| ai20_030 | spectator-ai | spectator Q&A | roadmap | v20 spec (planned) |
| ai20_031 | dealer-operator | table health summary | roadmap | v20 spec (planned) |
| ai20_032 | dealer-operator | liquidity advisor | roadmap | v20 spec (planned) |
| ai20_033 | dealer-operator | channel planner chat | roadmap | v20 spec (planned) |
| ai20_034 | dealer-operator | fee explainer | roadmap | v20 spec (planned) |
| ai20_035 | dealer-operator | backup reminder | roadmap | v20 spec (planned) |
| ai20_036 | dealer-operator | restore drill coach | roadmap | v20 spec (planned) |
| ai20_037 | dealer-operator | log summarizer | roadmap | v20 spec (planned) |
| ai20_038 | dealer-operator | alert triage | roadmap | v20 spec (planned) |
| ai20_039 | dealer-operator | capacity planner | roadmap | v20 spec (planned) |
| ai20_040 | dealer-operator | operator runbook chat | roadmap | v20 spec (planned) |
| ai20_041 | nostr-community | event summarizer | roadmap | v20 spec (planned) |
| ai20_042 | nostr-community | DM draft helper | roadmap | v20 spec (planned) |
| ai20_043 | nostr-community | zap thank-you drafts | roadmap | v20 spec (planned) |
| ai20_044 | nostr-community | tournament announcer | roadmap | v20 spec (planned) |
| ai20_045 | nostr-community | rules explainer | roadmap | v20 spec (planned) |
| ai20_046 | nostr-community | moderation assist | roadmap | v20 spec (planned) |
| ai20_047 | nostr-community | translation | roadmap | v20 spec (planned) |
| ai20_048 | nostr-community | accessibility summaries | roadmap | v20 spec (planned) |
| ai20_049 | nostr-community | FAQ bot local | roadmap | v20 spec (planned) |
| ai20_050 | nostr-community | community digest | roadmap | v20 spec (planned) |
| ai20_051 | security-privacy | secret-scan explainer | roadmap | v20 spec (planned) |
| ai20_052 | security-privacy | permission reviewer | roadmap | v20 spec (planned) |
| ai20_053 | security-privacy | phishing spotter | roadmap | v20 spec (planned) |
| ai20_054 | security-privacy | config auditor | roadmap | v20 spec (planned) |
| ai20_055 | security-privacy | privacy grade coach | roadmap | v20 spec (planned) |
| ai20_056 | security-privacy | threat-model chat | roadmap | v20 spec (planned) |
| ai20_057 | security-privacy | update verifier | roadmap | v20 spec (planned) |
| ai20_058 | security-privacy | dependency explainer | roadmap | v20 spec (planned) |
| ai20_059 | security-privacy | incident summarizer | roadmap | v20 spec (planned) |
| ai20_060 | security-privacy | redaction helper | roadmap | v20 spec (planned) |
| ai20_061 | self-host-packaging | install wizard chat | roadmap | v20 spec (planned) |
| ai20_062 | self-host-packaging | hardware checker | roadmap | v20 spec (planned) |
| ai20_063 | self-host-packaging | model picker | roadmap | v20 spec (planned) |
| ai20_064 | self-host-packaging | quant advisor | roadmap | v20 spec (planned) |
| ai20_065 | self-host-packaging | offline updater | roadmap | v20 spec (planned) |
| ai20_066 | self-host-packaging | diagnostics bundle | roadmap | v20 spec (planned) |
| ai20_067 | self-host-packaging | GPU/CPU profiler | roadmap | v20 spec (planned) |
| ai20_068 | self-host-packaging | storage planner | roadmap | v20 spec (planned) |
| ai20_069 | self-host-packaging | migration helper | roadmap | v20 spec (planned) |
| ai20_070 | self-host-packaging | uninstall/export helper | roadmap | v20 spec (planned) |
| ai20_071 | model-orchestration | model registry | roadmap | v20 spec (planned) |
| ai20_072 | model-orchestration | router policy | roadmap | v20 spec (planned) |
| ai20_073 | model-orchestration | fallback chain | roadmap | v20 spec (planned) |
| ai20_074 | model-orchestration | A/B evaluator | roadmap | v20 spec (planned) |
| ai20_075 | model-orchestration | prompt versioning | roadmap | v20 spec (planned) |
| ai20_076 | model-orchestration | tool-call sandbox | roadmap | v20 spec (planned) |
| ai20_077 | model-orchestration | context budgeter | roadmap | v20 spec (planned) |
| ai20_078 | model-orchestration | cache manager | roadmap | v20 spec (planned) |
| ai20_079 | model-orchestration | multi-model vote | roadmap | v20 spec (planned) |
| ai20_080 | model-orchestration | specialist agents | roadmap | v20 spec (planned) |
| ai20_081 | responsible-play | limit coach | roadmap | v20 spec (planned) |
| ai20_082 | responsible-play | break reminders | roadmap | v20 spec (planned) |
| ai20_083 | responsible-play | loss-chasing detector | roadmap | v20 spec (planned) |
| ai20_084 | responsible-play | cool-off planner | roadmap | v20 spec (planned) |
| ai20_085 | responsible-play | help-resource guide | roadmap | v20 spec (planned) |
| ai20_086 | responsible-play | session reflection | roadmap | v20 spec (planned) |
| ai20_087 | responsible-play | affordability prompts | roadmap | v20 spec (planned) |
| ai20_088 | responsible-play | self-exclusion guide | roadmap | v20 spec (planned) |
| ai20_089 | responsible-play | reality checks | roadmap | v20 spec (planned) |
| ai20_090 | responsible-play | supportive check-ins | roadmap | v20 spec (planned) |
| ai20_091 | future-games | poker coach | roadmap | v20 spec (planned) |
| ai20_092 | future-games | roulette explainer | roadmap | v20 spec (planned) |
| ai20_093 | future-games | dice strategy lab | roadmap | v20 spec (planned) |
| ai20_094 | future-games | game designer assist | roadmap | v20 spec (planned) |
| ai20_095 | future-games | NPC dealer personas | roadmap | v20 spec (planned) |
| ai20_096 | future-games | tournament director | roadmap | v20 spec (planned) |
| ai20_097 | future-games | quest generator | roadmap | v20 spec (planned) |
| ai20_098 | future-games | achievement narrator | roadmap | v20 spec (planned) |
| ai20_099 | future-games | cross-game profile | roadmap | v20 spec (planned) |
| ai20_100 | future-games | arcade concierge | roadmap | v20 spec (planned) |

## Rules kept

- Play sats fake; only way real sats run is dealer Bitcoin node (Core RPC verified) + LND (direct REST verified) locally — absolutely no exceptions. Exits never gated; no AI feature blocks a withdrawal.
- Model context never contains seeds/passwords/macaroons/tokens. No cloud, no telemetry, ever.
- Engine wins: model answers only restate computed numbers; contradictions are discarded.
- When any tranche ships, counts here update only with proof (endpoint, test, or live drill), never by claim.
