# v16 — 100 Rail & Side-Bet Watcher Features

**35 live / 65 roadmap, audit-corrected 2026-12-17 (was claimed 90/10).** Watch and bet without a seat: rail picks, side bets with published odds/RTP, rail/side leaderboards, watcher XP/levels/badges/missions/streaks, watch parties, notifications, social proof, safety/anti-collusion. API: `/api/rail16`, `/odds`, `/leaderboard`, `/watcher`, `/party`, `/sentiment`. Real sats gated; play sats.

| ID | Category | Feature | Status |
|---|---|---|---|
| rail16_001 | rail-core | Spectator rail betting from lobby, no seat needed | live |
| rail16_002 | rail-core | Rail pick: seat wins | live |
| rail16_003 | rail-core | Rail pick: dealer wins | live |
| rail16_004 | rail-core | Rail pick: blackjack happens | live |
| rail16_005 | rail-core | Rail pick: dealer busts | live |
| rail16_006 | rail-core | Rail pick: push round | live |
| rail16_007 | rail-core | Rail bet caps + responsible limits | live |
| rail16_008 | rail-core | Rail bet timer countdown | roadmap |
| rail16_009 | rail-core | Rail auto-refund unplayed round | live |
| rail16_010 | rail-core | Rail bet history per watcher | live |
| rail16_011 | side-bets | Perfect Pairs published odds | live |
| rail16_012 | side-bets | 21+3 published odds | live |
| rail16_013 | side-bets | Any Pair side bet | live |
| rail16_014 | side-bets | Hot 3 side bet | live |
| rail16_015 | side-bets | Bust It side bet | live |
| rail16_016 | side-bets | Dealer Pair side bet | live |
| rail16_017 | side-bets | Side bet RTP/edge calculator | live |
| rail16_018 | side-bets | Side bet combo builder | live |
| rail16_019 | side-bets | Side bet max exposure guard | live |
| rail16_020 | side-bets | Side bet result explainer | live |
| rail16_021 | rail-variants | Rail streak bet (next 3 rounds) | roadmap |
| rail16_022 | rail-variants | Rail exact-total prediction | roadmap |
| rail16_023 | rail-variants | Rail first-card colour prediction | roadmap |
| rail16_024 | rail-variants | Rail over/under dealer total | roadmap |
| rail16_025 | rail-variants | Rail insurance-watch bet | roadmap |
| rail16_026 | rail-variants | Rail split-watch bet | roadmap |
| rail16_027 | rail-variants | Rail double-down-watch bet | roadmap |
| rail16_028 | rail-variants | Rail surrender-watch bet | roadmap |
| rail16_029 | rail-variants | Rail jackpot-watch bet | roadmap |
| rail16_030 | rail-variants | Rail free prediction (no sats) | roadmap |
| rail16_031 | leaderboards | Rail leaderboard by net sats | live |
| rail16_032 | leaderboards | Rail leaderboard by win rate | live |
| rail16_033 | leaderboards | Side-bet leaderboard by net | roadmap |
| rail16_034 | leaderboards | Side-bet leaderboard by biggest hit | roadmap |
| rail16_035 | leaderboards | Weekly rail leaderboard | roadmap |
| rail16_036 | leaderboards | Weekly side-bet leaderboard | roadmap |
| rail16_037 | leaderboards | All-time watcher leaderboard | roadmap |
| rail16_038 | leaderboards | Leaderboard movement arrows | roadmap |
| rail16_039 | leaderboards | Own rank pinned row | roadmap |
| rail16_040 | leaderboards | Leaderboard anti-collusion flags | roadmap |
| rail16_041 | watcher-xp | Watcher XP for rail bets | roadmap |
| rail16_042 | watcher-xp | Watcher XP for watching rounds | roadmap |
| rail16_043 | watcher-xp | Watcher levels + titles | live |
| rail16_044 | watcher-xp | Watcher streaks daily | roadmap |
| rail16_045 | watcher-xp | Watcher win streak fire | roadmap |
| rail16_046 | watcher-xp | Watcher badges (NIP-58 ready) | roadmap |
| rail16_047 | watcher-xp | Watcher missions daily | roadmap |
| rail16_048 | watcher-xp | Watcher missions weekly | roadmap |
| rail16_049 | watcher-xp | Watcher season pass (earned) | roadmap |
| rail16_050 | watcher-xp | Watcher profile card | roadmap |
| rail16_051 | watch-parties | Watch party create code | live |
| rail16_052 | watch-parties | Watch party join by code | roadmap |
| rail16_053 | watch-parties | Watch party chat | roadmap |
| rail16_054 | watch-parties | Watch party shared picks | roadmap |
| rail16_055 | watch-parties | Watch party leaderboard | roadmap |
| rail16_056 | watch-parties | Watch party host controls | roadmap |
| rail16_057 | watch-parties | Watch party invite via Nostr DM | roadmap |
| rail16_058 | watch-parties | Watch party reactions | roadmap |
| rail16_059 | watch-parties | Watch party recap card | roadmap |
| rail16_060 | watch-parties | Watch party scheduled start | roadmap |
| rail16_061 | notifications | Notify: round starting | roadmap |
| rail16_062 | notifications | Notify: your rail bet settled | roadmap |
| rail16_063 | notifications | Notify: streak at risk | roadmap |
| rail16_064 | notifications | Notify: leaderboard overtaken | roadmap |
| rail16_065 | notifications | Notify: watch party starting | roadmap |
| rail16_066 | notifications | Notify: jackpot growing | roadmap |
| rail16_067 | notifications | Notification quiet hours | roadmap |
| rail16_068 | notifications | Notification per-table mute | roadmap |
| rail16_069 | notifications | Web Push subscription | live |
| rail16_070 | notifications | Nostr DM notifications | roadmap |
| rail16_071 | social-proof | Rail picks signed on Nostr | roadmap |
| rail16_072 | social-proof | Rail results proof chain | live |
| rail16_073 | social-proof | Side-bet proof bundle | roadmap |
| rail16_074 | social-proof | Watcher flex cards | roadmap |
| rail16_075 | social-proof | Rail win share to X/Nostr | roadmap |
| rail16_076 | social-proof | Public rail ledger view | live |
| rail16_077 | social-proof | Table rail heat map | roadmap |
| rail16_078 | social-proof | Crowd sentiment meter | live |
| rail16_079 | social-proof | Most-backed seat indicator | roadmap |
| rail16_080 | social-proof | Contrarian badge | roadmap |
| rail16_081 | safety-fair | Rail/side responsible limits | live |
| rail16_082 | safety-fair | Rail self-exclusion honoured | live |
| rail16_083 | safety-fair | Rail reality check | live |
| rail16_084 | safety-fair | No rail bet on own seat (anti-collusion) | live |
| rail16_085 | safety-fair | Rail odds locked at placement | live |
| rail16_086 | safety-fair | Rail settlement audit trail | live |
| rail16_087 | safety-fair | Side-bet house edge disclosed | live |
| rail16_088 | safety-fair | Watcher age/geo gate note | roadmap |
| rail16_089 | safety-fair | Rail dispute proof export | roadmap |
| rail16_090 | safety-fair | Fair-play verify button | live |
| rail16_091 | future | Rail parlay builder | roadmap |
| rail16_092 | future | Rail live cash-out | roadmap |
| rail16_093 | future | Rail peer-to-peer matching | roadmap |
| rail16_094 | future | Side-bet DLC settlement | roadmap |
| rail16_095 | future | Rail hold-invoice escrow | roadmap |
| rail16_096 | future | Rail BOLT12 payouts | roadmap |
| rail16_097 | future | Rail tournament brackets | roadmap |
| rail16_098 | future | Rail prediction markets | roadmap |
| rail16_099 | future | Cross-table rail portfolio | roadmap |
| rail16_100 | future | Rail AI commentary opt-in | roadmap |
