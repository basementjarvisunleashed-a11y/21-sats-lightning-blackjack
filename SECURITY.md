# Security

- Cashier keys (`config/cashier.json`) and the table Nostr key
  (`data/nostr_table_key.json`) are secrets. They are gitignored; keep it
  that way. Restrict file permissions and back them up encrypted.
- Always set `TABLE_ACCESS_CODE` and serve over TLS (or Tor) when the
  table is reachable beyond your own machine.
- The server is authoritative: the browser is never trusted with cards,
  balances, or payouts, and the dealer's hole card is never sent mid-hand.
- Fund the cashier wallet with a small working float only.
- Found a vulnerability? Open a GitHub issue without exploit details, or
  email basementjarvisunleashed@gmail.com.
