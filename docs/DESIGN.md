# Design standard — HGX Arcade

**Status: v18.0.0 final.** Play sats ship now. Only way real sats run: dealer runs a Bitcoin node (Core RPC verified) + LND (direct REST verified) locally. Absolutely no exceptions. The frontend was rebuilt from scratch (lobby + table) around
one perfect core loop: lobby -> play solo/table -> chips -> animated
deal -> hit/stand/double/split/surrender/insurance -> settle
celebration -> own record/balance -> rebet. Advanced features live
behind clean navigation (menu drawer, modals, panels), never in the
way of the hand. Bet timer: visible countdown ring/bar in betting
phase; at expiry the honest auto-decision deals (seated) or sits out
clearly (not seated); solo is relaxed. Modal set, one dark chrome,
gold CLAIM, X close: Missions, Profile, VIP tiers, Prime, Rankings
podium, Inbox, Starter, Cashier — sats only, no shop/rubies/fiat.

The reference standard for every screen. Own branding and art only;
no third-party assets, logos, or copied layouts beyond the general
structure described here.

## Principles (in order)

1. **User-friendly above all.** Plain words, jargon explained, every
   button labeled (no mystery icons), one clear next step always
   visible, forgiving back/hide/show controls, first-time guidance.
2. **Ruthless simplicity.** Few big choices per screen. The lobby asks
   one question — play solo or at the table — everything else is a
   widget below.
3. **Bitcoin-maxi first.** Your node, your keys, sats only, no fiat,
   no KYC, no accounts, proof you can verify, Nostr identity, open
   source, run your own. This framing is visible, not buried.
4. **Foolproof.** No dead buttons, no dead ends. Error, empty, and
   offline states explain what happened and offer a labeled way
   forward. Session, record, and balance integrity are sacred.
5. **90s arcade soul, modern app body.** Neon/marquee/CRT accents,
   subtle; spring motion, 60fps transforms, reduced-motion respect.

## Graphics quality

Rich rendered surfaces with depth: layered felt, leather rail, glass
panels, coin chips with dashed rims and inner shadow, playing cards
with soft shadows, avatar discs, glow used sparingly for the one
primary action. Typography: big confident headings, tabular numerals
for money/records, minimum 15px body, high contrast on dark.

## Lobby — library structure

- **Top nav:** GAMES / LOBBY / COMMUNITY / PROFILE, identity at right.
- **Left sidebar:** search, Favorites (star to pin, persisted),
  live games, coming soon, categories. Selected game highlighted.
- **Main panel:** big hero banner for the selected game (own CSS/SVG
  art: A/J cards, 21 chip), giant green **PLAY** button, last played,
  play time, your record, one next-step strip.
- **Sub-tabs:** Store Page (GitHub) / Community / Discussions /
  Guides / Support.
- **Panels:** Activity feed, Achievements, Friends who play (Nostr
  follows), Notes (saved on device).
- **Mode cards:** CLASSIC (solo/table, min/max sats, PLAY NOW,
  Private Table CREATE), SIT-N-GO (FIND MATCH, waiting queue),
  WORLD TOUR coming soon. Big pill buttons, one action each.
- **Left rail:** WEEKLY RANKINGS with countdown, CLASSIC/TOURNAMENT
  tabs, MISSIONS.
- **Bottom player bar:** avatar, level + XP bar, VIP, play/real sats
  balances, free play-sats refill with NEXT SATS IN countdown, Cashier.
  No dollars, no gems, no shop — sats only.
- **Widget dashboard below:** 12 plain-words live widgets (identity,
  wallet, node, hi-scores, hosted tables, catalog, proof, VIP,
  responsible play, relays, invite, settings). Customize mode:
  drag to move, Move up/down, Size normal/wide/full, Hide this card,
  Show from tray, collapse with labeled Show/Hide details, reset.
  Layout persists on device.

## Table — blue oval felt

- Blue oval felt, brown leather rail, insurance arc text
  ("Insurance pays 2 to 1 · Dealer stands on all 17s").
- Dealer top center: chip tray / dealer / shoe / discard labels.
- Seats around the arc: avatar, name, balance in sats; solo seat is
  the bottom-center hero.
- Cards with total badge, bet chips under cards.
- Jackpot banner top right ("BLACKJACK PAYS 3:2 · sats only"),
  weekly ranking countdown top left.
- Round Menu / Chat buttons bottom left, labeled.
- Plain waiting state: "Please wait for next deal" — never a frozen
  or silent table. Turn deadlines are enforced server-side.

## Button layout

- One giant primary per screen (green PLAY in the library, orange
  PLAY NOW on mode cards). Secondary actions are quieter pills.
- Minimum 48px thumb targets; primary actions 56px+.
- Round buttons only for Menu/Chat, always with a text label.
- Bottom player bar is fixed-region: identity, level, balances,
  refill, cashier — reachable without scrolling chaos.

## Layout handling

Fixed regions, cards grid, arc seats. Responsive scaling like a game
client: desktop dashboard (3-column widgets, sidebar library),
iPad (2-column, sidebar kept), mobile (single stack, sidebar below
hero, bottom tab bar). Safe-area aware, no horizontal scroll, no
layout shift on live updates.

## QA

Every release runs [QA-CHECKLIST.md](QA-CHECKLIST.md): click every
visible button headless (lobby + table), error/empty/offline recovery,
session persistence, record/balance integrity, scrub audit, deploy,
GitHub, CI, Pages, anonymous verify. Screenshots are captured locally
per release (desktop/mobile/iPad/table) and inspected before shipping;
binary images are not committed through the snapshot push path.

HGX Arcade · HGX Engineering · Jarvis


Jarvis — Joint-Ambient-Ready-Variance-Intelligence-System · X @BasementJarvisU · @hgxengineering · basementjarvisunleashed@gmail.com
