"""Loop4 guard: bare except-pass allowlist over REPO code, drift-proof both ways.

Vendored `.unsloth-packages/` and `tests/` are excluded (third-party code).
Any new `except ...: pass` site - or a site removed without updating this
allowlist - fails here, forcing classification in docs/OVERNIGHT-PROGRESS.md
(loop 4 table): SAFE-CLEANUP -> logging, MONEY/SEC-CRITICAL -> documented
with severity/evidence/exact fix per the overnight LAW.
"""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
SKIP = {".git", "node_modules", "venv", ".venv", "__pycache__", "build", "dist",
        ".unsloth-packages", "tests"}
EXCEPT_RE = re.compile(r"^\s*except\b")
ALLOW = {'nostr.py': 1}


def _count(p):
    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    n = 0
    for i, line in enumerate(lines):
        if EXCEPT_RE.match(line):
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines) and lines[j].strip() == "pass":
                n += 1
    return n


def test_except_pass_allowlist_exact():
    got = {}
    for p in sorted(ROOT.rglob("*.py")):
        rel = p.relative_to(ROOT)
        if any(part in SKIP for part in rel.parts):
            continue
        c = _count(p)
        if c:
            got[rel.as_posix()] = c
    assert got == ALLOW, (
        "except-pass drift: got %s allowlist %s - classify new sites in "
        "docs/OVERNIGHT-PROGRESS.md loop4 table" % (got, ALLOW))
