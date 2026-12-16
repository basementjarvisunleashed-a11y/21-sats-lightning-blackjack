# Deploying your private table online

Three ways to run a private game for your people, easiest first.

## 1. Same machine / LAN (no internet exposure)

```bash
docker compose up -d --build
# http://localhost:2121
```

The compose file publishes on `127.0.0.1` only. To share on your LAN,
change the port mapping to `"2121:2121"` and set an access code:

```bash
TABLE_ACCESS_CODE=blueberry21 docker compose up -d --build
```

## 2. VPS + domain + TLS (recommended for online games)

On any small VPS with Docker:

```bash
git clone https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack.git
cd 21-sats-lightning-blackjack
cp .env.example .env   # set TABLE_ACCESS_CODE, NOSTR_RELAYS, LNBITS_URL
docker compose up -d --build
```

Put [Caddy](https://caddyserver.com) in front for automatic HTTPS —
see [`deploy/Caddyfile.example`](../deploy/Caddyfile.example). Point your
domain's DNS at the VPS, and your table is at `https://blackjack.example.com`.
Share the link + access code with your players. NIP-07 login works over
HTTPS; real-sats settlement works if your LNbits/node is reachable from the
VPS (run LNbits on the same box, or connect over Tailscale/WireGuard —
never expose LNbits admin keys to the internet).

## 3. Tor onion service (no domain, no clearnet)

Run the table locally and publish it as an onion service:

```
# torrc
HiddenServiceDir /var/lib/tor/blackjack/
HiddenServicePort 80 127.0.0.1:2121
```

Share the `.onion` address + access code. Players open it in Tor Browser.
Note: NIP-07 extensions may not be available in Tor Browser — guests can
still play, and Lightning invoices settle the same.

## Operator checklist

- [ ] `TABLE_ACCESS_CODE` set to something long and unguessable
- [ ] TLS in front (Caddy) or Tor onion — never plain HTTP online
- [ ] `config/cashier.json` present only if running real sats, permissions
      restricted, never committed
- [ ] Cashier wallet funded with only the table's working float
- [ ] `data/` backed up (ledger DB + table Nostr key)
- [ ] `NOSTR_RELAYS` set if you want results published
- [ ] You have checked the rules that apply to you for real-sats games

@basementjarvisu · basementjarvisunleashed@gmail.com
