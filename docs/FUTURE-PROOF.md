# Future-proofing 21 Sats — Bitcoin tools & utilities survey

Goal: every operator runs their own stack; every player can verify.
Status words are honest: **live** (running on Genesis), **ready**
(code/docs exist, needs liquidity or operator action), **roadmap**
(designed, not built), **watch** (external maturity not there yet).

| Tool / utility | Role in 21 Sats | Status |
|---|---|---|
| Bitcoin Core | Dealer node-check gate, block-height rounds, proof anchor | live |
| LND | Lightning cashier rail, channels, watchtower client | live, 0 channels (funding pending) |
| Tor (onion + SOCKS) | Genesis reachable worldwide, Core/LND privacy | live |
| Tailscale Funnel | Clearnet HTTPS door to the laptop table | live |
| LNbits | Cashier wallet, invoices, escrow accounting | live |
| BTCPay Server | Merchant rail, watch-only xpub, own payment processor | live (watch-only) |
| mempool.space (self-hosted) | Fee/block truth for proofs and channel opens | live |
| Nostr (strfry relay) | Identity (NIP-07/46), registry, standings, proofs, chat | live |
| Cashu mint (Nutshell) | Ecash buy-in/out rail | ready, liquidity-gated |
| Fedimint federation | Community custody, gateway Lightning leg | ready, gateway not joined |
| Sparrow Wallet | Cold/watch-only treasury, PSBT signing | live |
| LND watchtower | Channel breach protection for operators | roadmap: enable client + document server |
| HTLC / hold invoices | Escrowed bets: settle on outcome, refund on timeout | roadmap, see TIMELOCKS.md |
| DLCs (Discreet Log Contracts) | Oracle-settled side bets without trusting the house | watch |
| Ark / statechains | Off-chain balance scaling for small tables | watch |
| Silent Payments (BIP-352) | Private operator donation/treasury addresses | roadmap |
| PSBT + multisig treasury | Bounty/jackpot funds need m-of-n, never one hot key | roadmap |
| Miniscript policies | Auditable vault/bond spending conditions | roadmap, see TIMELOCKS.md |
| BIP-39/85, metal backup | Seed survival for operator treasury | operator duty, documented |
| Proof hash chains + commit-reveal shoe | Fairness anyone can re-verify | live |
| Quality/health/uptime score | Rank tables by measured behaviour | live (formula), telemetry roadmap |

## Principles

1. **No new trust.** A tool joins only if it removes trust or adds
   verification. Convenience that adds a custodian is rejected.
2. **Exit always.** Withdrawals, refunds and self-exclusion are never
   gated by node checks, limits, or operator mood.
3. **Small hot float.** Table wallets hold working float only;
   treasury is cold, multisig, timelocked (TIMELOCKS.md).
4. **Honest labels.** Final is final, gated is gated. Only way real sats run: dealer runs a Bitcoin node (Core RPC verified) + LND (direct REST verified) locally. Absolutely no exceptions. (REAL-SATS-RUNBOOK.md).
5. **Open source everything.** MIT, every version accessible,
   GitHub is the front door.

Companion docs: [TIMELOCKS.md](TIMELOCKS.md) ·
[QUANTUM.md](QUANTUM.md) · [BUG-BOUNTY.md](BUG-BOUNTY.md) ·
[RESPONSIBLE-PLAY.md](RESPONSIBLE-PLAY.md) ·
[COMMUNITY.md](COMMUNITY.md)

HGX Arcade · HGX Engineering · Jarvis
