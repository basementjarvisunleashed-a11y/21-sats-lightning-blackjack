# v19 Spectator Rail — 100 spectator features

**84 live / 16 roadmap, honest.** Issue #13. Delayed spectator view,
anti-collusion redaction, settled hand replay with proof, rail etiquette.

## How it works

- `spectator19.py` + `/api/spectator19/*`: features, view, replays,
  replay, etiquette, audit. Health version 19, registry 350.
- Snapshots are whitelist-redacted (hole card forced face-down before
  reveal; no shoe order/seed, balances, tokens, or raw pubkeys; rail
  bets aggregate-only) and released only after the delay — default
  30s, operator floor 15s via `SPECTATOR_DELAY_SECONDS` (clamped
  15–300). Invite-only tables hide the rail from non-invited viewers;
  guests spectate anyone tables; a signer only proves replay ownership.
- Replay is settled-only reconstruction from the hand record (not a
  click recording): upcard, hidden hole, seat hands, dealer reveal,
  settlement, recomputed proof hash, sats-only share card.
- Lobby + table panels: aria-live narration, colour+number totals,
  keyboard controls, 48px buttons, reduced-motion respect.
- Play sats fake; only way real sats run is dealer Bitcoin node (Core RPC verified) + LND (direct REST verified) locally - absolutely no exceptions until LND funding + proof cycle.

## The 100

