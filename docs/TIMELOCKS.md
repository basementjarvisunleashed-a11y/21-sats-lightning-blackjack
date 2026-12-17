# Timelock scripts — CLTV, CSV, HTLC, vaults

Design, not yet live money code. Nothing here moves real sats until
it is implemented, tested on signet/regtest, and reviewed.

## Building blocks

- **CLTV (BIP-65, absolute):** output spendable only after a block
  height/time. Use: jackpot unlock date, bounty treasury release,
  operator bond expiry.
- **CSV (BIP-68/112, relative):** output spendable N blocks after
  confirmation. Use: vault unvault delay, refund-after-timeout,
  inheritance/dead-man switch for operator treasury.
- **HTLC:** hash + timelock. Lightning already uses HTLCs; hold
  invoices give the same shape at the table: player's bet is held,
  settled to the house on a loss, released back on a win/push, and
  auto-refunded if the table never settles before expiry. That is
  the escrow design for real-sats rounds — the house cannot sit on
  a bet forever.
- **Vaults (BIP-345 OP_VAULT / covenant-free emulation):** trigger
  transaction starts a CSV delay during which a recovery key can
  claw funds back to cold storage. Until covenants activate,
  emulate with pre-signed transactions + watchtower-style monitor.

## Planned uses, in order

1. **Bet escrow via hold invoices** (HTLC): expiry refund is the
   player's guarantee against a hung/crashed table.
2. **Operator bond:** dealer locks sats in a CLTV output; proven
   cheating (bad proof chain) forfeits the bond to affected players
   via a pre-signed penalty path. Bond size feeds the table's
   quality score.
3. **Jackpot lock:** progressive jackpot in a CLTV+multisig output,
   publicly verifiable balance, unlock only on a verified win.
4. **Bounty treasury:** 2-of-3 multisig + CSV recovery to cold key;
   payouts are PSBTs anyone can audit (BUG-BOUNTY.md).
5. **Inheritance:** operator treasury CSV dead-man path so the
   arcade survives its operator.

## Rules

- Every timelock parameter is published before funds move.
- Refund paths are tested before deposit paths.
- No script is described as trustless if a key can override it;
  override keys, if any, are named in the open.

HGX Arcade · HGX Engineering · Jarvis
