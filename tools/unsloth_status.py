#!/usr/bin/env python3
"""Unsloth 24/7 status profile: Jarvis fetches, decides, syncs.

Design: docs/UNSLOTH-STATUS-SYNC.md + docs/UNSLOTH-GUI-HANDSHAKE.md.

Unsloth Studio + the local LLM run 24/7 on the Acer and do the GUI work
locally. Jarvis does not guess what state that work is in: the local LLM
maintains one small JSON file, STATUS.json, in its sandbox root, and
Jarvis fetches it (read-only, tailnet SSH) together with a hash manifest
of the handover files. This tool turns that fetch into a *status profile*
and one decision:

  NO-CHANGE  manifest hash == last synced      -> silent, do nothing
  WATCH      work in progress / not ready yet  -> record, do not merge
  SYNC       ready_for_handover + hash changed -> run the handshake PR
  BLOCKED    local LLM reports a blocker       -> surface to HgX
  STALE      ready, but STATUS.json is old     -> verify before trusting

Safety rules baked in:
- Hash beats mtime and beats prose: SYNC also requires the normalized
  gui.html hash to differ from main (no regression merges).
- STATUS.json carries no secrets. Keys that look like credentials are
  rejected outright, so a status file can never smuggle a key into git.
- A profile is evidence, not authority: merging still goes through the
  handshake (verify non-negotiables, tests, PR, checks, approval card).
  Automation never merges unattended.

Usage:
  unsloth_status.py template
      Print the STATUS.json template the local LLM maintains.
  unsloth_status.py validate <STATUS.json>
      exit 0 = valid, exit 2 = invalid (reasons printed)
  unsloth_status.py profile <dir> [--last profile.json]
      [--main-gui gui.html] [--stale-hours 12] [--out profile.json]
      Build a status profile from a fetched sandbox directory.
  unsloth_status.py check <profile.json> [last-profile.json]
      Print the decision; exit 0=SYNC, 3=NO-CHANGE, 5=WATCH,
      6=BLOCKED, 7=STALE, 2=error.

Stdlib only. Profiles carry paths/hashes/state only, never file content.
"""
import hashlib
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gui_handover_manifest as manifest_mod  # noqa: E402

SCHEMA = "unsloth-status/1"
STATUS_SCHEMA = "unsloth-status-file/1"
STATES = ("idle", "working", "ready_for_handover", "blocked")
STATUS_NAMES = ("STATUS.json", "status.json", "UNSLOTH-STATUS.json")
SECRET_KEY_HINTS = ("token", "password", "passwd", "secret", "seed",
                    "macaroon", "xpub", "private", "api_key", "apikey",
                    "credential", "mnemonic")
# Exit codes are the contract a scheduler / cron wrapper branches on.
EXIT = {"SYNC": 0, "NO-CHANGE": 3, "WATCH": 5, "BLOCKED": 6, "STALE": 7}

TEMPLATE = {
    "schema": STATUS_SCHEMA,
    "project": "21 Sats (frontend)",
    "model": "Qwen4-35B-A3B-GGUF",
    "state": "working",
    "task": "one line: what this GUI pass is doing",
    "summary": "what changed so far, plain words",
    "next": "what happens next / what Jarvis should do on handover",
    "blocked_reason": "",
    "files": ["21-sats-lightning-blackjack-main/gui.html"],
    "updated_utc": "2026-01-01T00:00:00+00:00",
}


def _is_secret_key(key):
    k = str(key).lower()
    return any(h in k for h in SECRET_KEY_HINTS)


def validate_status(status):
    """Return a list of problems; empty means the status file is valid."""
    problems = []
    if not isinstance(status, dict):
        return ["status is not a JSON object"]
    for key in status:
        if _is_secret_key(key):
            problems.append(f"secret-looking key refused: {key}")
    if status.get("schema") not in (None, STATUS_SCHEMA):
        problems.append(f"bad schema: {status.get('schema')!r}")
    state = status.get("state")
    if state not in STATES:
        problems.append(f"state must be one of {STATES}, got {state!r}")
    if state == "blocked" and not str(status.get("blocked_reason", "")).strip():
        problems.append("blocked state requires blocked_reason")
    if state == "ready_for_handover" and not str(status.get("summary", "")).strip():
        problems.append("ready_for_handover requires a summary")
    updated = status.get("updated_utc")
    if updated:
        try:
            datetime.fromisoformat(str(updated).replace("Z", "+00:00"))
        except ValueError:
            problems.append(f"updated_utc is not ISO-8601: {updated!r}")
    files = status.get("files", [])
    if files is not None and not (
            isinstance(files, list)
            and all(isinstance(f, str) for f in files)):
        problems.append("files must be a list of relative path strings")
    return problems


def find_status(root):
    """Locate + load STATUS.json in a fetched sandbox root, if present."""
    for name in STATUS_NAMES:
        path = os.path.join(root, name)
        if os.path.isfile(path):
            try:
                with open(path, encoding="utf-8") as fh:
                    return name, json.load(fh), []
            except (OSError, ValueError) as exc:
                return name, None, [f"unreadable {name}: {exc}"]
    return None, None, []


def infer_state(status, manifest):
    """Explicit STATUS.json state wins; otherwise infer conservatively.

    No status file + handover files present = WATCH, never SYNC: without
    the local LLM saying "ready", Jarvis records and waits. That is the
    difference between a 24/7 worker and a half-written gui.html.
    """
    if status and status.get("state") in STATES:
        return status["state"], "STATUS.json"
    if manifest["files"]:
        return "working", "inferred: handover files present, no STATUS.json"
    return "idle", "inferred: no handover files"


