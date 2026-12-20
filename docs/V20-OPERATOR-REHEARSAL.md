# v20 sovereign operator rehearsal (Issue #14)

Honest status: rehearsal kit + simulated drill shipped; the LIVE signet
drill on the operator machine is the remaining gate. No live signet
Core+LND sync is claimed here. Real sats stay LOCKED until every
Real Sats Runbook gate is green.

## Kit (live)
- `operator20.py` + `/api/operator20/*`: network guard (signet/testnet/
  regtest only, mainnet refused for rehearsal), least-privilege macaroon
  permission-name check (admin/onchain-write refused), SCB SHA-256
  fingerprint (contents never returned), kill switch (both
  ALLOW_REAL_SATS and dealer node-check required), ledger-vs-cashier
  reconciliation (zero drift), unsigned Nostr announcement draft
  (sign via NIP-07/46; secret keys never pasted), simulated drill.
- Registry +10 operator-v20 entries (350 total).

## Live drill (operator machine, signet)
1. Bitcoin Core signet sync over Tor; record height + peer count.
2. LND signet wallet; seed on paper only, never typed into chat/git.
3. Bake least-privilege macaroon (invoices read/write + info read);
   verify with `/api/operator20/macaroon?perms=...`.
4. Open a signet channel; export SCB; record its SHA-256 only.
5. Restore drill: fresh LND dir, seed restore + `lncli restorechanbackup`
   with the SCB; record outcome + timing, no secrets.
6. Watchtower client configured; record tower pubkey (public) + status.
7. Kill-switch test: ALLOW_REAL_SATS=0 locks real sats, play sats work,
   withdrawals never blocked.
8. Reconciliation: ledger vs cashier drift = 0 sats.
9. Nostr announcement signed in signer, published to own relay.
10. Monitoring: /api/health + /api/audit watched; incident runbook
    (docs/REAL-SATS-RUNBOOK.md) walked once end to end.
Record evidence (heights, hashes, timings — never secrets) on Issue #14.
Exact copy-paste checklist: [ISSUE14-SIGNET-DRILL-RUNBOOK.md](ISSUE14-SIGNET-DRILL-RUNBOOK.md).
Acceptance closes only when steps 1-10 evidence is posted.

HGX Arcade · HGX Engineering · Jarvis
