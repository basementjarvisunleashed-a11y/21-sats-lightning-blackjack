# GitHub checklist - every tab filled / accounted

![banner](../assets/banner.svg)

Verified 2026-12-17 for v18.0.0 -> v18.1. Rule: **no blank tab, no blank section**. If a surface is intentionally empty/off, this file says why.

Repo: https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack
Play: https://basementjarvisunleashed-a11y.github.io/21-sats-lightning-blackjack/
Wiki: https://github.com/basementjarvisunleashed-a11y/21-sats-lightning-blackjack/wiki

## Code
- [x] README banner art + Wiki links at top; badges, quickstart, architecture, registry
- [x] Original SVG art: `assets/banner.svg`, `assets/social-preview.svg`, `assets/README.md` (blue felt / gold / blueberry / arc; no screenshots, no copied art)
- [x] docs/ deep reference + this checklist; LICENSE (MIT), CONTRIBUTING, CODE_OF_CONDUCT, SUPPORT, SECURITY, DISCUSSIONS.md
- [x] .github: ISSUE_TEMPLATE (bug, feature, counting_audit, documentation, config - no blank issues), pull_request_template, CODEOWNERS, dependabot.yml, muse-instructions.md, workflows

## Issues
- [x] Templates + contact links (Discussions/Wiki/Security/Responsible Play/Pages)
- [x] Labels: 22 (10 default + counting-engine, heatmap, sovereign, bitcoin-only, rail-side, lightning, nostr, self-host, responsible-play, security, provably-fair, roadmap)
- [x] Milestones: v18.1 Polish/Audit/Presentation (2027-01-31), v19 Rail-Side, v20 Sovereign Operator, Backlog-330
- [x] Seed issues #11-#15, assigned, labelled, milestone-assigned; #11 pinned

## Pull requests
- [x] PR template present; CODEOWNERS review paths; auto-merge, suggest-update, delete-head-branch enabled
- [x] Dependabot PRs opened after enabling (review/merge in PR tab - do not leave stale)
- [ ] Branch ruleset 'Protect main - no deletion, no force push' drafted (Active, default branch) but NOT created: GitHub sudo Confirm access (phone/email code) blocked it 2026-12-17; owner to confirm access in Settings > Rules and click Create

## Agents
- [x] Copilot coding agent configured: approval required for first-time contributors, automations on, validation tools on, automation scope restricted to its resource
- [x] .github/muse-instructions.md (real-sats gated, honest roadmap, no secrets, no blanks)

## Discussions
- [x] Categories + pinned posts; announcement #22 pinned (Wiki/art/board) with banner
- [x] Design debated in public; Wiki/docs/discussions cross-linked

## Actions
- [x] Workflows: CI, Docker image, GitHub Pages (static play page); CodeQL default setup enabled
- [ ] Verify latest runs green after every presentation commit (Pages deploy for index.html meta)

## Projects
- [x] Public board: 21 Sats - Roadmap & Release Board (Todo/In Progress/Done, README, short description, On track status update)
- [x] Seed issues on board via automation; set Status=Todo (board columns can lag - refresh)

## Wiki
- [x] Enabled; 14 pages: Home, Getting Started, Why Self Sovereign (Onramp custody: Cubellis, The Repricing, Dec 2026), Counting Prediction Engine, Heatmap, Sovereign 100, Bitcoin Only 100, Rail Side, Self Host Node LND Nostr, Real Sats Runbook, Releases, FAQ, Responsible Play, Contributing
- [x] Custom _Sidebar + _Footer; banner on Home; README/docs/discussions/Pages linked on every page

## Security and quality
- [x] SECURITY.md policy; private vulnerability reporting ENABLED
- [x] Dependency graph, Dependabot alerts + malware + security updates + grouped updates ENABLED; dependabot.yml weekly (actions, docker)
- [x] Secret scanning + push protection on; CodeQL default setup ENABLED; Copilot Autofix on
- [x] CodeQL Issue #40 triaged 2026-12-18: 9 alerts, SSRF guard + log redaction + exact-host tests, 1 documented false positive (docs/CODEQL-AUDIT-40.md); never post vulns/secrets publicly

## Insights
- [x] Pulse/contributors/traffic are GitHub-generated (nothing to author); community standards files present (README, CoC, Contributing, License, Security, Support, templates)
- [ ] Check Community Standards + Traffic after v18.1; record deltas here

