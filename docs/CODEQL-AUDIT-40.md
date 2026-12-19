# CodeQL audit — Issue #40 (2026-12-18)

9 alerts triaged. No silent dismissals.

| # | Alert | Verdict | Fix |
|---|-------|---------|-----|
| 8,5 | Critical SSRF, server.py | True positive (player/peer-influenced fetches) | `_assert_public_url`/`_safe_urlopen`: http/https only, no URL credentials, host must resolve only to public IPs — loopback/private/link-local (incl. 169.254.169.254 metadata)/reserved refused; onion direct refused. Applied to relay NIP-11 info, LNURL/zap lookup+callback, Cashu mint `_http_json`, web-push endpoint. Operator env endpoints (mempool/LNbits/registry/LND/relays) remain operator choice. `ALLOW_PRIVATE_FETCH=1` explicit LAN opt-in. LNURL name/domain shape-validated + quoted. |
| 9,7,6,4 | High clear-text logging, server.py | True positive (relay results/exceptions logged) | Logs now fixed strings only (`nostr publish ok/failed`, `registry announce failed`); no relay URLs, results, exceptions, tokens, pubkeys or balances logged. |
| 2 | High uncontrolled command line, sovereign.py | **False positive** | sovereign.py contains no subprocess/os.system/Popen/eval/exec at all (regression test asserts this); it is pure maths/parsing. Dismiss with this reason if CodeQL re-flags. |
| 3,1 | High incomplete URL substring sanitization, tests | True (test quality) | Assertions now parse URL and compare scheme/hostname/path exactly (twitter.com, onion hostname). |

Proof: `tests/test_security_codeql.py` (SSRF blocks 127.0.0.1, 169.254.169.254, 10/8, ::1, file:, credentialed URL, onion; no-exec; no sensitive logging). Full suite 194/194 pass.

PR #41 CodeQL re-run found 2 further alerts in changed code, both fixed, not dismissed silently: (1) polynomial regex on lud16 domain — replaced with label-wise `_valid_domain` (no regex, length-capped) + ReDoS regression test; (2) `py/full-ssrf` re-flagged at the single guarded `urlopen` inside `_safe_urlopen` — CodeQL does not model `_assert_public_url` as a sanitizer, so that one line carries an explicit `codeql[py/full-ssrf]` suppression with the guard justification in-code; every caller still passes the public-IP guard and the SSRF tests above prove refusal.
Real sats remain gated. HGX Arcade · HGX Engineering · Jarvis

## Remaining 7 high alerts (2026-12-19 follow-up)
The 7 still-open high alerts were the non-SSRF set above (4 clear-text
logging, 2 incomplete URL substring sanitization in tests, 1 uncontrolled
command line in sovereign.py). Fixes from PR #41 are now hardened further:
every remaining variable print sink in server.py is a fixed string or a
fixed-shape JSON line (timestamp + event + allowlisted action/status code;
no IP, path, query, amounts, relay URLs, exceptions, or tokens logged).
Test URL assertions parse and compare scheme/hostname/path exactly.
sovereign.py still contains no subprocess/os.system/Popen/eval/exec
(regression-tested) — that alert is a documented false positive to dismiss
with this reason if CodeQL re-flags it. Verification: full test suite +
CodeQL re-run on the PR; zero open is claimed only from the Security tab
after that re-run, never from local tests alone.

## Actual live 7 (2026-12-19, correction)
The section above assumed the 7 still-open high alerts were the
logging/URL/command-line set. The live Security tab showed a
different 7: DOM HTML reinterpretation, polynomial ReDoS,
clear-text storage of auth tokens, and unverified TLS. All fixed
in code, none dismissed:

- **DOM HTML**: `textContent` is never reinterpreted as HTML
  (lobby identity built with text nodes; profile/seat names come
  from state and are escaped). Every API-derived string reaching
  `innerHTML` (player/display names, standings, round names,
  card rank/suit, heat-map labels, error messages, website
  hi-scores) is HTML-escaped; numbers are coerced via `fmt()`.
- **Clear-text storage**: guest/session tokens are no longer
  written to or read from `localStorage`. The server sets them
  as `HttpOnly; SameSite=Lax` cookies (`Secure` on HTTPS),
  reuses the cookie identity on `/api/guest`, migrates the guest
  cookie on Nostr login, and clears cookies on logout. Legacy
  stored tokens are purged on page load. Non-browser API clients
  may still use header tokens.
- **TLS**: LND REST no longer uses an unverified context. TLS is
  always verified; pin LND's self-signed cert with
  `LND_TLS_CERT=/path/to/tls.cert`. The macaroon is never sent
  over an unverified connection.
- **ReDoS**: user-input regexes replaced with linear-time parsers
  (guardian endpoint, table/onion host, announce ids, lud16 name,
  web-push origin, splash/icon sizes, BOLT11 HRP, bech32 prefix,
  denomination whole-word tokeniser with length cap, operator
  table name, capacitor URL checks).

Proof: `tests/test_security_codeql.py::test_actual_live_7_dom_storage_tls_redos`
plus full suite. Zero open is claimed only from the Security tab
after the CodeQL re-run on the merged PR.

## Live 5 + node/LND enforcement (2026-12-19 follow-up)
Clear-text storage: generated table Nostr secret is never written to
disk (operator env/pre-existing file only, else ephemeral); Cashu
change proofs and withdrawal bearer tokens are authenticated-
encrypted at rest (`AT_REST_ENCRYPTION_KEY`, fail closed for real
Cashu); lobby notes session-only; Capacitor stores origin+path only.
TLS/insecure protocol: public fetches https-only; credentialed
endpoints (LNbits, Fedimint, LND, Core RPC, registry) https or
operator-local only; Nostr relays wss public / ws local only.
Response splitting: cookie name/value and download filename/content
type allowlist-validated; unvalidated Set-Cookie never emitted.
Cookie: HttpOnly + Secure always + SameSite=Lax.
Backend node/LND audit: only way real sats run is Core RPC verified
+ direct LND REST verified locally; tip source/cashier/mock/env
override/REQUIRE_DEALER_NODE never pass. Zero open claimed only from
Security tab after CodeQL re-run on merged PR.
