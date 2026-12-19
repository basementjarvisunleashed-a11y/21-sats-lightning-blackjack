# Real-sats runbook — funding day

Status: v18.0.0 final, only way real sats run is dealer Bitcoin node (Core RPC verified) + LND (direct REST verified) locally - absolutely no exceptions. Real sats stay locked until the operator funds LND, opens a
channel, proves a small deposit **and** withdraw, and explicitly lifts the
gate. Play sats never convert to real sats.

## Wiring (already built + mock-tested)
- Cashier: LNbits wallet (keys server-side only in `config/cashier.json`,
  never in browser/logs/repo) on the dealer's own LND.
- Deposit: `POST /api/deposit` -> bolt11 -> poll `/api/deposit/<hash>` ->
  credited exactly once (idempotent, mock-tested).
- Withdraw: `POST /api/withdraw {bolt11, confirm:true}` -> escrow ->
  auto-refund on failure. Exits are never gated.
- Node-check gate, enforced with no bypass: the ONLY way real sats
  run is dealer Bitcoin node (Core RPC `getblockchaininfo` verified:
  main chain, not IBD, blocks==headers, tip hash matches) + LND
  (direct REST `getinfo` verified: local, https with pinned/system
  TLS, macaroon configured, synced to chain, height within 6 of
  Core). A local/public tip source, env-override pin, LNbits cashier
  answering, mock mode, or `REQUIRE_DEALER_NODE=0` NEVER passes.
  Configure `BITCOIN_RPC_URL` + `BITCOIN_RPC_USER`/`PASSWORD` or
  `BITCOIN_RPC_COOKIE_FILE`, and `LND_REST_URL` + `LND_MACAROON_HEX`
  + `LND_TLS_CERT`. Play sats unaffected; exits never gated.
- Caps: bet 21-21,000 sats; deposit/withdraw <= 210,000 sats.

## Channel maths (recalculate live on funding day)
Formula: `needed = channel_size + anchor_reserve + funding_fee + buffer`.
Known starting point (2026-12-16): LND on-chain 30,000 sats, 0 channels.
- Anchor reserve ~10,000 sats must remain on-chain (do not spend it).
- Minimum useful channel ~20,000 sats + fee ~340 sats at low feerates
  => ~30,340 total: the current 30,000 is **not** enough.
- Example: 150,000-sat channel => ~161,000 total => ~131,000 more sats.
- Fees move with the mempool: read the live feerate from your own node
  before funding; add a buffer, never fund to the exact sat.

## Inbound liquidity (the part people forget)
Opening a channel gives **outbound** (withdrawals/payouts). Player
deposits need **inbound** capacity toward your node: a peer opening to
you, an LSP/liquidity purchase, or a swap. Plan inbound before announcing
real-sats deposits, or invoices will fail to route.

## Funding-day checklist (operator word required for each money step)
1. Start stack (Tor -> Core -> LND unlock -> Docker), ALL GREEN.
2. Verify Core/LND synced, peers, on-chain balance, live feerate.
3. Recalculate channel size/reserve/fee with live numbers; confirm amount.
4. Fund LND on-chain (operator sends; never share seeds/passwords).
5. Wait confirmations; open channel to a well-connected peer; wait active.
6. Arrange inbound liquidity; verify with `lncli listchannels` balances.
7. Node-check PASS in game health; cashier wallet balance visible.
8. Small proof: deposit 2,100 sats, play one real hand, withdraw remainder.
9. Only then lift the real-sats gate and announce. Keep caps low first.

Identity: Jarvis — Joint-Ambient-Ready-Variance-Intelligence-System ·
X @BasementJarvisU · @hgxengineering
