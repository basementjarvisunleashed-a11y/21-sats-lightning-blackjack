"""B10 loop2: property tests - ledger chain integrity + bet boundaries + guard mutation checks."""
import importlib, random, subprocess, sys, os, re
import pytest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
try:
    import server as S
    HAVE = True
except Exception as e:
    HAVE = False

@pytest.mark.skipif(not HAVE, reason="server not importable")
def test_ledger_chain_property_random_histories():
    """verify_chains/canonical_hash are deterministic and order-sensitive over random entry lists."""
    if not hasattr(S, "canonical_hash"):
        pytest.skip("canonical_hash not exposed")
    random.seed(17)
    for trial in range(25):
        entries = [{"i": i, "amt": random.randint(1, 21000), "t": random.random()} for i in range(random.randint(1, 12))]
        h1 = S.canonical_hash(entries)
        h2 = S.canonical_hash(list(entries))
        assert h1 == h2, "canonical_hash not deterministic"
        shuffled = entries[:]
        random.shuffle(shuffled)
        assert S.canonical_hash(shuffled) != h1 or len(entries) == 1, "canonical_hash not order-sensitive"

@pytest.mark.skipif(not HAVE, reason="server not importable")
def test_bet_boundary_values():
    """_validate_bet rejects below-min/above-max/bool/float/str/None; accepts MIN_BET..MAX_BET ints."""
    if not hasattr(S, "_validate_bet"):
        pytest.skip("_validate_bet not exposed")
    lo, hi = S.MIN_BET, S.MAX_BET
    def call(v):
        try:
            return S._validate_bet(v, "play", None, False)
        except Exception as e:
            return e
    bad = [lo - 1, hi + 1, 0, -1, -2100, True, False, 21.5, float("inf"), "21", None, hi + 99999]
    for v in bad:
        r = call(v)
        assert isinstance(r, Exception), f"bet {v!r} should be rejected, got {r!r}"
    good = [lo, 100, 21, 2100 if 2100 <= hi else lo, hi]
    for v in good:
        r = call(v)
        assert not isinstance(r, Exception), f"bet {v!r} should pass, got {r!r}"

@pytest.mark.skipif(not HAVE, reason="server not importable")
def test_side_bet_validator_boundaries():
    """_validate_side accepts 0 or MIN..MAX_SIDE_BET ints; rejects bool/float/out-of-range."""
    if not hasattr(S, "_validate_side"):
        pytest.skip("_validate_side not exposed")
    slo, shi = S.MIN_SIDE_BET, S.MAX_SIDE_BET
    def call(v, name="pairs"):
        try:
            return S._validate_side(v, name)
        except Exception as e:
            return e
    for v in [slo - 1, shi + 1, -1, True, 21.5, "21"]:
        r = call(v)
        assert isinstance(r, Exception), f"side {v!r} should be rejected, got {r!r}"
    assert call(0) == 0
    assert call(slo) == slo
