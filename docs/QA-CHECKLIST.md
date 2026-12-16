# Final QA checklist — foolproof, Bitcoin-maxi edition (v14.1)

Run before every release. The app is done when every box is checked with
proof (test run, screenshot, or live click), not by assumption.

## Front door (lobby)

- [ ] One hero, one clear next step, big labeled PLAY SOLO / PLAY AT THE TABLE
- [ ] First-time guidance in plain words, dismissible, shown once
- [ ] Maxi framing visible: your node, your keys, sats only, no fiat,
      no KYC, no accounts, proof you can verify, Nostr identity,
      open source, run your own
- [ ] Games list simple; coming-soon games clearly not playable

## Widgets

- [ ] All 12 widgets load live data (identity, wallet, node, hi-scores,
      hosted tables, catalog, proof, VIP, responsible, relays, invite, settings)
- [ ] Every widget title is plain words; jargon explained in its "what" line
- [ ] Customize: drag to move, Move up/down, Size normal/wide/full,
      Hide this card, Show from tray, Reset layout — all labeled
- [ ] Layout persists across reload (order/hidden/sizes/collapsed)
- [ ] Collapse uses labeled Show/Hide details, never a mystery icon
- [ ] Mobile stacks, iPad 2-column, desktop 3-column dashboard

## Every button (headless click-through)

- [ ] Lobby: every visible button clicked; no dead buttons, no console errors
- [ ] Table: solo deal → hit/stand → settle; record and balance move correctly
- [ ] Destructive/irreversible buttons identified and never auto-clicked in QA
- [ ] Guest start, Nostr doors, invite redeem (empty + bad code) recover kindly

## Error / empty / offline states

- [ ] Widget load failure shows plain words + labeled Try again
- [ ] Empty states (no scores, no tables) explain the next step
- [ ] Offline banner: friendly, says nothing is lost, Try again + solo link
- [ ] No dead ends: every state offers a way back or forward

## Integrity

- [ ] Session persists across reload; guest → Nostr migration once
- [ ] Record is the caller's own (solo + multiplayer), never table-global
- [ ] Balance integrity: play/real separate, escrow/refund idempotent
- [ ] Turn deadline enforced; no frozen rounds
- [ ] Proof chain verifies; hole card never sent mid-hand

## Release

- [ ] Full test suite green in repo layout (fresh DB, no port collisions)
- [ ] Scrub audit clean (no real name, secrets, keys, wallet data)
- [ ] Deployed to dealer laptop; funnel + onion verified live
- [ ] GitHub pushed (workflows preserved), CI green, Pages green
- [ ] README/docs/badges/counts consistent; version archive filled
- [ ] Discussions announcement posted; anonymous verify of repo + site