def diff_manifests(new, last):
    """Per-file added/changed/removed between two manifests (or profiles)."""
    def by_path(m):
        if not m:
            return {}
        files = m.get("files") or m.get("manifest", {}).get("files", [])
        return {f["path"]: f["sha256_normalized"] for f in files}
    new_map, last_map = by_path(new), by_path(last)
    return {
        "added": sorted(p for p in new_map if p not in last_map),
        "changed": sorted(p for p in new_map
                           if p in last_map and new_map[p] != last_map[p]),
        "removed": sorted(p for p in last_map if p not in new_map),
    }


def decide(profile, last_profile):
    """One decision + reasons. Pure function of profile vs last synced."""
    reasons = []
    manifest = profile["manifest"]
    last_hash = (last_profile or {}).get("manifest", {}).get("manifest_hash")
    changed = last_hash != manifest["manifest_hash"] if last_hash \
        else bool(manifest["files"])
    if profile["status_problems"]:
        return "BLOCKED", ["STATUS.json invalid: "
                            + "; ".join(profile["status_problems"])]
    if profile["state"] == "blocked":
        return "BLOCKED", [profile.get("blocked_reason")
                            or "local LLM reports blocked"]
    if not changed:
        return "NO-CHANGE", ["manifest hash equals last synced"]
    reasons.append("manifest hash changed vs last synced")
    if profile["state"] != "ready_for_handover":
        reasons.append(f"state is {profile['state']}, not ready_for_handover")
        return "WATCH", reasons
    if profile.get("gui_changed_vs_main") is False:
        reasons.append("gui.html normalized hash equals main; "
                       "merging would regress or no-op")
        return "NO-CHANGE", reasons
    if profile.get("status_age_hours") is not None and \
            profile["status_age_hours"] > profile.get("stale_hours", 12):
        reasons.append(f"STATUS.json is {profile['status_age_hours']:.1f}h "
                       "old; verify with HgX / re-fetch before syncing")
        return "STALE", reasons
    reasons.append("ready_for_handover and gui differs from main")
    return "SYNC", reasons


def build_profile(root, last_profile=None, main_gui_path=None,
                  stale_hours=12, now=None):
    now = now or datetime.now(timezone.utc)
    manifest = manifest_mod.build_manifest(root)
    status_name, status, problems = find_status(root)
    if status is not None:
        problems = problems + validate_status(status)
    state, state_source = infer_state(status, manifest)
    gui_changed = None
    if main_gui_path and os.path.isfile(main_gui_path):
        with open(main_gui_path, "rb") as fh:
            main_sha = hashlib.sha256(
                manifest_mod.normalized(fh.read())).hexdigest()
        gui_changed = manifest_mod.gui_changed_vs_main(manifest, main_sha)
    age_hours = None
    if status and status.get("updated_utc"):
        try:
            updated = datetime.fromisoformat(
                str(status["updated_utc"]).replace("Z", "+00:00"))
            if updated.tzinfo is None:
                updated = updated.replace(tzinfo=timezone.utc)
            age_hours = (now - updated).total_seconds() / 3600.0
        except ValueError:
            age_hours = None
    profile = {
        "schema": SCHEMA,
        "generated_utc": now.isoformat(),
        "source_root_name": os.path.basename(os.path.abspath(root)),
        "project": (status or {}).get("project", "21 Sats (frontend)"),
        "model": (status or {}).get("model"),
        "state": state,
        "state_source": state_source,
        "task": (status or {}).get("task"),
        "summary": (status or {}).get("summary"),
        "next": (status or {}).get("next"),
        "blocked_reason": (status or {}).get("blocked_reason"),
        "status_file": status_name,
        "status_problems": problems,
        "status_age_hours": age_hours,
        "stale_hours": stale_hours,
        "gui_changed_vs_main": gui_changed,
        "manifest": manifest,
        "diff_vs_last": diff_manifests(manifest, last_profile),
    }
    decision, reasons = decide(profile, last_profile)
    profile["decision"] = decision
    profile["decision_reasons"] = reasons
    return profile


def load_profile(path):
    with open(path, encoding="utf-8") as fh:
        profile = json.load(fh)
    if profile.get("schema") != SCHEMA:
        raise ValueError(f"bad profile schema: {profile.get('schema')!r}")
    return profile


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    cmd = argv[1]
    try:
        if cmd == "template":
            print(json.dumps(TEMPLATE, indent=1))
            return 0
        if cmd == "validate":
            with open(argv[2], encoding="utf-8") as fh:
                problems = validate_status(json.load(fh))
            for p in problems:
                print(p)
            print("OK" if not problems else "INVALID")
            return 0 if not problems else 2
        if cmd == "profile":
            root = argv[2]
            last = None
            if "--last" in argv:
                last_path = argv[argv.index("--last") + 1]
                if os.path.exists(last_path):
                    last = load_profile(last_path)
            main_gui = None
            if "--main-gui" in argv:
                main_gui = argv[argv.index("--main-gui") + 1]
            stale = 12.0
            if "--stale-hours" in argv:
                stale = float(argv[argv.index("--stale-hours") + 1])
            profile = build_profile(root, last, main_gui, stale)
            text = json.dumps(profile, indent=1)
            if "--out" in argv:
                with open(argv[argv.index("--out") + 1], "w",
                          encoding="utf-8") as fh:
                    fh.write(text + "\n")
            print(text)
            print(f"DECISION {profile['decision']}", file=sys.stderr)
            return EXIT[profile["decision"]]
        if cmd == "check":
            profile = load_profile(argv[2])
            last = None
            if len(argv) > 3 and os.path.exists(argv[3]):
                last = load_profile(argv[3])
            decision, reasons = decide(profile, last)
            print(decision)
            for r in reasons:
                print(f"- {r}")
            return EXIT[decision]
    except (OSError, ValueError, IndexError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"unknown command: {cmd}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
