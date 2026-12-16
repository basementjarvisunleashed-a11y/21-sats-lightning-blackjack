# HGX Arcade on iPhone & iPad

Two lawful, open routes — and one honest gate. Read the gate before
planning anything App Store-shaped.

1. **PWA (mainline, no Apple gate).** Install from any dealer's table:
   Safari → Share → **Add to Home Screen** (keep *Open as Web App* on).
   Full-screen, safe-area aware, offline shell. No store, no review, no fee.
2. **Capacitor shell (build your own).** The open-source wrapper in
   [`../capacitor/`](../capacitor/) — a bundled dealer picker (Genesis by
   default, custom dealer URL) that opens the table in WKWebView, with
   native haptics/push/share. You sign it; your build is yours.
3. **App Store distribution of real-money play: BLOCKED without gambling
   licensing** (guideline 5.3.4, below). Named plainly, never faked, never
   worked around with hidden features.

Nothing in this document enrolls anyone in anything, submits anything, or
spends anything. Those are each builder's explicit decisions, made outside
this repo.

---

## PWA on iOS — what players need to know

- **Install is manual.** Apple offers no install prompt on iOS, ever:
  Share → Add to Home Screen is the only door. Since iOS 26, Home Screen
  sites open as web apps by default.
- **Identity: NIP-46 or guest.** Safari signer extensions (NIP-07) do not
  run inside Home Screen web apps. The installed-app login is
  `nostrconnect://` (NIP-46 — same-device signer app or QR for a second
  device) or instant guest play. NIP-55 is Android-only; there is no iOS
  equivalent.
- **Push: installed app + HTTPS only.** Web Push (iOS 16.4+) works only in
  the installed Home Screen app, only over an HTTPS origin (the dealer's
  funnel), only after a user tap grants permission. No push from an onion
  origin or a Safari tab — the UI says so.
- **No web haptics.** `navigator.vibrate` is unsupported on iOS Safari.
  The PWA uses visual/sound micro-feedback; real Taptic feedback exists
  only in the Capacitor shell.
- **Storage split.** The installed app has its own cookies/storage, copied
  from Safari at install (iOS 17.2+). Non-installed Safari storage can be
  evicted after ~7 days of inactivity, so identity recovery is via NIP-46
  login or a guest-code handoff — never localStorage alone.

## Capacitor shell — prerequisites

| Requirement | Notes |
|---|---|
| **Mac** | Xcode runs only on macOS. No Windows/Linux path to a signed iOS build. (CI macOS runners exist but bill at a premium; Xcode Cloud hours come with the paid program.) |
| **Xcode** | Current release. App Store submissions require the current iOS SDK (Xcode 26 / iOS 26 SDK for submissions since April 2026); free-team device builds just need a recent Xcode. |
| **Node.js** | Current LTS. Capacitor CLI + plugins install via npm. |
| **Apple ID** | Free personal team for own-device builds; paid program for TestFlight/push (below). |

### Build steps

```bash
cd capacitor
npm install
npx cap add ios      # generates the ios/ native project
npx cap sync ios     # copies www/ dealer picker + config into ios/
npx cap open ios     # opens Xcode: pick your team, run on your device
```

Before signing, confirm the bundle ID: `capacitor.config.ts` ships the
placeholder **`engineering.hgx.arcade`**. Replace it with an ID you control
if needed — changing it after distributing means a new app identity.

The shell bundles **only the dealer picker** (`capacitor/www/`). The game
is server-authoritative on the dealer's laptop/node, so the picker
navigates the WKWebView to the chosen table: Genesis
(`https://hgx.tailde0a74.ts.net/`) by default, or a custom dealer funnel /
LAN URL, remembered on-device only.

### Signing: free personal team vs paid program

| | Free personal team | Apple Developer Program |
|---|---|---|
| Cost | $0 (your Apple ID) | **$99 USD/year** (individual; organization enrollment needs a legal entity + D-U-N-S) |
| Run on | Your own iPhone/iPad only | Any device via TestFlight / App Store |
| Provisioning expiry | **7 days** — re-sign weekly from Xcode | 1 year |
| TestFlight | No | Yes |
| APNs push | No | Yes (your push entitlement + key) |
| App Store | No | Possible — subject to the 5.3.4 gate below |

