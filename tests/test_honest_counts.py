"""Row-vs-header honest-count guard (problems v1-20 audit leftover).

Each 100-feature doc must agree with its module: header live/roadmap,
per-row statuses in the doc, and the module FEATURES rows all identical.
Website must not carry stale current-state "Registry 340, health" copy
(registry is 350 since operator20; historical mentions are exempt).
"""
import pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
import bitcoin17, rail16, sovereign, spectator19

ROOT = pathlib.Path(__file__).parent.parent

CASES = [
    (bitcoin17, "docs/FEATURES-100-BITCOIN-ONLY.md", r"`(btc17_\d+)` \[(live|roadmap)\]"),
    (sovereign, "docs/FEATURES-100-SOVEREIGN.md", r"\*\*(sov\d+_[a-z0-9_]+)\*\*[^`]*`(live|roadmap)`"),
    (rail16, "docs/FEATURES-100-RAIL-SIDE.md", r"\| (rail16_\d+) \|[^|]+\|[^|]+\| (live|roadmap) \|"),
    (spectator19, "docs/FEATURES-100-SPECTATOR.md", r"\| (spec19_\d+) \|[^|]+\|[^|]+\| (live|roadmap) \|"),
]

def test_doc_rows_match_module_and_header():
    for mod, doc, row_re in CASES:
        text = (ROOT / doc).read_text()
        code = {r[0]: r[3] for r in mod.FEATURES}
        rows = dict(re.findall(row_re, text))
        assert rows == code, f"{doc}: doc rows drift from {mod.__name__}.FEATURES"
        live = sum(1 for s in code.values() if s == "live")
        roadmap = len(code) - live
        assert f"{live} live / {roadmap} roadmap" in text, f"{doc}: header drift"
        summary = mod.features()
        assert (summary["live"], summary["roadmap"]) == (live, roadmap)

def test_website_registry_current():
    text = (ROOT / "website/index.html").read_text()
    assert "Registry 340, health" not in text
    assert "Registry 350" in text

AI_DOC = ROOT / "docs" / "FEATURES-100-AI.md"
AI_SPEC = ROOT / "docs" / "V20-INSANE-AI-SPEC.md"


def test_ai_doc_matches_v20_spec():
    """The AI-100 doc must match the v20 spec's numbered list exactly:
    100 rows, all roadmap (0 live until proven), names in order. The spec
    is the source of truth; this test fails CI if the doc drifts."""
    spec = AI_SPEC.read_text(encoding="utf-8")
    section = spec.split("## 100 AI features", 1)[1].split("\n## ", 1)[0]
    items = re.findall(r"^\s*(\d+)\.\s+(.+?)\s+\u2014\s+roadmap\s*$", section, re.M)
    assert len(items) == 100, f"spec must list 100 AI features, found {len(items)}"
    doc = AI_DOC.read_text(encoding="utf-8")
    assert "0 live / 100 roadmap" in doc, "AI doc header must say 0 live / 100 roadmap"
    rows = re.findall(r"\| (ai20_\d{3}) \| ([^|]+) \| ([^|]+) \| (live|roadmap) \|", doc)
    assert len(rows) == 100, f"AI doc must have 100 rows, found {len(rows)}"
    assert all(r[3] == "roadmap" for r in rows), "no AI feature is live until proven"
    assert [int(r[0].split("_")[1]) for r in rows] == list(range(1, 101)), "row IDs must be 001..100 in order"
    for (num, name), (_id, _cat, feat, _status) in zip(items, rows):
        assert feat.strip() == name.strip(), f"row {num}: doc says {feat!r}, spec says {name!r}"


def test_sovereignty_docs_and_gui_wiring():
    api = (ROOT / "docs" / "API.md").read_text(encoding="utf-8")
    for ep in ("/api/bitcoin17", "/api/sovereign/score", "/api/rail16",
               "/api/spectator19", "/api/count18"):
        assert ep in api, f"API.md missing sovereignty endpoint {ep}"
    platform = (ROOT / "docs" / "PLATFORM.md").read_text(encoding="utf-8")
    assert "287 live" not in platform
    assert "350" in platform
    for doc in ("FEATURES-100-BITCOIN-ONLY.md", "FEATURES-100-SOVEREIGN.md",
                "FEATURES-100-AI.md"):
        assert doc in platform, f"PLATFORM.md missing pointer to {doc}"
    readme = (ROOT / "docs" / "README.md").read_text(encoding="utf-8")
    assert "FEATURES-100-BITCOIN-ONLY.md" in readme
    assert "79 live / 21 roadmap" in readme
    gui = (ROOT / "gui.html").read_text(encoding="utf-8")
    assert "/api/bitcoin17" in gui and "/api/sovereign/score" in gui
    assert "Exits are never gated" in gui