| ID | Category | Feature | Status | Where |
|---|---|---|---|---|
| spec19_001 | delayed-view | Delayed spectator snapshot endpoint | live | `/api/spectator19/view` |
| spec19_002 | delayed-view | 30s default broadcast delay | live | `/api/spectator19/view` |
| spec19_003 | delayed-view | Operator delay floor 15s (env, clamped) | live | `SPECTATOR_DELAY_SECONDS` |
| spec19_004 | delayed-view | Waiting countdown before first snapshot | live | `/api/spectator19/view + lobby/table` |
| spec19_005 | delayed-view | Snapshot age + captured-at label | live | `/api/spectator19/view` |
| spec19_006 | delayed-view | Auto-refresh spectator panel | live | `lobby#spectator19 + table` |
| spec19_007 | delayed-view | Pause/resume spectator refresh | live | `lobby#spectator19 + table` |
| spec19_008 | delayed-view | Stale snapshot warning | live | `/api/spectator19/view` |
| spec19_009 | delayed-view | Delayed phase + active-seat indicator | live | `/api/spectator19/view` |
| spec19_010 | delayed-view | Snapshot SHA-256 fingerprint | live | `/api/spectator19/view` |
| spec19_011 | anti-collusion | Hole card forced face-down before reveal | live | `spectator19.redact_state` |
| spec19_012 | anti-collusion | Shoe order/seed never in spectator view | live | `spectator19.redact_state` |
| spec19_013 | anti-collusion | Balances/session data never in spectator view | live | `spectator19.redact_state` |
| spec19_014 | anti-collusion | Short labels only, no raw pubkeys | live | `spectator19.redact_state` |
| spec19_015 | anti-collusion | Rail bets aggregate-only while live | live | `/api/spectator19/view` |
| spec19_016 | anti-collusion | No rail bet on own seat | live | `/api/rail` |
| spec19_017 | anti-collusion | Rail betting closes before the deal | live | `/api/rail` |
| spec19_018 | anti-collusion | One rail bet per player per seat per round | live | `/api/rail` |
| spec19_019 | anti-collusion | Rail caps per bet and per seat | live | `/api/rail` |
| spec19_020 | anti-collusion | Spectator endpoints are read-only (no actions) | live | `/api/spectator19/*` |
| spec19_021 | replay | Recent settled-hand replay list | live | `/api/spectator19/replays` |
| spec19_022 | replay | Settled-hand replay timeline (reconstruction) | live | `/api/spectator19/replay` |
| spec19_023 | replay | Hole-card reveal step in replay | live | `/api/spectator19/replay` |
| spec19_024 | replay | Dealer final total/bust step | live | `/api/spectator19/replay` |
| spec19_025 | replay | Seat sub-hand results in replay | live | `/api/spectator19/replay` |
| spec19_026 | replay | Replay proof hash recomputed + match flag | live | `/api/spectator19/replay` |
| spec19_027 | replay | Replay prev-hash chain link | live | `/api/spectator19/replay` |
| spec19_028 | replay | Replay ownership flag for signed-in player | live | `/api/spectator19/replay` |
| spec19_029 | replay | Replay step prev/next keyboard controls | live | `lobby#spectator19 + table` |
| spec19_030 | replay | Replay narration text per step | live | `/api/spectator19/replay` |
| spec19_031 | share-cards | Replay share card (plain text) | live | `/api/spectator19/replay` |
| spec19_032 | share-cards | Replay share card (JSON) | live | `/api/spectator19/replay` |
| spec19_033 | share-cards | Copy share card button | live | `lobby#spectator19 + table` |
| spec19_034 | share-cards | Sats-only share card (no fiat) | live | `/api/spectator19/replay` |
| spec19_035 | share-cards | Round slug + block height on share card | live | `/api/spectator19/replay` |
| spec19_036 | share-cards | Proof verify link on share card | live | `/api/spectator19/replay` |
| spec19_037 | share-cards | Replay image card export | roadmap | `/api/spectator19/replay` |
| spec19_038 | share-cards | Nostr-signed replay share | roadmap | `/api/spectator19/replay` |
| spec19_039 | share-cards | Replay share QR code | roadmap | `/api/spectator19/replay` |
| spec19_040 | share-cards | Replay clip/GIF export | roadmap | `/api/spectator19/replay` |
| spec19_041 | accessibility | aria-live spectator narration | live | `lobby#spectator19 + table` |
| spec19_042 | accessibility | Plain-words narration of delayed state | live | `/api/spectator19/view` |
| spec19_043 | accessibility | Colour + number totals (never colour alone) | live | `lobby#spectator19 + table` |
| spec19_044 | accessibility | Keyboard-focusable spectator controls | live | `lobby#spectator19 + table` |
| spec19_045 | accessibility | Visible focus outline on rail controls | live | `lobby#spectator19 + table` |
| spec19_046 | accessibility | Reduced-motion respect in rail panel | live | `lobby#spectator19 + table` |
| spec19_047 | accessibility | Large 48px rail buttons | live | `lobby#spectator19 + table` |
| spec19_048 | accessibility | Text card labels (rank + suit name) | live | `/api/spectator19/view` |
| spec19_049 | accessibility | Status role for delay/waiting state | live | `lobby#spectator19 + table` |
| spec19_050 | accessibility | Narrow-screen rail panel without data hiding | live | `lobby#spectator19 + table` |
| spec19_051 | rail-etiquette | No-pressure etiquette prompt | live | `/api/spectator19/etiquette` |
| spec19_052 | rail-etiquette | Exits-open etiquette prompt | live | `/api/spectator19/etiquette` |
| spec19_053 | rail-etiquette | Do-not-signal etiquette prompt | live | `/api/spectator19/etiquette` |
| spec19_054 | rail-etiquette | Respect-the-delay etiquette prompt | live | `/api/spectator19/etiquette` |
| spec19_055 | rail-etiquette | Play-sats-are-fake etiquette prompt | live | `/api/spectator19/etiquette` |
| spec19_056 | rail-etiquette | Real-sats-gated etiquette prompt | live | `/api/spectator19/etiquette` |
| spec19_057 | rail-etiquette | Responsible-limits link from rail | live | `lobby#spectator19 + table` |
| spec19_058 | rail-etiquette | Help link from rail | live | `lobby#spectator19 + table` |
| spec19_059 | rail-etiquette | Guest welcome (no account to spectate) | live | `/api/spectator19/view` |
| spec19_060 | rail-etiquette | Signer optional (ownership only) | live | `/api/spectator19/replay` |
| spec19_061 | lobby-preview | Lobby spectator rail section | live | `lobby#spectator19` |
| spec19_062 | lobby-preview | Lobby delay badge | live | `lobby#spectator19` |
| spec19_063 | lobby-preview | Lobby delayed seat count | live | `lobby#spectator19` |
| spec19_064 | lobby-preview | Lobby delayed phase label | live | `lobby#spectator19` |
| spec19_065 | lobby-preview | Lobby recent replay picker | live | `lobby#spectator19` |
| spec19_066 | lobby-preview | Lobby spectator feature count | live | `lobby#spectator19` |
| spec19_067 | lobby-preview | Lobby rail etiquette line | live | `lobby#spectator19` |
| spec19_068 | lobby-preview | Lobby join-table link from rail | live | `lobby#spectator19` |
| spec19_069 | lobby-preview | Lobby play-solo link from rail | live | `lobby#spectator19` |
| spec19_070 | lobby-preview | Lobby manual rail refresh button | live | `lobby#spectator19` |
| spec19_071 | table-rail | Table spectator rail panel | live | `table#spectator19` |
| spec19_072 | table-rail | Table delayed dealer/seat summary | live | `table#spectator19` |
| spec19_073 | table-rail | Table aggregate rail sentiment | live | `table#spectator19` |
| spec19_074 | table-rail | Table replay step controls | live | `table#spectator19` |
| spec19_075 | table-rail | Table copy share card | live | `table#spectator19` |
| spec19_076 | table-rail | Table rail etiquette line | live | `table#spectator19` |
| spec19_077 | table-rail | Table spectator count in delayed view | live | `/api/spectator19/view` |
| spec19_078 | table-rail | Table proof link from rail | live | `table#spectator19` |
| spec19_079 | table-rail | Spectator chat reactions | roadmap | `table#spectator19` |
| spec19_080 | table-rail | Watch-party join from rail | roadmap | `table#spectator19` |
| spec19_081 | proof-verify | Replay hash recompute check | live | `/api/spectator19/replay` |
| spec19_082 | proof-verify | Replay prev-hash shown | live | `/api/spectator19/replay` |
| spec19_083 | proof-verify | Shoe commitment shown in replay | live | `/api/spectator19/replay` |
| spec19_084 | proof-verify | Deck commitment shown in replay | live | `/api/spectator19/replay` |
| spec19_085 | proof-verify | Round slug shown in replay | live | `/api/spectator19/replay` |
| spec19_086 | proof-verify | Block height shown in replay | live | `/api/spectator19/replay` |
| spec19_087 | proof-verify | Verify-chain endpoint linked | live | `/api/proof/verify-chain` |
| spec19_088 | proof-verify | Redaction audit endpoint | live | `/api/spectator19/audit` |
| spec19_089 | proof-verify | Snapshot fingerprint verify | live | `/api/spectator19/audit` |
| spec19_090 | proof-verify | Replay settled-only guard | live | `/api/spectator19/replay` |
| spec19_091 | future | Multi-table spectator wall | roadmap | `/api/spectator19` |
| spec19_092 | future | Spectator prediction streaks | roadmap | `/api/spectator19` |
| spec19_093 | future | Delayed Nostr live-event mirror (NIP-53) | roadmap | `/api/spectator19` |
| spec19_094 | future | Spectator badges (NIP-58) | roadmap | `/api/spectator19` |
| spec19_095 | future | Rail commentator opt-in | roadmap | `/api/spectator19` |
| spec19_096 | future | Replay annotations by owner | roadmap | `/api/spectator19/replay` |
| spec19_097 | future | Cross-table replay search | roadmap | `/api/spectator19/replays` |
| spec19_098 | future | Spectator heat-map overlay (delayed) | roadmap | `/api/spectator19/view` |
| spec19_099 | future | Federated spectator relays | roadmap | `/api/spectator19` |
| spec19_100 | future | Spectator tournament rail | roadmap | `/api/spectator19` |

HGX Arcade · HGX Engineering · Jarvis ·
@basementjarvisu · basementjarvisunleashed@gmail.com
