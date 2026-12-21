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
      mirror both STATUS files identical + stale-working detection +
      auto-handshake plan (stops only at approval card / seeds /
      blocked-mainnet-funding). exit 0=SYNC, 3=NO-CHANGE, 5=WATCH,
      6=BLOCKED, 7=STALE,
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

SCHEMA = "seamless-pipeline/2"
# Checkpoint cadence contract: Qwen updates STATUS at least this often
# while working; older = STALE (the 2026-12-21 audit sat 12.5h).
STALE_WORKING_HOURS = 2.0
STALE_READY_HOURS = 12.0
REPO_COPY = os.path.join("21-sats-lightning-blackjack-main", "STATUS.json")
# The ONLY human gates. Everything else is Jarvis/Qwen automatic.
HUMAN_GATES = ("github approval card", "seeds/passwords at HgX keyboard",
               "blocked state / mainnet / funding decision")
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


def _parse_utc(value):
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _load_status(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh), None
    except (OSError, ValueError) as exc:
        return None, type(exc).__name__


def mirror_status(sandbox_dir, now=None):
    """Both STATUS files must exist and be identical; newest wins.

    Sandbox root is canonical, repo copy is its mirror. Divergence is
    the exact failure of 2026-12-20/21 (root idle, repo working), so it
    is reported, never silently resolved: the newer updated_utc is the
    effective state and the stale copy must be re-mirrored.
    """
    now = now or datetime.now(timezone.utc)
    root, root_err = _load_status(os.path.join(sandbox_dir, "STATUS.json"))
    copy, copy_err = _load_status(os.path.join(sandbox_dir, REPO_COPY))
    problems = []
    if root is None:
        problems.append("sandbox-root STATUS.json missing/unreadable")
    if copy is None:
        problems.append("repo-copy STATUS.json missing/unreadable")
    identical = root is not None and root == copy
    if root is not None and copy is not None and not identical:
        problems.append("STATUS mirror diverged: root != repo copy; "
                        "re-mirror newest to both files")
    def stamp(st):
        return _parse_utc((st or {}).get("updated_utc"))
    candidates = [(stamp(root), "sandbox-root", root),
                  (stamp(copy), "repo-copy", copy)]
    candidates = [c for c in candidates if c[0] is not None]
    newest = max(candidates, key=lambda c: c[0]) if candidates else None
    effective = newest[2] if newest else (root or copy or {})
    age = ((now - newest[0]).total_seconds() / 3600.0) if newest else None
    if age is not None and age < -5 / 60:
        problems.append("STATUS updated_utc is in the future; "
                        "clock or timestamp is dishonest")
    return {"checked": True, "identical": identical,
            "root_state": (root or {}).get("state"),
            "copy_state": (copy or {}).get("state"),
            "newest_source": newest[1] if newest else None,
            "effective_state": effective.get("state"),
            "effective_task": effective.get("task"),
            "age_hours": age, "problems": problems,
            "errors": [e for e in (root_err, copy_err) if e]}


def stale_verdict(mirror, stale_working_hours=STALE_WORKING_HOURS,
                  stale_ready_hours=STALE_READY_HOURS):
    """STALE when a checkpoint is overdue, whatever the state.

    working > stale_working_hours: Qwen owes a checkpoint (or died).
    ready_for_handover > stale_ready_hours: evidence may be stale.
    idle never goes stale: silence while idle is correct.
    """
    age, state = mirror.get("age_hours"), mirror.get("effective_state")
    if age is None or state in (None, "idle"):
        return False, []
    limit = {"working": stale_working_hours,
             "ready_for_handover": stale_ready_hours}.get(state)
    if limit is not None and age > limit:
        return True, [f"STATUS {state} checkpoint is {age:.1f}h old "
                      f"(limit {limit:g}h); Qwen must checkpoint both "
                      "STATUS files or Jarvis surfaces STALE, never "
                      "merges on stale evidence"]
    return False, []


