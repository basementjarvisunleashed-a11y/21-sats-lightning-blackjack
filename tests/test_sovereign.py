import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
import sovereign as s
def test_100_honest():
    d=s.summary(); assert d["total"]==100 and d["live"]+d["roadmap"]==100
    assert len({f[0] for f in s.FEATURES})==100
    assert all(f[3] in ("live","roadmap") for f in s.FEATURES)
def test_score_ladder():
    assert s.score({})["score"]==0
    full=s.score({k:True for k in s.WEIGHTS}); assert full["score"]==100 and full["rung"]=="Builder"
def test_planners():
    assert s.channel_plan(150000)["total_needed_sats"]==150000+10000+340
    assert s.timelock(days=7)["blocks"]==1008
    assert s.clock(980501)["next_halving_height"]==1050000
def test_parsers():
    assert s.address("bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh")["mainnet"]
    assert s.invoice("lnbc210u1ptest")["amount_sats"]==21000
def test_chain_manifest():
    import hashlib
    h=hashlib.sha256(("0"*64+"a").encode()).hexdigest()
    assert s.verify_chain([{"data":"a","prev":"0"*64,"hash":h}])["ok"]
    assert len(s.manifest({"a":1})["sha256"])==64
