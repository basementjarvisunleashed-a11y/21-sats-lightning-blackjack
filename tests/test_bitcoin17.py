import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bitcoin17
import sovereign

def raises(fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except ValueError:
        return
    raise AssertionError(f"{fn.__name__}{args} should raise ValueError")

def test_100():
    f = bitcoin17.features()
    # 79/21: pruned-node, multisig, inheritance, tor-only peering,
    # Bisq docs and load-test targets are roadmap, matching sovereign.py.
    assert f["total"] == 100 and f["live"] == 79 and f["roadmap"] == 21
    assert len({x["id"] for x in f["features"]}) == 100
    raises(bitcoin17.features, status="shipped")
    raises(bitcoin17.features, cat="nope")

def test_cross_module_labels_agree():
    sov = {f[0]: f[3] for f in sovereign.FEATURES}
    btc = {f[0]: f[3] for f in bitcoin17.FEATURES}
    assert sov["sov08_pruned_node_guide"] == btc["btc17_017"] == "roadmap"
    assert sov["sov23_multisig_treasury"] == btc["btc17_034"] == "roadmap"
    assert sov["sov25_inheritance_plan"] == btc["btc17_036"] == "roadmap"

def test_denom():
    assert bitcoin17.denomination("100 sats")["bitcoin_only"]
    assert not bitcoin17.denomination("10 usd")["bitcoin_only"]
    # Word boundaries: substrings inside other words never flag.
    assert bitcoin17.denomination("cascade decade europe")["bitcoin_only"]
    assert bitcoin17.denomination("a fiat-free cascade of sats")["flagged"] == ["fiat"]
    for text in ("10 USD", "5 dollars", "2 euros", "stablecoins", "altcoin",
                  "$100", "usd-denominated", "1 eth", "tether"):
        assert not bitcoin17.denomination(text)["bitcoin_only"], text
    raises(bitcoin17.denomination, None)
    raises(bitcoin17.denomination, 100)

def test_scale():
    assert bitcoin17.scale_plan(100)["tables_needed"] == 20
    assert bitcoin17.scale_plan(1)["tables_needed"] == 1
    assert bitcoin17.scale_plan(6)["tables_needed"] == 2
    for bad in (0, -5, True, 1.5, "many"):
        raises(bitcoin17.scale_plan, bad)

def test_supply():
    assert bitcoin17.supply(980501)["max_btc"] == 21000000
    assert bitcoin17.supply(0)["issued_btc_approx"] == 50.0
    assert bitcoin17.supply(210000)["block_reward_sats"] == 2_500_000_000
    for h in (0, 209999, 210000, 980501, 6_930_000):
        assert bitcoin17.supply(h)["issued_sats"] == sovereign.clock(h)["supply_sats"]
    for bad in (-1, True, 1.5, "soon", 10**18):
        raises(bitcoin17.supply, bad)

def test_verify_manifest_compare():
    first = bitcoin17.verify_manifest({"a": "x", "b": b"y"})
    assert first["ok"] is None and first["verified"] is False  # nothing to compare
    assert bitcoin17.verify_manifest({"a": "x", "b": "y"}, first["files"])["ok"]
    assert bitcoin17.verify_manifest({"a": "x", "b": "y"}, first)["ok"]
    r = bitcoin17.verify_manifest({"a": "tampered", "c": "extra"}, first["files"])
    assert not r["ok"] and r["mismatches"] == ["a"]
    assert r["missing"] == ["b"] and r["extra"] == ["c"]
    raises(bitcoin17.verify_manifest, {"a": 1})
    raises(bitcoin17.verify_manifest, ["a"])
    raises(bitcoin17.verify_manifest, {"a": "x"}, {"a": "nothex"})
    raises(bitcoin17.no_middleman, ["own_core"])

if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn(); print(name, "ok")
