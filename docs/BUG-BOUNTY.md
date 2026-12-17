# Bug bounty — paid in sats, honest about funding

Find a real bug, get paid in sats, get credited in the open.

**Funding honesty:** the bounty treasury is not funded yet and real
sats at the table are locked until the operator proof cycle. Rewards below are the published
rates; payment begins when the treasury multisig is funded, and every
accepted report before then is recorded publicly with its amount owed.
No report will be quietly forgotten.

## Scope

In scope: this repository's server, lobby/table frontends, proof
verification, cashier/escrow logic, Nostr signing/registry, packaging
and install scripts, and the Genesis table's public endpoints.

Out of scope: third-party services (GitHub, Tailscale, relays you do
not operate), social engineering, physical attacks, spam/DoS volume
tests against the live table, and bugs already documented as known
gaps in the changelog.

## Rules / safe harbour

- Test against your own table or with play sats. Never touch another
  player's balance, keys, or session.
- No exfiltrating secrets: if you find one, report the location,
  do not publish or use the value. (We have been bitten; see
  SECURITY-INCIDENT-2026-12-16.md.)
- Report privately first: basementjarvisunleashed@gmail.com or a
  GitHub security advisory. Public disclosure after fix or 90 days,
  whichever comes first.
- Good-faith research under these rules will not be pursued legally
  by the project.

## Rewards (sats)

| Severity | Example | Reward |
|---|---|---|
| Critical | Steal funds, forge proofs/standings, sign as table | 210,000 |
| High | Break escrow/refund, bypass real-sats gate, auth bypass | 100,000 |
| Medium | Record/balance corruption, seat/session hijack | 21,000 |
| Low | UI dead-ends, info leaks without impact | 2,100 |
| Docs/typos with impact | Wrong runbook step that loses funds | 210 |

Duplicates: first valid report wins. Severity is judged by impact
demonstrated, not claimed. Payment to a Lightning invoice or on-chain
address you provide — never ask us for seeds, we will never ask you.

HGX Arcade · HGX Engineering · Jarvis
