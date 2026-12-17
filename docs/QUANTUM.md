# Quantum resistance — honest roadmap

**21 Sats is not quantum-proof. Nobody's Bitcoin stack is, today.**
Anyone claiming otherwise is selling something. Here is the honest
position and the plan.

## Facts

- Bitcoin signatures (ECDSA/Schnorr) fall to a large fault-tolerant
  quantum computer running Shor's algorithm. No such machine exists
  publicly; timelines are speculation.
- Hash functions (SHA-256) lose only square-root strength to Grover;
  256-bit hashes remain effectively safe. Our proof chains,
  commit-reveal shoe and hash-linked ledgers are hash-based and age
  well.
- Coins in hashed addresses (P2WPKH/P2TR with unrevealed keys) are
  safer than reused addresses with exposed public keys. Address
  reuse is the real, present-day risk multiplier.

## What we do now

1. **Address hygiene:** never reuse addresses; watch-only xpubs for
   BTCPay; fresh deposit addresses per player/session.
2. **Hash-based proofs:** fairness proofs rely on SHA-256
   commitments, not signatures, wherever possible.
3. **Key rotation:** table Nostr key rotated 2026-12-16 after the
   leak (SECURITY-INCIDENT-2026-12-16.md); rotation is routine,
   not an emergency procedure.
4. **Small hot floats:** quantum or classical, a compromised hot
   wallet must be a bad day, not the end (TIMELOCKS.md vaults).

## Roadmap triggers (act when real, not before)

- If Bitcoin activates a post-quantum signature soft fork
  (hash-based Lamport/SPHINCS+-style proposals exist), migrate
  treasury first, then table keys, with a public migration window.
- If credible evidence of cryptographically relevant quantum
  hardware appears, freeze new deposits to exposed-key outputs and
  sweep treasury to hashed, unrevealed-key outputs.
- Nostr identity keys are Schnorr; if Nostr adopts PQ identities,
  support dual-signing during transition.

No fake badges, no "quantum-proof" marketing. When the tools exist
in Bitcoin, we adopt them in the open.

HGX Arcade · HGX Engineering · Jarvis
