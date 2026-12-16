# Transparency — standing principles

1. **Bitcoin only.** Every amount in the game, API, docs and website is
   denominated in satoshis. No fiat, no conversions, no other coins.
   Settlement rails are Lightning, Cashu ecash and Fedimint ecash — all
   Bitcoin.
2. **Always open source.** MIT licensed, public from day one, zero
   dependencies, pure Python standard library. Anyone can read every line,
   run their own table, fork it, and verify the odds in the code.
3. **Every version accessible.** Each release stays on GitHub forever by
   commit and zip archive — see [VERSIONS.md](VERSIONS.md). History is
   append-only; nothing is force-pushed away.
4. **Provably fair.** The shoe seed is SHA-256 committed before dealing
   and revealed at reshuffle. Anyone can replay the shuffle.
5. **Honest custody.** Ecash is bearer at the deposit/withdraw edges;
   between them the balance is a table-ledger claim, and the docs say so.
   Real sats need the operator's Lightning liquidity — stated plainly,
   never hidden.
6. **No personal data.** The repo and website carry only the public
   release identity. Scrub-audited before every push: full-history scans
   for names, locations, keys and secrets.
7. **Tests in the open.** The full test suite ships in the repo and runs
   from a fresh clone. Claims in the README are backed by tests.

@basementjarvisu · basementjarvisunleashed@gmail.com