def handshake_plan(decision, prs=(), mirror=None):
    """Automatic next steps; stops ONLY at HUMAN_GATES.

    prs: iterable of {number, checks: green|pending|failing,
    mergeable: bool|None}. Pure function: the poll executes the plan,
    this tool never merges anything itself.
    """
    steps, human = [], []
    mirror = mirror or {}
    if mirror.get("problems"):
        steps.append("auto: re-mirror newest STATUS to BOTH files "
                     "(sandbox root + repo copy identical)")
    for pr in prs:
        n = pr.get("number")
        if pr.get("mergeable") is False:
            steps.append(f"auto: PR #{n} conflicting -> reconcile onto "
                         "current main, close superseded, never force")
        elif pr.get("checks") == "green":
            steps.append(f"auto: PR #{n} green+clean -> merge, then "
                         "publish checklist (Discussions/Wiki/board/"
                         "Pages/Genesis), report proof+gaps")
            human.append(f"PR #{n} merge: github approval card")
        elif pr.get("checks") == "failing":
            steps.append(f"auto: PR #{n} checks failing -> fix on "
                         "branch, re-run, never merge red")
        else:
            steps.append(f"auto: PR #{n} checks pending -> wait for "
                         "next poll, silent")
    if decision == "SYNC" and not prs:
        steps.append("auto: ready+changed, no PR yet -> verify diff vs "
                     "main, tests, secret scan, branch+PR")
        human.append("new PR merge: github approval card")
    elif decision == "STALE":
        steps.append("auto: surface STALE once with age; Qwen "
                     "checkpoints both STATUS files; no merge")
    elif decision == "BLOCKED":
        human.append("blocked state / mainnet / funding decision")
        steps.append("stop: surface blocker verbatim, work around "
                     "nothing")
    elif decision in ("NO-CHANGE", "WATCH") and not prs:
        steps.append("silent: next 15-minute poll")
    return {"steps": steps, "human_gates": sorted(set(human)),
            "only_human_gates": list(HUMAN_GATES)}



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
        return ["surface STALE once with checkpoint age; Qwen "
                "checkpoints BOTH STATUS files identical; merge "
                "nothing on stale evidence; no HgX relay needed"]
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
                 section=None, genesis_gui=None, scan_paths=(),
                 prs=(), now=None,
                 stale_working_hours=STALE_WORKING_HOURS):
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
    mirror = (mirror_status(sandbox_dir, now=now) if sandbox_dir
              else {"checked": False, "identical": None, "problems": []})
    stale, stale_reasons = stale_verdict(mirror, stale_working_hours)
    decision = "BLOCKED" if hits else laptop["decision"]
    if stale and decision in ("WATCH", "SYNC", "NO-CHANGE"):
        # A stale working/ready checkpoint outranks silence: surface
        # once, merge nothing. (Idle never reaches here.)
        if mirror.get("effective_state") != "idle":
            decision = "STALE"
            laptop = dict(laptop, reasons=list(laptop.get("reasons", []))
                          + stale_reasons)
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
        "mirror": mirror,
        "stale": stale,
        "handshake_plan": handshake_plan(decision, prs, mirror),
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
    c.add_argument("--prs-json", help="JSON list of {number,checks,"
                   "mergeable} open PRs for the auto-handshake plan")
    c.add_argument("--stale-working-hours", type=float,
                   default=STALE_WORKING_HOURS)
    c.add_argument("--json", action="store_true")
    k = sub.add_parser("checklist")
    k.add_argument("--pr", required=True)
    k.add_argument("--title", required=True)
    k.add_argument("--section", required=True)
    k.add_argument("--summary", default="")
    m = sub.add_parser("mirror")
    m.add_argument("--sandbox", required=True)
    m.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    if args.cmd == "mirror":
        mirror = mirror_status(args.sandbox)
        stale, reasons = stale_verdict(mirror)
        out = dict(mirror, stale=stale, stale_reasons=reasons)
        print(json.dumps(out, indent=1) if args.json else
              f"identical={mirror['identical']} "
              f"state={mirror['effective_state']} "
              f"age_h={mirror['age_hours']} stale={stale}")
        for prob in mirror["problems"] + reasons:
            print(f"  - {prob}")
        return 7 if stale else (2 if mirror["problems"] else 0)
    if args.cmd == "checklist":
        print(publish_checklist(args.pr, args.title, args.section,
                                args.summary), end="")
        return 0
    last = None
    if args.last and os.path.isfile(args.last):
        with open(args.last, encoding="utf-8") as fh:
            last = json.load(fh)
    prs = []
    if args.prs_json and os.path.isfile(args.prs_json):
        with open(args.prs_json, encoding="utf-8") as fh:
            prs = json.load(fh)
    report = build_report(args.repo, args.sandbox, last, args.section,
                          args.genesis_gui, args.scan, prs=prs,
                          stale_working_hours=args.stale_working_hours)
    if args.json:
        print(json.dumps(report, indent=1))
    else:
        print(f"decision: {report['decision']}")
        for a in report["next_actions"]:
            print(f"  - {a}")
        for step in report["handshake_plan"]["steps"]:
            print(f"  plan: {step}")
        for gate in report["handshake_plan"]["human_gates"]:
            print(f"  HUMAN GATE: {gate}")
        if not report["website"]["ok"]:
            print("website: " + "; ".join(report["website"]["problems"]))
    if report["secret_scan"]["hit_count"] or not report["website"]["ok"]:
        return 2
    return EXIT.get(report["decision"], 2)


if __name__ == "__main__":
    raise SystemExit(main())
