#!/usr/bin/env python3
"""Seamless pipeline: laptop -> GitHub -> website -> Genesis, one check.

Design: docs/SEAMLESS-PIPELINE.md. This tool is the single entry point
Jarvis (and the 15-minute poll) runs for every local-Qwen update, so no
step depends on memory or on HgX relaying screenshots:

  laptop    STATUS.json + hash manifest -> one decision
            (NO-CHANGE / WATCH / SYNC / BLOCKED / STALE, via
            tools/unsloth_status.py - reused, never reimplemented)
  github    branch + PR + checks gate; if main moved under the branch
            (the PR #90/#93 dirty-merge lesson), reconcile onto current
            main instead of force-pushing or merging stale evidence
  website   Pages section anchor + only-way law + footer present in
            website/index.html before anyone claims "published"
  genesis   deployed gui.html hash == repo gui.html hash (CRLF-normalized)
  publish   Discussions / Wiki / board / Pages checklist, generated
            from the same facts, never hand-copied

Safety rules baked in:
- Read-only and offline by default: no network, no writes, no merges.
  It reports the next action; the handshake still does the work and
  automation never merges unattended (approval card is HgX's).
- Hash beats mtime and prose, same as the handshake.
- Secret scan is narrow and fail-closed: private-key headers, nsec,
  xprv/tprv, and seed/macaroon assignments refuse the pipeline.
- Real-sats law is checked as text on the website surface; this tool
  never touches money paths, seeds, passwords, or mainnet.

Usage:
  seamless_pipeline.py check --repo <repo-dir> [--sandbox <fetched-dir>]
      [--last <last-profile.json>] [--section <pages-anchor>]
      [--genesis-gui <deployed-gui.html>] [--json]
      exit 0=SYNC ready, 3=NO-CHANGE, 5=WATCH, 6=BLOCKED, 7=STALE,
      2=error / failed surface check
  seamless_pipeline.py checklist --pr <N> --title <text>
      --section <pages-anchor> [--summary <text>]
      Print the Discussions/Wiki/board/Pages publish checklist (markdown).

Stdlib only. Output carries paths/hashes/state only, never file content.
"""
import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gui_handover_manifest as manifest_mod  # noqa: E402
import unsloth_status  # noqa: E402

SCHEMA = "seamless-pipeline/1"
EXIT = dict(unsloth_status.EXIT)  # SYNC 0 NO-CHANGE 3 WATCH 5 BLOCKED 6 STALE 7
ONLY_WAY = "only way real sats run"
FOOTER = "@basementjarvisu"
SECRET_PATTERNS = (
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\bnsec1[0-9a-z]{20,}"),
    re.compile(r"\b[xt]prv[0-9A-Za-z]{20,}"),
    re.compile(r"(?i)\b(seed|mnemonic|macaroon|password)\s*[:=]\s*\S+"),
)
# Docs legitimately say "seed/password typed by operator" - only an
# assignment with a value trips the scan, and placeholders are exempt.
PLACEHOLDERS = ("<", "operator", "typed", "never", "only", "prompt",
                "example", "redacted", "none", "n/a")


def secret_scan(paths):
    """Narrow fail-closed scan; returns list of 'path: pattern' hits."""
    hits = []
    for path in paths:
        try:
            with open(path, encoding="utf-8", errors="ignore") as fh:
                text = fh.read()
        except OSError:
            continue
        for pat in SECRET_PATTERNS:
            for m in pat.finditer(text):
                tail = m.group(0).lower()
                if any(p in tail for p in PLACEHOLDERS):
                    continue
                # Path only: never log matched content or pattern
                # (CodeQL clear-text logging, PR #98).
                if path not in hits:
                    hits.append(path)
    return hits


def check_website(repo_dir, section):
    """Pages surface: anchor, only-way law, footer. Pure file check."""
    path = os.path.join(repo_dir, "website", "index.html")
    problems = []
    try:
        with open(path, encoding="utf-8") as fh:
            html = fh.read()
    except OSError as exc:
        return {"path": "website/index.html", "ok": False,
                "problems": [f"unreadable: {exc}"]}
    if section and f'id="{section}"' not in html:
        problems.append(f"missing Pages section anchor #{section}")
    if ONLY_WAY not in html.lower():
        problems.append("only-way real-sats law missing from website")
    if FOOTER not in html:
        problems.append("footer handle missing from website")
    return {"path": "website/index.html", "section": section,
            "ok": not problems, "problems": problems}


def check_genesis(repo_dir, genesis_gui):
    """Deployed gui hash vs repo gui hash (CRLF-normalized)."""
    if not genesis_gui:
        return {"checked": False, "ok": None,
                "note": "no deployed gui supplied; deploy + hash-verify "
                        "is a publish step, not assumed"}
    def digest(p):
        with open(p, "rb") as fh:
            return hashlib.sha256(
                manifest_mod.normalized(fh.read())).hexdigest()
    try:
        repo_sha = digest(os.path.join(repo_dir, "gui.html"))
        gen_sha = digest(genesis_gui)
    except OSError as exc:
        return {"checked": True, "ok": False, "problems": [str(exc)]}
    return {"checked": True, "ok": repo_sha == gen_sha,
            "repo_gui_sha256_normalized": repo_sha,
            "genesis_gui_sha256_normalized": gen_sha,
            "problems": [] if repo_sha == gen_sha else
            ["Genesis gui differs from repo gui; redeploy + re-verify"]}


