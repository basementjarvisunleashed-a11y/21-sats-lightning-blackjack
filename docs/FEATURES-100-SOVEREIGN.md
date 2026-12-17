# 100 Self-Sovereign Features — 21 Sats / HGX Arcade

Thesis: **Self-sovereign degeneracy. Self-sovereign betting. Self-sovereign gambling.**
Main reason this exists: incentivize everyone to run their own Bitcoin node + LND + Nostr.

Honest count: **79 live / 21 roadmap** of 100. Live = code or shipped platform capability exists today. Roadmap = designed/documented, NOT live, never claimed live.

API: `GET /api/sovereign` (filter `?category=&status=`), `/ladder /score /privacy /timelock /channel-plan /fees /clock /address /invoice /checklist /manifest`.


## node

- [x] **sov01_own_core** Run your own Bitcoin Core, verified by node-check — `live` — /api/dealer/node-check
- [x] **sov02_own_mempool** Own mempool explorer + fee estimates — `live` — /api/fees + lobby
- [x] **sov03_block_named_games** Games named by your node's block height — `live` — health game slug
- [x] **sov04_tor_first** Tor-first networking, onion table address — `live` — Genesis onion
- [x] **sov05_node_health_score** Node health/uptime quality score — `live` — /api/audit
- [x] **sov06_halving_clock** Halving + supply clock from block height — `live` — /api/sovereign/clock
- [x] **sov07_fee_budget_planner** Fee budget planner (sat/vB scenarios) — `live` — /api/sovereign/fees
- [ ] **sov08_pruned_node_guide** Pruned-node self-host guide — `roadmap` — docs/SELF-HOST.md
- [ ] **sov09_satellite_backup** Blockstream Satellite / radio backup path — `roadmap` — docs/FUTURE-PROOF.md
- [ ] **sov10_mesh_transport** Mesh/offline transport for tables — `roadmap` — docs/FUTURE-PROOF.md

## lightning

- [x] **sov11_own_lnd** Own LND gates real sats (server-side lock) — `live` — ALLOW_REAL_SATS + node-check
- [x] **sov12_channel_planner** Channel planner: reserve+minimum+fee maths — `live` — /api/sovereign/channel-plan
- [x] **sov13_watchtower** Watchtower client/server guidance — `live` — docs/SELF-HOST.md
- [x] **sov14_btcpay_own** Own BTCPay Server merchant rail, watch-only — `live` — docs/SELF-HOST.md
- [x] **sov15_lnbits_cashier** Self-hosted LNbits cashier wallet — `live` — cashier config
- [ ] **sov16_hold_invoice_escrow** Hold-invoice bet escrow with expiry refund — `roadmap` — docs/TIMELOCKS.md
- [x] **sov17_inbound_liquidity** Inbound liquidity planner (loop/pool/peer) — `live` — /api/sovereign/channel-plan
- [x] **sov18_channel_backup** Static channel backup (SCB) checklist — `live` — /api/sovereign/checklist
- [x] **sov17_bolt11_parse** BOLT11 invoice amount/network parser — `live` — /api/sovereign/invoice
- [ ] **sov20_bolt12_offers** BOLT12 offers for table deposits — `roadmap` — docs/FUTURE-PROOF.md

## custody

- [x] **sov21_seed_never_asked** Seed never asked, never recorded - policy in code/docs — `live` — README + runbook
- [x] **sov22_watch_only_xpub** Watch-only xpub accounting, no spending keys online — `live` — BTCPay setup
- [ ] **sov23_multisig_treasury** 2-of-3 multisig donation treasury design — `roadmap` — docs/DONATIONS.md
- [x] **sov24_timelock_vault** Timelock vault (CLTV/CSV) design + calculator — `live` — /api/sovereign/timelock
- [ ] **sov25_inheritance_plan** Inheritance timelock plan template — `roadmap` — docs/TIMELOCKS.md
- [x] **sov26_address_type_check** Address type + network checker — `live` — /api/sovereign/address
- [ ] **sov27_psbt_flow** PSBT cold-signing flow for treasury — `roadmap` — docs/FUTURE-PROOF.md
- [ ] **sov28_hardware_signer** Hardware signer support (Coldcard/Jade) — `roadmap` — docs/FUTURE-PROOF.md
- [x] **sov29_backup_checklist** Backup checklist: seed/SCB/config/proof — `live` — /api/sovereign/checklist
- [x] **sov30_key_rotation** Key rotation runbook (proven 2026-12-16) — `live` — docs/SECURITY-INCIDENT-2026-12-16.md

