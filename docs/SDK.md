# HGX Arcade game SDK

Build a game for the HGX Arcade platform (by HGX Engineering). The
platform contract is in `docs/PLATFORM.md`; this is the short SDK.

## Manifest
Declare your game with the plugin manifest schema served at
`GET /api/plugins/schema`: id, name, version, path (`/<game>`),
identity `NIP-07`, rails (Lightning/Cashu/Fedimint), proof `SHA-256`,
host `dealer laptop / local setup`. Add the catalog entry server-side;
the lobby renders it from `GET /api/games` - data, not redesign.

## Identity
NIP-07 first, guest fallback. Sessions are shared across lobby and
games (same browser storage keys), so login in the lobby carries into
every game. Guest balances migrate to the npub once on connect.

## Money
Sats only. Play and real balances are separate ledgers. Real sats move
through the dealer's own LNbits cashier / Cashu mint / Fedimint
gateway, gated by the dealer node check (own Bitcoin Core + LND).
Withdrawals and exits are never gated.

## Proof
Commit before dealing (SHA-256), mix player/guest entropy and the
Bitcoin block hash, hash-chain hand and payment history, reveal at
reshuffle. Rounds are named after their block height.

## Registry
Heartbeat `POST /api/registry/announce` with your `game_id`
(default `blackjack`), public/private access mode and join URL;
sign the announce with the table Nostr key (kind 30078). Entries
expire after 120s without a heartbeat.

## Parity requirement
Every feature must work in ALL settings: anyone + invite (invited),
guest + NIP-07, play + real, local + world (funnel/onion), lobby +
table. `GET /api/features` is the matrix; add tests asserting your
endpoints are not blocked by access mode for invited/guest/NIP.

## Run it
On your own laptop / local setup, next to your own Bitcoin Core +
LND. Open source (MIT), transparent website + git, every version
accessible. Credit: HGX Arcade · HGX Engineering · Jarvis.
