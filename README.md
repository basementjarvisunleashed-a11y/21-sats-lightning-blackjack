# 21 Sats — Lightning Blackjack

**J.A.R.V.I.S. presents:** an open-source, self-hosted blackjack table for
private games — with **Nostr identity**, **Lightning settlement**, and
**Cashu + Fedimint ecash rails** built in. Five seats, one dealer.

Run your own table on your own machine or server. Invite your people, set an
access code, and play. No accounts, no passwords, no third-party casino:
players connect with their Nostr keys (NIP-07), balances follow their
identity, and real sats move through **your** LNbits cashier wallet on
**your** Lightning node.

![status](https://img.shields.io/badge/status-v2-brightgreen)
![license](https://img.shields.io/badge/license-MIT-blue)
![python](https://img.shields.io/badge/python-3.11%2B%20stdlib%20only-yellow)
![bitcoin](https://img.shields.io/badge/bitcoin-lightning-orange)
![nostr](https://img.shields.io/badge/nostr-NIP--07-purple)

## Quick start (play sats, 60 seconds)

```bash
git clone https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack.git
cd 21-sats-lightning-blackjack
docker compose up -d --build
# open http://localhost:2121
```

No Docker? It is pure Python standard library — zero dependencies:

```bash
python3 server.py
# open http://localhost:2121
```

You get a full table immediately: 21,000 play sats, six-deck shoe, dealer
stands on all 17s, blackjack pays 3:2, double, split to 4 hands, insurance.

## Private online games

Put it online for your crew with an access code and TLS — see
[docs/DEPLOY.md](docs/DEPLOY.md) for the full guide (VPS + Caddy, or Tor
onion). The short version:

```bash
TABLE_ACCESS_CODE=pick-a-good-one docker compose up -d --build
```

Anyone without the code gets a locked door. Players who connect Nostr keep
their own balances across sessions; guests share the house guest bankroll.

## Nostr built in

- **Login with Nostr (NIP-07):** players sign a challenge with Alby, nos2x,
  or any NIP-07 extension. No passwords, no email. Balances, deposits,
  withdrawals and history are tied to their npub.
- **Relay publishing:** set `NOSTR_RELAYS=wss://relay.example.com,...` and
  every settled hand is published as a kind-1 note from the table's own
  keypair (generated on first run, kept in `data/`), tagged
  `#21sats #blackjack #lightning`, with the shoe commitment included.
- Pure-Python BIP-340 Schnorr + bech32 + a minimal WebSocket relay client
  in [`nostr.py`](nostr.py) — no dependencies.

## Lightning built in

Real-sats play settles through an [LNbits](https://lnbits.com) cashier
wallet on the operator's own node:

1. Create a wallet in your LNbits (e.g. "21 Sats Blackjack Cashier").
2. Copy `config/cashier.example.json` to `config/cashier.json` and fill in
   that wallet's admin + invoice keys. **Never commit this file** — it is
   gitignored.
3. Point `LNBITS_URL` at your LNbits and restart.

Deposits credit a player's real-sats balance when the invoice settles
(idempotently — double-crediting is impossible). Withdrawals decode the
player's invoice, escrow, pay, and auto-refund on failure. Caps are built
in: bets 21–21,000 sats, deposits/withdrawals max 210,000 sats. Set
`ALLOW_REAL_SATS=0` to run a play-sats-only table.

> You are the operator of your table. Keep the cashier wallet funded with
> only what the table needs, back up your node, and check the laws that
> apply to you before running real-sats games for other people.

## Multiplayer (v3)

Up to **5 seats** per round against one dealer hand. Take a seat with your
bet (plus optional Perfect Pairs / 21+3 side bets), any seated player deals,
turns run seat by seat — hit, stand, double, split, surrender — then the
dealer plays once and every seat settles. Table chat and a leaderboard are
built in. Solo play works exactly as before.

## Cashu + Fedimint — not centralized custody

Players should not have to trust a table account. Two ecash rails sit beside
the LNbits cashier:

- **Cashu:** deposit by pasting a token (melted at the mint, credited once
  settled, replay-locked); withdraw as a fresh blind-signed token
  (pure-Python BDHKE). Set `CASHU_MINT_URL` to your mint; allowlist extra
  deposit mints with `CASHU_ACCEPT_MINTS`.
- **Fedimint:** set `FEDIMINT_GATEWAY_URL` to a gateway joined to a
  federation. Ecash stays with the federation guardians; the table sees
  only the Lightning leg through the gateway.

Honest scope: between deposit and withdraw your balance is a table-ledger
claim, and ecash is a bearer claim on its mint/federation. What ecash
removes is account custody at the edges — you arrive holding bearer ecash
and you leave holding bearer ecash.

## Flex, post, standings (v4)

Win a hand, flex it: one tap composes a post with your net, result and
side-bet hits, a 1200x630 share card, a **Share on X** button (pre-written,
posts from your own account) and **Share on Nostr**. Every flex lands in
the table feed with **comments and likes**. **Standings** rank everyone
all-time, weekly or daily, play and real sats separated: win rate, net,
biggest win, streak, blackjacks, points = net + wins x 21.

## Rail betting (v5)

Guests bet on the players. Before the deal, anyone not in a seat can back
or fade it: seat **wins/loses** pays 1.9x, seat **blackjack** 9x, seat
**busts** 3.5x, push refunds win/lose picks. Escrowed server-side, settled
with the round, ranked in standings. The rail finally gets action.

## Tips, Wall of Fame, waitlist (v6)

Guests **tip players** at the table in sats, with a message — instant,
announced, and ranked on the **Wall of Fame** (top tippers, biggest tip,
most-tipped player). Guests get their own identity and can **log in with
Nostr (NIP-07)**, migrating their guest balance and history to their npub.
When seats are full, the **waitlist runs on history, not first-come**:
total hands played, then account age, decides who sits next.

**Bitcoin only. Always open source. Every version accessible.**
See [docs/TRANSPARENCY.md](docs/TRANSPARENCY.md) and
[docs/VERSIONS.md](docs/VERSIONS.md).

## Proof (v7) — don't trust, verify

Every deck is committed by SHA-256 before the first card and revealed at
reshuffle. Shuffle entropy mixes the server seed commitment, player/guest
contributions and the Bitcoin block hash. Every hand and every payment is
SHA-256 hash-chained to the one before it, publicly verifiable in one
click. Every game is named after its block height — `Block 980,450 ·
Round 3` — with timestamp and block hash stamped on all history. The
Proof panel is open to the table, the dealer, players, guests and
viewers alike. See `GET /api/proof`.

## Sovereignty (v8)

Every game is **anyone** or **invite-only** at the dealer's setting;
proof stays public either way. The dealer must run **Bitcoin Core +
LND locally** — a live node-check attests it and real sats stay locked
until it passes. Best practice for players: do the same, run your own
node and LND, verify the block height yourself. And you can **start a
Fedimint federation inside the game** with 4 trusted players: founding
wizard, 3-of-4, DKG checklist, hash-chained transcript.

## Lobby (v9) — play via website

Open `/lobby` on any table to see **all hosted games, public and
private**: public games join in one click, private games show locked
(invite required). Tables heartbeat signed announcements to registries;
any table can run a registry, so the lobby is decentralized. The
**Genesis Table** — the first table, on its dealer's own Core + LND +
laptop — is pinned first in every lobby.

## How it works

- **Server-authoritative:** cards, escrow, balances and settlement are
  decided server-side, never in the browser. The dealer's hole card is
  never sent to the browser mid-hand.
- **Provably fair shoe:** the shoe seed is committed by SHA-256 before
  dealing and revealed at reshuffle, so anyone can replay the shuffle.
- **SQLite ledger:** every balance change is a ledger row; every hand is
  recorded. Play-sats and real-sats are separate balances per player.
- **One table, private by design:** one hand at a time, spectating built
  in — only the player who dealt can act.

## Documentation

- [Architecture & trust model](docs/ARCHITECTURE.md)
- [HTTP API reference](docs/API.md)
- [Deploy online: Caddy TLS / Tor onion](docs/DEPLOY.md)

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `PORT` | `2121` | HTTP port |
| `BIND_HOST` | `0.0.0.0` | Bind address inside the container/host |
| `TABLE_ACCESS_CODE` | *(empty)* | Shared secret for private games |
| `ALLOW_REAL_SATS` | `1` | `0` = play-sats only |
| `LNBITS_URL` | `http://host.docker.internal:5000` | Your LNbits |
| `CASHIER_CONFIG` | `/config/cashier.json` | Cashier keys file |
| `DATA_DIR` | `/data` | SQLite DB + table Nostr key |
| `NOSTR_RELAYS` | *(empty)* | Comma-separated relays to publish results |
| `NOSTR_PUBLISH_RESULTS` | `1` | `0` = never publish |

## Tests

```bash
python3 tests/test_server.py      # integration: multiplayer, cashier, Cashu/Fedimint, Nostr
python3 tests/test_scenarios.py   # rigged-shoe: blackjack, insurance, split+double, soft 17, bust
```

79 tests, all passing. The cashier is tested against a mock LNbits; no real
sats move in tests.

## Offline spare

`play-offline.html` is the original single-file play-sats table — open it in
any browser, no server needed.

## Credits

HGX Engineering · HGX Academy · Jarvis

@basementjarvisu · basementjarvisunleashed@gmail.com

MIT licensed — fork it, run your own table, keep it open.