## nostr

- [x] **sov31_nip07_login** NIP-07 signer login, keys stay in extension — `live` — lobby identity
- [x] **sov32_nip46_bunker** NIP-46 bunker remote signer (mobile) — `live` — /api/nostr/login/nip46
- [x] **sov33_guest_to_npub** Guest to npub migration, record carried — `live` — table identity
- [x] **sov34_signed_standings** Signed standings/proof events on relays — `live` — /api/nostr/standings/publish
- [x] **sov35_own_relay** Run your own strfry relay — `live` — docs/SELF-HOST.md
- [x] **sov36_nip58_badges** Portable NIP-58 badges, reputation you own — `live` — /api/nostr/badges
- [x] **sov37_dm_invites** Gift-wrapped DM table invites (NIP-17/59) — `live` — /api/nostr/dm-invite
- [x] **sov38_zaps** NIP-57 zaps, honest settlement gate — `live` — /api/nostr/zap
- [x] **sov39_nutzaps** NIP-61 nutzap Cashu tips — `live` — /api/nostr/nutzap
- [x] **sov40_nip05_identity** NIP-05 verified identity display — `live` — /api/nostr/profile

## proof

- [x] **sov41_committed_shoe** SHA-256 committed shoe, reveal after — `live` — /api/proof
- [x] **sov42_hash_chains** Hand + payment hash chains — `live` — /api/proof/verify-chain
- [x] **sov43_chain_verifier** Standalone hash-chain verifier API — `live` — /api/sovereign/verify-chain
- [x] **sov44_client_seed** Editable client seed entropy — `live` — /api/client-seed
- [x] **sov45_proof_bundle** Downloadable proof bundle — `live` — proof tab
- [x] **sov46_published_rtp** Published side-bet RTP/edge, computed — `live` — /api/odds
- [x] **sov47_open_source_audit** Open-source audit + quality score — `live` — /api/audit + docs/AUDIT.md
- [ ] **sov48_reproducible_builds** Reproducible release builds — `roadmap` — docs/PACKAGING.md
- [ ] **sov49_signed_releases** Signed releases + checksums — `roadmap` — release workflow
- [ ] **sov50_dlc_settlement** DLC-settled side bets — `roadmap` — docs/FUTURE-PROOF.md

## privacy

