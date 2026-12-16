# HGX Arcade — Capacitor shell (iPhone / iPad)

Open-source native shell for HGX Arcade, in the repo so **anyone can build
their own shell for their own table**. That is the doctrine: your keys, your
node, your signing identity.

> The PWA is the mainline iOS route (Share → Add to Home Screen from any
> dealer's table — no store, no gatekeeper). This shell is the optional
> native wrapper for builders who want real Taptic haptics, APNs push, and a
> Home Screen icon they signed themselves. Full guide: [`../docs/IOS.md`](../docs/IOS.md).

## What is in here

| Path | What it is |
|---|---|
| `capacitor.config.ts` | App config. `appId: engineering.hgx.arcade` is a **placeholder** — confirm/replace it with a bundle ID you control before signing. |
| `package.json` | Capacitor core + plugins (below). No secrets, no keys. |
| `www/index.html` | The entire bundled web app: a **dealer picker**. Genesis Table by default, or a custom dealer URL (remembered on-device only). |
| `.gitignore` | Keeps build output and **all signing material** out of git. |

The game itself is **not** bundled: it is server-authoritative and runs on
the dealer's laptop next to their Bitcoin Core + LND. The picker navigates
the WKWebView to the chosen table. There is deliberately no `server.url`
baked into the config — no single dealer's table is hard-coded into the
binary.

## Plugins

| Plugin | Why |
|---|---|
| `@capacitor/app` | Deep links (`hgxarcade://table/<id>`), lifecycle, back handling. |
| `@capacitor/browser` | Out-of-scope links (signer/wallet returns) in a Safari sheet. |
| `@capacitor/haptics` | Real Taptic feedback — impossible in iOS web, native-only. |
| `@capacitor/push-notifications` | APNs push (your turn, invites). Needs paid program + your push entitlement; inert without them. |
| `@capacitor/share` | Native share sheet for table invites / flex posts. |
| `@capacitor/splash-screen` | Dark launch screen matching the app shell. |
| `@capacitor/status-bar` | Dark status bar over the glass app bar. |
| `@capacitor/ios` | The iOS platform project (`cap add ios` generates `ios/`). |

## Build (summary — details in `../docs/IOS.md`)

Prerequisites: a **Mac**, current **Xcode**, **Node.js**. Xcode runs only on
macOS; there is no Windows/Linux path to a signed iOS build.

```bash
cd capacitor
npm install
npx cap add ios      # generates ios/ (not committed pre-built)
npx cap sync ios     # copies www/ + config into the native project
npx cap open ios     # sign + run from Xcode
```

- **Free personal team** (your Apple ID in Xcode): run on your own
  iPhone/iPad, **7-day expiry**, no TestFlight, no push. Enough to play at
  your own table from a shell you built.
- **Paid Apple Developer Program** ($99 USD/year): TestFlight, APNs push,
  1-year provisioning. Enrollment is each builder's own decision — nothing
  in this repo enrolls, submits, or spends anything.

## Honest limits

- **WKWebView cannot load `.onion` addresses.** Native shell = HTTPS funnel
  or local/LAN table only. The picker says so and refuses onion URLs instead
  of failing silently. For onion play, use Tor Browser.
- **Identity is NIP-46 or guest** inside the shell. Safari signer extensions
  (NIP-07) do not run in native shells or Home Screen web apps.
- **App Store real-money distribution is gated** by Apple guideline 5.3.4
  (gambling licensing in every territory of use, geo-restriction,
  legal-entity submitter). Wrapping the live table in this shell does not
  escape that. See the play-only variant spec in `../docs/IOS.md`.
- **No certificates, provisioning profiles, API keys, or push credentials
  are ever committed.** `.gitignore` enforces it; the scrub audit checks it.
  Your signed build is yours alone.

## Licence

MIT, same as the rest of HGX Arcade.
