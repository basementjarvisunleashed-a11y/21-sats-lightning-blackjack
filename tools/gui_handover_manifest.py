#!/usr/bin/env python3
"""Unsloth GUI handover manifest: hash-triggered synchronization.

Design: docs/UNSLOTH-GUI-HANDSHAKE.md ("Synchronization path").

The local LLM in Unsloth Studio writes GUI files into its Acer sandbox.
Jarvis never trusts mtime alone: a manifest records SHA-256 (raw and
CRLF-normalized), size, and mtime for every handover file. A sync pass
triggers only when the manifest hash changes versus the last synced
manifest AND the normalized gui.html hash differs from main. Identical
or older Acer files never merge (no regressions).

Usage:
  gui_handover_manifest.py build <dir> [--out manifest.json]
  gui_handover_manifest.py check <manifest.json> <last-synced.json>
      exit 0 = trigger (changed), exit 3 = no change, exit 2 = error
  gui_handover_manifest.py verify <dir> <manifest.json>
      exit 0 = files match manifest, exit 4 = mismatch/missing

Stdlib only. No secrets: manifests carry paths/hashes/sizes only.
"""
import hashlib
import json
import os
import sys
from datetime import datetime, timezone

HANDOVER_NAMES = (
    "gui.html", "server.py", "MUSE-HANDOVER.md",
)
HANDOVER_PREFIXES = ("PR-description",)
HANDOVER_SUFFIXES = (".md",)
EXTRA_NAMES = ("gui-push-kit.zip",)
SCHEMA = "unsloth-gui-handover/1"


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def normalized(data):
    """CRLF/CR -> LF so Windows sandbox files compare to repo files."""
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def is_handover_file(relpath):
    name = os.path.basename(relpath)
    if name in HANDOVER_NAMES or name in EXTRA_NAMES:
        return True
    return name.startswith(HANDOVER_PREFIXES) and name.endswith(HANDOVER_SUFFIXES)


def build_manifest(root):
    files = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames
                       if d not in ("__pycache__", ".git", "unsloth-tmp",
                                    "AppData", "Microsoft", ".unsloth_tool_output")]
        for name in sorted(filenames):
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            if not is_handover_file(rel):
                continue
            with open(full, "rb") as fh:
                data = fh.read()
            st = os.stat(full)
            files.append({
                "path": rel,
                "size": len(data),
                "mtime_utc": datetime.fromtimestamp(
                    st.st_mtime, timezone.utc).isoformat(),
                "sha256": sha256_bytes(data),
                "sha256_normalized": sha256_bytes(normalized(data)),
            })
    files.sort(key=lambda f: f["path"])
    digest_src = "\n".join(
        f"{f['path']}:{f['sha256_normalized']}" for f in files)
    return {
        "schema": SCHEMA,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "root_name": os.path.basename(os.path.abspath(root)),
        "files": files,
        "manifest_hash": sha256_bytes(digest_src.encode()),
    }


def load_manifest(path):
    with open(path, encoding="utf-8") as fh:
        m = json.load(fh)
    if m.get("schema") != SCHEMA:
        raise ValueError(f"bad schema: {m.get('schema')!r}")
    return m


def check_trigger(new, last):
    """True when a sync pass should run: manifest hash changed."""
    if last is None:
        return bool(new["files"])
    return new["manifest_hash"] != last["manifest_hash"]


def gui_changed_vs_main(manifest, main_gui_normalized_sha256):
    """True only when sandbox gui.html differs from main (no regression)."""
    for f in manifest["files"]:
        if f["path"].endswith("21-sats-lightning-blackjack-main/gui.html") \
                or f["path"] == "gui.html":
            return f["sha256_normalized"] != main_gui_normalized_sha256
    return False


def verify(root, manifest):
    problems = []
    for f in manifest["files"]:
        full = os.path.join(root, *f["path"].split("/"))
        if not os.path.isfile(full):
            problems.append(f"missing: {f['path']}")
            continue
        with open(full, "rb") as fh:
            data = fh.read()
        if sha256_bytes(data) != f["sha256"]:
            problems.append(f"hash mismatch: {f['path']}")
    return problems


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    cmd = argv[1]
    try:
        if cmd == "build":
            manifest = build_manifest(argv[2])
            out = None
            if "--out" in argv:
                out = argv[argv.index("--out") + 1]
            text = json.dumps(manifest, indent=1)
            if out:
                with open(out, "w", encoding="utf-8") as fh:
                    fh.write(text + "\n")
            print(text)
            return 0
        if cmd == "check":
            new = load_manifest(argv[2])
            last = load_manifest(argv[3]) if os.path.exists(argv[3]) else None
            trigger = check_trigger(new, last)
            print("TRIGGER" if trigger else "NO-CHANGE")
            return 0 if trigger else 3
        if cmd == "verify":
            problems = verify(argv[2], load_manifest(argv[3]))
            for p in problems:
                print(p)
            print("OK" if not problems else "MISMATCH")
            return 0 if not problems else 4
    except (OSError, ValueError, IndexError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"unknown command: {cmd}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
