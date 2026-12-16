/**
 * HGX Arcade — Capacitor shell configuration (v13, open source).
 *
 * appId is a PLACEHOLDER: `engineering.hgx.arcade`.
 * Whoever signs a build must confirm/replace it with a bundle ID they
 * control before archiving (see ../docs/IOS.md). Changing it later means
 * a new app identity on device — decide before distributing anything.
 *
 * The shell bundles ONLY the dealer picker in www/. The game itself is
 * server-authoritative and runs on the dealer's laptop/node, so the
 * picker navigates the WKWebView to the chosen table (Genesis by
 * default, or a custom funnel/local URL). There is deliberately no
 * `server.url` here: the picker is the entry point, and no single
 * dealer's table is baked into the binary.
 *
 * Honest limits (see ../docs/IOS.md):
 *  - WKWebView cannot load .onion addresses. Funnel/local HTTPS only.
 *  - Signing certificates, provisioning profiles, and API keys are
 *    NEVER committed to this repo. Each builder signs their own shell.
 */
const config = {
  appId: 'engineering.hgx.arcade', // PLACEHOLDER — confirm before signing
  appName: 'HGX Arcade',
  webDir: 'www',
  backgroundColor: '#0b0b0e',
  ios: {
    // Dealer tables are HTTPS (Funnel) or LAN during development.
    // Do not loosen this to allow arbitrary cleartext loads.
    contentInset: 'always',
    allowsLinkPreview: false,
    scrollEnabled: true,
  },
  plugins: {
    SplashScreen: {
      launchShowDuration: 600,
      backgroundColor: '#0b0b0e',
      showSpinner: false,
    },
    StatusBar: {
      style: 'DARK',
      backgroundColor: '#0b0b0e',
    },
    PushNotifications: {
      // APNs requires the paid Apple Developer Program + a push
      // entitlement on YOUR signing identity. Inert without them.
      presentationOptions: ['badge', 'sound', 'alert'],
    },
  },
};

export default config;