## Settings
- [x] Features: Issues, Projects, Wiki, Discussions, Sponsorships UI on; description/website/topics set; Pages live (Actions, HTTPS enforced)
- [x] PR settings above; commit sign-off/LFS archives/push limit intentionally off (no LFS, solo flow)
- [ ] Social preview: export `assets/social-preview.svg` to PNG 1280x640 and upload in Settings > Social preview (GitHub requires raster upload; SVG source is committed)

## Update 2026-12-17 (supersedes unchecked items above)

- [x] Social preview: PNG (1280x640) uploaded in Settings > Social preview and verified displayed there; Pages-hosted copy `website/21-sats-social-preview.png` verified live.
- [x] Website `og:image`/`twitter:image`: Pages PNG, `summary_large_image`, type/width/height; root `index.html` aligned to same PNG; Pages site loads.


## Update 2026-12-18 — v19 every-menu audit

- [x] CI: `ci.yml` health 18→19 + `spectator19.py` compile (commit `f91e593`); PR #38 merged (`1a100ce`), 14/14 checks, issue #13 closed
- [x] About: juicier graphical v19 description, 20 topics, Pages website, Releases/Packages/Deployments on home page
- [x] README: graphical badge nav (Play/Spectator Wiki/Discussions/Board/Wiki/CI), v19 status, HGX Arcade/Engineering structure
- [x] Discussions: #39 v19 announcement pinned (global + Announcements), labels, final verification comment
- [x] Wiki: 16 pages incl. Spectator Rail; Home/Sidebar/Footer v19
- [x] Board: project 2 README/description/status update; #38/#13 Done, #14/#40 Todo
- [x] Pages: V19.0 hero, Spectator/Wiki/Discussions/Board nav, 340 registry, docs cards, HGX footer, offline table verified
- [x] Release: v19.0.0-beta prerelease (v18.0.0 latest final); package published
- [x] Profile: HGX Engineering divisions (Arcade/Jarvis Estate separate/Academy/Research), profile README + Mermaid, pinned separate, star lists separate
- [ ] Security: 9 pre-existing CodeQL alerts tracked in #40 — not dismissed; only way real sats run is dealer Bitcoin node (Core RPC verified) + LND (direct REST verified) locally - absolutely no exceptions
- [ ] Genesis live table: operator server must pull v19 (embedded table still v18/offline until then)
- [x] Discussions: pinned #22 updated with banner art; pinned #30 call for frontend contributors with social preview art.
- [x] README/Wiki menus: top menu, Project status menu, contributor call; Wiki Home/sidebar/footer + new Frontend Overhaul page (14 content pages).
- [x] Labels: 27 total, adding `frontend`, `backend`, `design-system`, `api-contract`; good-first issues #26-#29 labelled `frontend` + `good first issue` + `help wanted`.
- [x] Frontend overhaul readiness: [FRONTEND-OVERHAUL.md](FRONTEND-OVERHAUL.md) + CONTRIBUTING paths; recognition/bounty honesty (frontend issues no bounty promised; bug-bounty treasury not yet funded).
- [x] Backend Bitcoin roadmap continues: #14, #13; only way real sats run is dealer Bitcoin node (Core RPC verified) + LND (direct REST verified) locally - absolutely no exceptions.
- [x] Local stack / versions / platforms: [LOCAL-STACK.md](LOCAL-STACK.md); 7 tagged releases, 9 assets each (Windows/Apple macOS/Linux/extension/source), SHA-256 listed, binaries unsigned; v1-v9 and v11-v13 commit/zip only.
- [ ] Still open from above: branch ruleset creation (owner sudo confirmation), security items in #15, real-sats funding/proof cycle.
- [ ] Sponsorships: no sponsor info provided - intentionally unconfigured until owner supplies it
- [ ] Template repository: intentionally OFF (this is a product, not a template)
- [ ] Release immutability: intentionally OFF until v18.1 assets freeze, then re-evaluate

## Website (Pages)
- [x] Live lobby, HTTPS, og/twitter meta with social-preview art in index.html
- [ ] Verify Pages deploy picked up meta; check og card with a validator

## Releases
- [x] v18.0.0 latest; release notes in docs/; Wiki Releases page links tags/changelog/upgrade path

- [x] Frontend issues #26–#29 and presentation #11 fixed 2026-12-18; proof in [FRONTEND-FIXES-2026-12-18.md](FRONTEND-FIXES-2026-12-18.md).
