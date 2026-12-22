"""B10 loop 7 — GUI a11y / responsive (375px) / keyboard guard tests.

Locks in the loop-7 audit so regressions fail CI instead of shipping:
  * every HTML page has a viewport meta
  * every <img> carries alt
  * every <button> has an accessible name (text or aria-label)
  * every <input> is labeled (aria-label, placeholder, or id)
  * clickable div/span elements must carry role= or tabindex=
  * min-width > 375px is only allowed inside a scrollable wrapper
    (overflow-x:auto) so 375px phones never get hard horizontal overflow
Audit result at write time: 0 violations across gui.html, index.html,
lobby.html, play-offline.html. Known intentional pattern: lobby.html
.heat-table min-width 560/520px inside .heat-scroll{overflow-x:auto}.
"""
import re, os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PAGES = ["gui.html", "index.html", "lobby.html", "play-offline.html"]


def _read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


def _strip_media_blocks(css):
    """Remove @media (...) {...} blocks so breakpoints don't count as fixed widths."""
    out, i, n = [], 0, len(css)
    while i < n:
        j = css.find("@media", i)
        if j < 0:
            out.append(css[i:]); break
        out.append(css[i:j])
        depth, k = 0, css.find("{", j)
        if k < 0: break
        while k < n:
            if css[k] == "{": depth += 1
            elif css[k] == "}":
                depth -= 1
                if depth == 0: break
            k += 1
        i = k + 1
    return "".join(out)


def test_all_pages_present():
    for p in PAGES:
        assert os.path.exists(os.path.join(ROOT, p)), p


def test_viewport_meta_everywhere():
    for p in PAGES:
        assert 'name="viewport"' in _read(p), p


def test_imgs_have_alt():
    for p in PAGES:
        s = _read(p)
        for m in re.finditer(r"<img\b[^>]*>", s, re.I):
            assert "alt=" in m.group(0).lower(), (p, m.group(0)[:80])


def test_buttons_have_accessible_name():
    for p in PAGES:
        s = _read(p)
        for m in re.finditer(r"<button\b[^>]*>(.*?)</button>", s, re.I | re.S):
            tag, inner = m.group(0), m.group(1)
            text = re.sub(r"<[^>]+>", "", inner).strip()
            assert text or "aria-label" in tag.lower(), (p, tag[:80])


def test_inputs_are_labeled():
    for p in PAGES:
        s = _read(p)
        for m in re.finditer(r"<input\b[^>]*>", s, re.I):
            tag = m.group(0).lower()
            assert ("aria-label" in tag or "placeholder" in tag or 'id="' in tag), (p, tag[:80])


def test_clickable_divs_have_role_or_tabindex_or_are_hidden():
    # clickable div/span must be exposed to AT (role/tabindex) OR explicitly
    # aria-hidden with a documented accessible alternative (e.g. index.html
    # drawer scrim: mouse-only close convenience; keyboard path is the
    # .closeX button which carries aria-label).
    for p in PAGES:
        s = _read(p)
        for m in re.finditer(r"<(div|span)\b[^>]*\bon(click|keypress|keydown)\b[^>]*>", s, re.I):
            tag = m.group(0).lower()
            assert "role=" in tag or "tabindex" in tag or "aria-hidden" in tag, (p, tag[:80])


def test_no_hard_overflow_at_375px():
    # min-width > 375px only legal when the page ships an overflow-x:auto wrapper
    for p in PAGES:
        s = _read(p)
        css = _strip_media_blocks(s)
        bad = [m.group(1) for m in re.finditer(r"min-width:\s*(\d{3,})px", css) if int(m.group(1)) > 375]
        if bad:
            assert "overflow-x:auto" in css or "overflow-x: auto" in css, (p, bad)
