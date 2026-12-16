# HGX Arcade — Nostr (v12)

Everything starts with NIP + Bitcoin. v12 makes Nostr the identity,
social, discovery and messaging layer across Blackjack, every future
game, and the platform itself. Stdlib only (`nostr.py`), no new
dependencies, dealer laptop / local setup, open source (MIT).

## Signers (one abstraction, four doors + guest)

`LocalSigner` / `ReadOnlySigner` in `nostr.py`; game code never sees
key material. Player nsecs never touch the server.

- **NIP-07** browser extension (Alby/nos2x) — kind-22242 challenge.
- **NIP-46 bunker** — paste `bunker://`, server client keypair talks
  kind-24133 (NIP-44 encrypted) to your signer app: `connect`, then
  `sign_event` for the login challenge. The mobile login answer.
  `POST /api/nostr/login/nip46`, poll `GET .../nip46/status`.
- **NIP-55 Android** — `POST /api/nostr/login/nip55` returns an
  Amber-style `nostrsigner:` intent URI; signed event posts back to
  `/api/nostr/login`.
- **Read-only npub** — `POST /api/nostr/login/readonly`: spectate /
  profile only; server rejects money/play moves for that session.
- **Guest** fallback + one-time guest→npub migration unchanged.

## Crypto (stdlib, test-vector driven)

BIP-340 Schnorr (existing), **NIP-44 v2** (secp256k1 ECDH, HKDF,
ChaCha20, HMAC-SHA256, padding), bech32 **NIP-19** entities
(npub/nprofile/nevent/naddr), NIP-21 `nostr:` deep links.

## Relay layer

Relay pool with per-relay health, **NIP-11** info, **NIP-42** auth,
**NIP-45** COUNT, **NIP-65** outbox metadata, REQ/EOSE query with
signature verification, and a SQLite **offline publish queue**
(dedupe by event id, retry via `POST /api/nostr/queue/flush`).
Relay down → queue + local play continues. Dealer relay (own strfry)
is canonical; public relays are mirrors, never sole copy.

## Blackjack × Nostr

- Kind-0 **profiles** (name/picture/nip05/lud16) + kind-3 **follows**
  + kind-10002 relay list + kind-10050 DM relays:
  `GET /api/nostr/profile?npub=…` (cached, outbox-aware).
- **NIP-58 badges**: definitions kind-30009, awards kind-8 for
  unlocked achievements — portable reputation across games/clients.
  `GET /api/nostr/badges`, `POST /api/nostr/badges/publish`.
- **Standings/proof events**: signed kind-30078 snapshots
  (`hgx-arcade:standings:blackjack:<window>`, proof by round) with
  nevent links. `POST /api/nostr/standings/publish|proof/publish`.
- **DM invites**: NIP-17/59 gift wrap (kind-14 rumor → 13 seal →
  1059 wrap, ephemeral wrap key, randomized timestamp).
  `POST /api/nostr/dm-invite` always returns a copyable fallback link.
- **Table chat on Nostr**: NIP-53 live table event kind-30311 +
  live chat kind-1311 dual-write from `/api/chat` (NIP-29 groups
  planned pending relay support; NIP-28 is unrecommended upstream).
- **Zaps (NIP-57)**: kind-9734 request, lud16 LNURL resolution,
  invoice returned to pay. Settlement needs recipient zap-capable
  LNURL + Lightning liquidity — stated, never faked.
- **Nutzaps (NIP-61)**: kind-9321 Cashu proof tips + kind-10019 mint
  recommendation; redemption gated by mint liquidity.
- **Presence (NIP-38)** kind-30315 opt-in, expiring.
- Flex social graph: NIP-22 comments (1111), NIP-25 reactions (7),
  NIP-18 reposts (6), kind-3 follows, NIP-51 lists, NIP-78 prefs —
  signed events via `POST /api/nostr/event` (verified, then published).

## Other games + platform × Nostr

- **Registry over relays**: signed addressable kind-30078
  `hgx-arcade:table:<id>` with NIP-40 expiration (heartbeat =
  republish), game catalog `hgx-arcade:game:<id>`, **NIP-89** handler
  kind-31990, live event kind-30311. `POST /api/nostr/registry/publish`
  (dealer), `GET /api/nostr/registry/discover` (signature-verified
  merge; Genesis pinned by canonical npub + onion).
- Cross-game identity/reputation: one npub, badges + standings +
  follows aggregate in the lobby profile for every future game.
- **NIP-98** HTTP auth (kind-27235) as session alternative.
- Event schema versioning: every HGX event carries `["hgx","arcade/1"]`
  + `"schema":1`; parsers ignore unknown fields, accept N and N-1.

## Compliance + honest gates

Live matrix: `GET /api/nostr` (signers, relays + health, queue,
per-NIP status/kinds, gates). Draft NIPs (46/47/55/57/60/61/75) are
implemented defensively. Zaps/NWC settlement: Lightning liquidity.
Nutzaps: mint liquidity. DM invites: recipient kind-10050 relays.
Public relays may filter gambling-adjacent content; proof/history
remain in local SHA-256 hash chains regardless.

@basementjarvisu · basementjarvisunleashed@gmail.com
