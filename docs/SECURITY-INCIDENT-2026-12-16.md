# Security Incident — 2026-12-16: Genesis table Nostr secret key exposed

Status: **key rotated; file removed from HEAD; history purge pending force-push (see below).**
No real sats were ever at risk: real-sats mode has never been enabled, LND has
0 channels, and no funds were held by this key. It is a Nostr signing identity only.

## What happened

`data/nostr_table_key.json` — the Genesis table's Nostr secret key — was
committed to this public repository during the 2026-12-16 build and was
fetchable anonymously (raw URL returned 200). Anyone holding it could sign
Nostr events impersonating the Genesis table (fake standings/proofs).

Prior "scrub-audited" claims in this repo's history were wrong. The audit
that found this is the Phase 0 real-app audit (`docs/real-app/SPEC.md`).

Verified NOT exposed: `data/blackjack.db` (404 anonymously), cashier/LNbits
keys, wallet seeds, user screenshots.

## Old identity — compromised, do not trust

- Old table npub: `npub16p8x64wfer573d09uxr5u5najn30lfe8ppdwvv8dnrrvz0kh30ls7j3kfz`
- Any event signed by this key must be treated as untrusted from now on.

## New identity

- New table npub: `npub1gy53aynyefgsptwlpwrrnt3c5yrn9sns7jyngaj94s9n4v944y2qtt62zu`
- Rotated 2026-12-16 evening ET on the operator laptop: container stopped,
  old key file deleted (no backup kept), container restarted, server
  generated a fresh keypair; `/api/health` verified serving the new npub,
  `real_sats_allowed: false`.

## Remediation

1. ✅ Key rotated on the live Genesis table; old key deleted.
2. ✅ `data/nostr_table_key.json` deleted from repo HEAD.
3. ✅ `.gitignore` covers `data/*`, `*.db`, `nostr_table_key.json`, secrets.
4. ✅ CI secret scanning added (`.github/workflows/gitleaks.yml`, full history).
5. ⏳ **History purge**: the file still exists in past commits until history
   is rewritten (`git filter-repo --invert-paths --path data/nostr_table_key.json`)
   and force-pushed, followed by a GitHub Support request to purge cached
   commit views. Rotation (step 1) is what makes the leaked key useless;
   the purge removes the artifact. A prepared rewritten history + exact
   commands accompany this note in the operator's records.
6. Real-sats mode stays locked until the Phase 4 exit gate in
   `docs/real-app/ROADMAP.md` (2,100-sat proof cycle, drift 0).

## Lesson

Snapshot pushes must exclude `data/` by construction, and CI must scan for
secrets before merge — both now enforced. No feature claim in this repo
should be trusted without a test or a live check behind it.
