# Architecture

21 Sats is deliberately small: two Python files, one HTML file, SQLite.
No frameworks, no pip installs, no build step.

```mermaid
flowchart LR
    subgraph Players
        B[Browser + NIP-07 extension]
    end
    subgraph Operator["Operator's machine / VPS"]
        S[server.py<br/>game + ledger + cashier client]
        DB[(SQLite<br/>players, ledger, hands,<br/>deposits, withdrawals)]
        K[config/cashier.json<br/>LNbits keys, server-side only]
        TK[data/nostr_table_key.json<br/>table identity]
    end
    LN[LNbits cashier wallet]
    NODE[Operator's Lightning node]
    R[Nostr relays]

    B -->|HTTPS + access code + session token| S
    S --> DB
    S --> K
    S --> TK
    S -->|invoice create / check / pay| LN
    LN --> NODE
    S -->|kind-1 result notes| R
    B -.->|signs login challenge locally| B
```

## Trust model

- **The browser is never trusted.** Cards, escrow, balances and settlement
  are decided in `server.py`. The dealer's hole card is never sent to the
  browser while a hand is live.
- **The operator is the house.** Real sats sit in the operator's LNbits
  cashier wallet. Players trust the operator the way they would trust a
  friend running a home game — this is software for private games, not a
  trustless casino.
- **Keys never leave the server.** LNbits admin/invoice keys are read from
  `config/cashier.json` server-side and are never sent to browsers, logged,
  or included in API responses. The table Nostr key only signs result
  notes; it holds no funds.
- **Identity is a keypair.** NIP-07 login proves control of a Nostr pubkey
  by signing a one-time kind-22242 challenge (replay- and tamper-checked).
  Sessions are random tokens, stored hashed, 30-day expiry.

## Money flow

1. **Deposit:** server asks LNbits for an invoice (invoice key) → player
   pays from any Lightning wallet → server polls LNbits → on settlement the
   player's real-sats balance is credited exactly once (the deposit row's
   `credited` flag makes double-crediting impossible).
2. **Bet:** escrowed from the player's balance into the hand, ledger row
   written for every movement.
3. **Settlement:** payouts/refunds are ledger rows against the same player.
4. **Withdrawal:** player's invoice is decoded, amount escrowed, paid via
   the admin key; any failure auto-refunds the escrow.

Caps: bets 21–21,000 sats; deposits/withdrawals ≤ 210,000 sats.

## Provably fair shoe

Each six-deck shoe is shuffled from a random seed. The SHA-256 commitment
of the seed is shown before dealing; the seed is revealed at reshuffle.
Anyone can re-run the shuffle and verify every card dealt came from the
committed shoe.

## Files

| File | Purpose |
|---|---|
| `server.py` | Game engine, HTTP API, SQLite ledger, LNbits cashier client, Nostr login + publishing |
| `nostr.py` | Pure-Python BIP-340 Schnorr, bech32 npub, NIP-01 events, relay WebSocket client |
| `index.html` | Table UI (thin client) |
| `play-offline.html` | Original single-file play-sats table, no server |
| `tests/` | Integration + rigged-shoe scenario suites (mock LNbits) |
| `docs/DEPLOY.md` | Online private-game deployment (Caddy TLS / Tor) |
| `docs/API.md` | HTTP API reference |

@basementjarvisu · basementjarvisunleashed@gmail.com