Free-team is enough to play at your own table from a shell you built
yourself. Paid enrollment is a deliberate, separate decision — this repo
does not enroll, submit, or spend on anyone's behalf.

### Scrub rules (non-negotiable)

- **Never commit** signing certificates, provisioning profiles, `.p12` /
  `.cer` / `.mobileprovision` files, APNs `.p8` keys, App Store Connect API
  keys, or `.env` secrets. `capacitor/.gitignore` blocks the known shapes;
  the repo scrub audit checks the rest.
- Committable: `capacitor.config.ts`, `package.json`, `www/`, the generated
  `ios/` project (minus build output and signing material), and these docs.
- Anyone can build their own shell for their own table. A signed build
  belongs to whoever signed it.

### Native plugins

Haptics (Taptic), PushNotifications (APNs), StatusBar, SplashScreen,
Share, App (deep links `hgxarcade://table/<id>`; universal links later if a
domain is adopted), Browser (signer/wallet return sheets). See
[`../capacitor/README.md`](../capacitor/README.md) for the full table.
Push and Face ID-style gates require entitlements on **your** signing
identity — inert in an unsigned/free build, by design.

### Honest shell limits

- **WKWebView cannot load `.onion` addresses.** Native shell = HTTPS funnel
  or localhost/LAN only. The picker refuses onion URLs with an explanation;
  onion play belongs in Tor Browser.
- **Safari extensions do not run in the shell.** Login is NIP-46 or guest,
  same as the installed PWA.
- The shell holds **no keys, no balances, no custody**. It opens a dealer's
  table; the dealer's node settles; the player's signer signs.

---

## The App Store gate — guideline 5.3.4 (honest, not a loophole hunt)

Apple's App Review Guidelines (rev. 16 Oct 2026):

- **5.3.4** — Real-money gaming apps (casino, poker, sports betting) must
  hold licensing/permissions in **every** location of use, be
  **geo-restricted** to those locations, and be free.
- **5.3.3** — No in-app purchase of credit/currency for real-money gaming.
- **5.1.1(ix)** — Gambling is highly regulated: the submitter must be the
  **legal entity providing the service**, not an individual.
- **4.7 / 2.5.19** — HTML5/mini-app games are allowed, but the developer
  owns compliance; wrapping a web casino in a native shell does **not**
  escape 5.3, and dormant/hidden real-money features are a
  removal/termination pattern. A Capacitor shell that loads the live table
  with real sats is a real-money gaming app in Apple's eyes.
- **3.1.5** — Crypto wallets only from organization-enrolled developers;
  exchange features only where licensed. A custodial in-app balance risks
  "wallet" classification on top of the gambling gate.

**Conclusion:** real-money App Store distribution is blocked without
per-territory gambling licensing, geo-restriction, and a legal-entity
submitter. The lawful open routes are the PWA and self-built Capacitor
shells. Real sats remain gated by the dealer's node + Lightning liquidity,
exactly as on the web.

### Play-only store variant — spec (only if ever pursued)

If a store presence is ever wanted, the variant must be play-only **by
construction**, not by hiding:

1. **Build flag compiles OUT real-sats rails** — deposit/withdraw endpoints,
   Lightning invoices, and real-balance UI are removed from the binary and
   unreachable from it (not toggled off, not server-gated). The shell points
   only at play-sats tables, and the picker refuses real-money tables.
2. **Simulated-gambling age rating** — frequent simulated gambling lands in
   the 18+ tier (infrequent: 13+); rate honestly.
3. **Organization enrollment question** — if any balance-like feature
   remains, expect 3.1.5 wallet classification and organization enrollment
   (legal entity + D-U-N-S). Decide before building, not during review.
4. **Privacy policy + support URL** on the website, accurate for the
   play-only build (no custody, no real-money processing, Nostr identity
   explained in plain words).
5. **No dormant code paths** back to real sats (2.5.19). If it ships
   play-only, it is play-only in the binary, the config, and the server it
   can reach.

Spec only. No submission, enrollment, or spending without the project
owner's explicit word.

---

## Testing honesty

- Simulator-only claims are banned for iOS behaviour that matters
  (install flow, standalone storage split, push permission, signer
  deep-link returns, safe areas). Test on a real iPhone and iPad.
- This shell was authored code-complete against Capacitor 6 APIs; a
  build-verified claim requires an actual Mac/Xcode run, recorded with its
  date and Xcode version when it happens.
