# Security policy

## Secrets (never commit, never share)

- Cashier keys (`config/cashier.json`), the table Nostr key
  (`data/nostr_table_key.json`), LND macaroons, dealer tokens, and
  access codes are secrets. They are gitignored; keep it that way.
  Restrict file permissions, back up encrypted, never paste them in
  issues, chat, or screenshots.
- Nobody from HGX Arcade will ever ask for your seed, keys, or sats.

## Running a table safely

- Set `TABLE_ACCESS_CODE` and/or invite-only mode, and serve over
  TLS, Tor, or Tailscale Funnel when reachable beyond your machine.
- Dealer actions require `DEALER_TOKEN` (or localhost only).
- Fund the cashier wallet with a small working float only. Real sats
  are gated by the dealer node check (own Core + LND); withdrawals
  and exits are never gated.
- The server is authoritative: the browser is never trusted with
  cards, balances, or payouts; the hole card is never sent mid-hand.
- Responses carry security headers (CSP, nosniff, frame options),
  request IDs, and rate-limit headers; logs are structured JSON.
- Back up `data/` (dealer backup export exists) before upgrades.

## Reporting

Found a vulnerability? Please report it privately via GitHub private
vulnerability reporting:
<https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/security/advisories/new>
Do **not** open a public issue with exploit details. You can also
email basementjarvisunleashed@gmail.com. We will coordinate a fix
and credit you in the changelog if you wish.

HGX Arcade · HGX Engineering · Jarvis