def next_actions(decision, website, genesis, secret_hits):
    """Ordered next steps; the poll/human executes, tool never acts."""
    if secret_hits:
        return ["STOP: secret-looking content found in "
                f"{len(secret_hits)} file(s); remove + rotate before "
                "any push (count in report, content never logged)"]
    if decision == "NO-CHANGE":
        return ["silent: nothing changed vs last synced / main"]
    if decision == "WATCH":
        return ["record profile; do not merge half-written work",
                "re-check on next 15-minute poll"]
    if decision == "BLOCKED":
        return ["surface blocker to HgX verbatim; do not work around "
                "seeds/passwords/mainnet gates"]
    if decision == "STALE":
        return ["re-fetch STATUS.json; verify with HgX before trusting "
                "a stale ready_for_handover"]
    # SYNC
    actions = [
        "verify diff vs current main; if main moved, reconcile branch "
        "onto current main (never force-push, never merge stale)",
        "run full test suite; secret-scan changed files",
        "branch + PR; merge only when all checks green (approval card)",
        "publish in-repo: CHANGELOG, DISCUSSIONS seed, README ship "
        "chain, docs index, website section",
        "publish surfaces: Discussions announcement, Wiki Home, board "
        "Done, Pages anchor verified live",
        "deploy Genesis gui.html with backup; hash-verify deployed file",
        "report proof + honest gaps; update last-synced profile",
    ]
    if not website["ok"]:
        actions.insert(3, "fix website surface first: "
                       + "; ".join(website["problems"]))
    if genesis.get("checked") and not genesis["ok"]:
        actions.append("Genesis hash mismatch: redeploy before claiming "
                       "live")
    return actions


def build_report(repo_dir, sandbox_dir=None, last_profile=None,
                 section=None, genesis_gui=None, scan_paths=()):
    website = check_website(repo_dir, section)
    genesis = check_genesis(repo_dir, genesis_gui)
    hits = secret_scan(scan_paths)
    laptop = {"checked": False, "decision": "WATCH",
              "reasons": ["no sandbox fetch supplied; poll fetches "
                          "STATUS.json read-only first"]}
    if sandbox_dir:
        profile = unsloth_status.build_profile(
            sandbox_dir, last_profile=last_profile,
            main_gui_path=os.path.join(repo_dir, "gui.html"))
        decision, reasons = unsloth_status.decide(profile, last_profile)
        laptop = {"checked": True, "decision": decision,
                  "reasons": reasons, "state": profile["state"],
                  "task": profile.get("task"),
                  "manifest_hash": profile["manifest"]["manifest_hash"],
                  "gui_changed_vs_main":
                      profile.get("gui_changed_vs_main")}
    decision = "BLOCKED" if hits else laptop["decision"]
    return {
        "schema": SCHEMA,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "decision": decision,
        "laptop": laptop,
        "github": {"gate": "branch + PR + all checks green; reconcile "
                           "onto current main if it moved; automation "
                           "never merges unattended"},
        "website": website,
        "genesis": genesis,
        # Count only: hit paths are tainted by the secret match
        # and must never reach a log/print sink (CodeQL, PR #98).
        "secret_scan": {"checked_files": len(scan_paths),
                        "hit_count": len(hits)},
        "next_actions": next_actions(decision, website, genesis, hits),
        "real_sats": "LOCKED: only way is dealer Bitcoin node (Core RPC "
                     "verified) + LND (direct REST verified) locally; "
                     "exits never gated",
    }


def publish_checklist(pr, title, section, summary=""):
    """One generated checklist for every surface; no hand-copying."""
    lines = [
        f"## Publish checklist — PR #{pr}: {title}",
        "",
        f"- [ ] PR #{pr} checks all green, merged, main head verified",
        "- [ ] In-repo: CHANGELOG + DISCUSSIONS seed + README ship "
        "chain + docs index",
        f"- [ ] Website: section #{section} in website/index.html, "
        "Pages anchor verified live after deploy",
        "- [ ] Discussions: Announcement from the DISCUSSIONS.md seed",
        "- [ ] Wiki: Home section appended, revision count noted",
        "- [ ] Board: PR to Done, description + status update",
        "- [ ] Genesis: gui.html deployed with backup, hash verified, "
        "health/funnel checked (stack down = say so plainly)",
        "- [ ] Report: proof + honest gaps; real sats LOCKED, "
        "only-way node+LND, exits never gated",
    ]
    if summary:
        lines += ["", summary]
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--repo", default=".")
    c.add_argument("--sandbox")
    c.add_argument("--last")
    c.add_argument("--section")
    c.add_argument("--genesis-gui")
    c.add_argument("--scan", nargs="*", default=[])
    c.add_argument("--json", action="store_true")
    k = sub.add_parser("checklist")
    k.add_argument("--pr", required=True)
    k.add_argument("--title", required=True)
    k.add_argument("--section", required=True)
    k.add_argument("--summary", default="")
    args = ap.parse_args(argv)
    if args.cmd == "checklist":
        print(publish_checklist(args.pr, args.title, args.section,
                                args.summary), end="")
        return 0
    last = None
    if args.last and os.path.isfile(args.last):
        with open(args.last, encoding="utf-8") as fh:
            last = json.load(fh)
    report = build_report(args.repo, args.sandbox, last, args.section,
                          args.genesis_gui, args.scan)
    if args.json:
        print(json.dumps(report, indent=1))
    else:
        print(f"decision: {report['decision']}")
        for a in report["next_actions"]:
            print(f"  - {a}")
        if not report["website"]["ok"]:
            print("website: " + "; ".join(report["website"]["problems"]))
    if report["secret_scan"]["hit_count"] or not report["website"]["ok"]:
        return 2
    return EXIT.get(report["decision"], 2)


if __name__ == "__main__":
    raise SystemExit(main())