- [x] **sov51_no_kyc** No KYC, no account, guest play — `live` — lobby guest
- [x] **sov52_no_tracking** No third-party trackers/analytics — `live` — CSP + own assets
- [x] **sov53_onion_access** Onion access, IP hidden both ways — `live` — Genesis onion
- [x] **sov54_privacy_grade** Privacy grade calculator for operators — `live` — /api/sovereign/privacy
- [x] **sov55_cashu_ecash** Cashu ecash bearer tips/deposits — `live` — mint integration, liquidity-gated
- [x] **sov56_fedimint** Own Fedimint federation (guardians) — `live` — founding wizard + docs
- [ ] **sov57_coinjoin_guide** CoinJoin / payjoin deposit guidance — `roadmap` — docs/FUTURE-PROOF.md
- [ ] **sov58_silent_payments** Silent payments (BIP-352) donations — `roadmap` — docs/FUTURE-PROOF.md
- [x] **sov59_local_first_data** Local-first prefs/notes, export anytime — `live` — table tools + export
- [x] **sov60_data_export_delete** Export/delete your data — `live` — /api/export/*

## selfhost

- [x] **sov61_one_command_install** One-command install, play sats first — `live` — install.sh
- [x] **sov62_docker_image** Docker image + compose stack — `live` — GHCR + docker-compose.yml
- [x] **sov63_exe_zip_builds** EXE/ZIP/macOS/Linux/extension builds — `live` — GitHub Releases
- [x] **sov64_pwa_app** Installable PWA iPhone/iPad/Android — `live` — manifest + SW
- [x] **sov65_steam_deck** Steam Deck layout + Add-to-Steam — `live` — docs/PACKAGING.md
- [x] **sov66_controllers** Logitech/PS/Xbox/Switch/Deck controllers — `live` — gamepad mapping
- [x] **sov67_offline_play** Offline play page + service worker — `live` — /offline
- [x] **sov68_config_export** Config export, secrets redacted — `live` — /api/dealer/config
- [x] **sov69_backup_export** Database backup export (dealer) — `live` — /api/dealer/backup
- [x] **sov70_health_badge** Embeddable health badge SVG — `live` — /badge.svg

## community

- [x] **sov71_operator_score** Operator quality/health/uptime score — `live` — /api/audit
- [x] **sov72_registry_ranking** Lobby registry ranked by score — `live` — lobby registry
- [x] **sov73_sovereignty_ladder** Sovereignty ladder Guest to Builder — `live` — /api/sovereign/ladder
- [x] **sov74_sovereignty_score** Personal sovereignty score calculator — `live` — /api/sovereign/score
- [x] **sov75_bug_bounty** Bug bounty in sats, safe harbour — `live` — docs/BUG-BOUNTY.md
- [x] **sov76_donations_dev** Donations to development only, public log — `live` — docs/DONATIONS.md
- [x] **sov77_code_of_conduct** Safe-conduct code for tables/chat — `live` — CODE_OF_CONDUCT.md
- [x] **sov78_safe_growth** Safe community growth rules — `live` — docs/COMMUNITY.md
- [x] **sov79_contributor_recognition** Contributor/sponsor recognition, opt-in — `live` — docs/SOCIAL-CAPITAL.md
- [x] **sov80_federated_lobbies** Federated lobbies, any table a registry — `live` — registry announce/discover

## safety

- [x] **sov81_limits** Deposit/loss/wager limits — `live` — /api/responsible/*
- [x] **sov82_self_exclusion** Time-out + self-exclusion, exits never blocked — `live` — /api/responsible/timeout
- [x] **sov83_reality_check** Reality check + session timer — `live` — /api/responsible
- [x] **sov84_help_lines** Gambling help lines in-game (Ontario/988) — `live` — docs/RESPONSIBLE-PLAY.md + lobby
- [x] **sov85_real_sats_gate** Real sats server-side gate until proof cycle — `live` — ALLOW_REAL_SATS=0
- [x] **sov86_bet_caps** Bet/deposit/withdraw caps — `live` — table config
- [x] **sov87_bet_timer** Bet timer, honest auto-decision — `live` — table timer
- [x] **sov88_anti_collusion** Anti-collusion conduct + audit log — `live` — /api/dealer/audit
- [x] **sov89_rate_limits** Rate limits + security headers — `live` — API responses
- [ ] **sov90_secret_scanning** CI secret scanning (gitleaks) — `roadmap` — workflow pending auth push

## future

- [x] **sov91_quantum_roadmap** Quantum roadmap, honest not-proof claims — `live` — docs/QUANTUM.md
- [x] **sov92_address_hygiene** Address hygiene / no-reuse guidance — `live` — /api/sovereign/address
- [ ] **sov93_miniscript** Miniscript policy templates — `roadmap` — docs/FUTURE-PROOF.md
- [ ] **sov94_ark** Ark off-chain table balances — `roadmap` — docs/FUTURE-PROOF.md
- [ ] **sov95_taproot_assets** Taproot Assets prize tokens — `roadmap` — docs/FUTURE-PROOF.md
- [ ] **sov96_rgb** RGB client-side validation prizes — `roadmap` — docs/FUTURE-PROOF.md
- [ ] **sov97_bitvm** BitVM dispute resolution research — `roadmap` — docs/FUTURE-PROOF.md
- [ ] **sov98_covenants_watch** Covenants (CTV/APO) watch + design — `roadmap` — docs/TIMELOCKS.md
- [x] **sov99_export_manifest** Signed export manifest hashing — `live` — /api/sovereign/manifest
- [x] **sov100_thesis_manifesto** Thesis manifesto: incentivize node+LND+Nostr — `live` — README hero
