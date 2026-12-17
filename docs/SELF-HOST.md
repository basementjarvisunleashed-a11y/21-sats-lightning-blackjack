# Run your own HGX Arcade table — one command

Everyone runs locally on their own node. No central casino.

## One-command install (play sats first)
```bash
git clone https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack
cd 21-sats-lightning-blackjack && ./install.sh
```
Opens http://localhost:2121 — lobby first, solo vs dealer, fake sats.
Real sats are OFF by default (`ALLOW_REAL_SATS=0`).

## Your stack
- **Bitcoin Core** — your node, your tip. Point `BLOCK_TIP_URL` at your
  own mempool/Core; games are named by block height you can verify.
- **LND** — your Lightning node. Cashier sits on it via LNbits
  (`config/cashier.json`, server-side only) or direct LND REST check.
- **Own BTCPay Server** — run BTCPay beside the table for store
  invoices/payouts on your own node: create store, connect your LND,
  watch-only on-chain wallet from your Sparrow xpub (never seed).
  BTCPay is the merchant rail; the game cashier is the table rail.
  Both settle to your node; neither custodies for anyone else.
- **Own watchtower** — protect channels while offline: run an LND
  watchtower server for your family/federation and add watchtowers as
  a client (`wtclient` in lnd.conf, `lncli wtclient add <pubkey>@<host>`).
  Check health in RTL/lncli; a table with watchtower coverage earns
  operator trust (see AUDIT.md).
- **Own Fedimint federation** — found one in-game (4 guardians, 3-of-4
  wizard) or join your community's; ecash is bearer at the edges,
  gateway settles Lightning. Disabled until gatewayd runs/joins.
- **Nostr** — identity (NIP-07/46/55), signed registry heartbeat,
  standings, badges, and round proofs published to relays; anyone can
  verify signed proofs/standings in the lobby Verify panel and
  `/api/proof/verify-chain`. All games verifiable on Nostr + Arcade.
- **Cashu mint** — optional own mint for bearer ecash deposits.

## Go real (only when ready)
See REAL-SATS-RUNBOOK.md: fund, channel, inbound liquidity, small
deposit/withdraw proof, then `ALLOW_REAL_SATS=1`. Quality score at
`/api/audit` rises only on proven liquidity/payout/uptime.

Identity: Jarvis — Joint-Ambient-Ready-Variance-Intelligence-System ·
X @BasementJarvisU · @hgxengineering
