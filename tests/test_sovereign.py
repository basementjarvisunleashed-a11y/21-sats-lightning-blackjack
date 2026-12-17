import hashlib, json, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
import sovereign as s
import bitcoin17 as b

def raises(fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except ValueError:
        return
    raise AssertionError(f"{fn.__name__}{args} should raise ValueError")

def test_100_honest():
    d = s.summary(); assert d["total"] == 100 and d["live"] + d["roadmap"] == 100
    assert len({f[0] for f in s.FEATURES}) == 100
    # Numbering is exactly sov01..sov100 (no duplicate sov17, sov19 present).
    assert [int(re.match(r"sov(\d+)_", f[0]).group(1)) for f in s.FEATURES] == list(range(1, 101))
    assert all(f[3] in ("live", "roadmap") for f in s.FEATURES)
    raises(s.features, status="shipped")
    raises(s.features, category="nope")

def test_cross_module_labels_agree():
    sov = {f[0]: f[3] for f in s.FEATURES}
    btc = {f[0]: f[3] for f in b.FEATURES}
    # Same capability, same label in both modules.
    assert sov["sov08_pruned_node_guide"] == btc["btc17_017"] == "roadmap"
    assert sov["sov23_multisig_treasury"] == btc["btc17_034"] == "roadmap"
    assert sov["sov25_inheritance_plan"] == btc["btc17_036"] == "roadmap"
    assert sov["sov16_hold_invoice_escrow"] == btc["btc17_028"] == "roadmap"
    assert sov["sov20_bolt12_offers"] == btc["btc17_030"] == "roadmap"
    # Manifest hashing is live; signing is the user's own key, not claimed.
    assert "sign with your own key" in {f[0]: f[2] for f in s.FEATURES}["sov99_export_manifest"]

def test_score_ladder():
    assert s.score({})["score"] == 0
    full = s.score({k: True for k in s.WEIGHTS}); assert full["score"] == 100 and full["rung"] == "Builder"
    raises(s.score, ["own_core"])
    raises(s.privacy, "tor")

def test_planners():
    assert s.channel_plan(150000)["total_needed_sats"] == 150000 + 10000 + 340
    assert s.channel_plan(150000, fee_sat_vb=1.5)["estimated_fee_sats"] == 255
    assert s.channel_plan(1000)["meets_minimum"] is False
    assert s.channel_plan(1000)["warnings"]
    for bad in (0, -5, True, "lots", 1.5):
        raises(s.channel_plan, bad)
    raises(s.channel_plan, 150000, fee_sat_vb=0)
    raises(s.channel_plan, 150000, fee_sat_vb=float("nan"))
    raises(s.channel_plan, 150000, vbytes=0)
    raises(s.fees, -1)
    assert s.timelock(days=7)["blocks"] == 1008
    assert s.timelock(blocks=144, height=0)["unlock_height"] == 144
    assert s.timelock(days=0.1)["blocks"] == 15  # ceil, never early
    assert s.timelock(blocks=70000)["csv_compatible"] is False
    raises(s.timelock)
    raises(s.timelock, blocks=-1)
    raises(s.timelock, days=0)
    raises(s.timelock, blocks=144, days=2)
    raises(s.timelock, blocks=144, height=-1)
    raises(s.timelock, blocks=144, height=500_000_000)

def test_clock():
    assert s.clock(980501)["next_halving_height"] == 1050000
    assert s.clock(0)["supply_btc_approx"] == 50.0
    assert s.clock(209999)["supply_sats"] == 210000 * 5_000_000_000
    assert s.clock(210000)["subsidy_sats"] == 2_500_000_000
    # Agrees with bitcoin17.supply at every sampled height.
    for h in (0, 1, 209999, 210000, 980501, 6_930_000):
        assert s.clock(h)["supply_sats"] == b.supply(h)["issued_sats"]
    for bad in (-1, True, 1.5, "soon", 10**18):
        raises(s.clock, bad)

def test_address_validation():
    good = {
        "bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh": ("mainnet", "P2WPKH"),
        "bc1p5d7rjq7g6rdk2yhzks9smlaqtedr4dekq08ge8ztwac72sfr9rusxg3297": ("mainnet", "P2TR"),
        "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa": ("mainnet", "P2PKH"),
        "3J98t1WpEZ73CNmQviecrnyiWrnqRhWNLy": ("mainnet", "P2SH"),
        "tb1qqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqq0l98cr": ("testnet", "P2WPKH"),
    }
    for addr, (network, kind) in good.items():
        r = s.address(addr)
        assert r["valid"] and r["network"] == network and kind in r["type"], r
        assert r["mainnet"] is (network == "mainnet")
    for bad in ("", None, "bc1qgarbage!!", "1garbage", "3garbage", "mgarbage",
                "bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wli",  # checksum broken
                "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNb",          # checksum broken
                "BC1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh"):  # mixed case
        r = s.address(bad)
        assert not r["valid"] and not r["mainnet"] and r["error"], (bad, r)

def test_invoice_validation():
    # Structurally valid BOLT11 (bech32 checksum + length), 210u = 21000 sats.
    inv = "lnbc210u1" + "q" * 111 + "9xq0rx"
    r = s.invoice(inv)
    assert r["valid"] and r["amount_sats"] == 21000 and r["amount_msats"] == 21_000_000
    assert r["signature_verified"] is False
    assert s.invoice("lightning:" + inv.upper())["valid"]
    # 1n = 100 msat: exact msats, no whole-sat amount.
    r = s.invoice("lnbc1n1" + "q" * 111 + "hlqxv7")
    assert r["valid"] and r["amount_msats"] == 100 and r["amount_sats"] is None
    # Fake/short invoice: prefix parses, invoice does not validate.
    r = s.invoice("lnbc210u1ptest")
    assert r["valid_prefix"] and not r["valid"] and r["error"]
    for bad in ("", None, "lnbc0u1" + "q" * 117, "lnbc0210u1" + "q" * 117,
                "lnbc15p1" + "q" * 117, "lnxx210u1" + "q" * 117,
                inv[:-1] + "p"):  # checksum broken
        assert not s.invoice(bad)["valid"], bad

def test_checklist_validation():
    assert s.checklist("backup")["items"]
    assert s.checklist(" Dealer ")["name"] == "dealer"
    raises(s.checklist, "nope")
    raises(s.checklist, None)
    s.checklist("backup")["items"].append("mutated")
    assert "mutated" not in s.checklist("backup")["items"]

def test_chain_manifest():
    h = hashlib.sha256(("0" * 64 + "a").encode()).hexdigest()
    assert s.verify_chain([{"data": "a", "prev": "0" * 64, "hash": h}])["ok"]
    entries = s.build_chain(["a", "b", "c"])
    r = s.verify_chain(entries)
    assert r["ok"] and r["count"] == 3 and r["head"] == entries[-1]["hash"]
    assert s.verify_chain([])["ok"] and s.verify_chain([])["head"] == "0" * 64
    # Tampering, missing fields, wrong types: ok=False, never a silent pass.
    tampered = [dict(e) for e in entries]; tampered[1]["data"] = "evil"
    r = s.verify_chain(tampered); assert not r["ok"] and r["first_bad_index"] == 1
    for bad in ([{"data": "a", "hash": h}], [{"prev": "0" * 64, "hash": h}],
                [{"data": "a", "prev": "0" * 64}], ["a"], [None],
                [{"data": "a", "prev": "zz", "hash": h}], "entries", None, 42):
        r = s.verify_chain(bad)
        assert not r["ok"] and r["error"], bad
    # Route-ready payload: list, {"entries": [...]}, or JSON of either.
    assert s.verify_chain_payload(entries)["ok"]
    assert s.verify_chain_payload({"entries": entries})["ok"]
    assert s.verify_chain_payload(json.dumps({"entries": entries}))["ok"]
    assert not s.verify_chain_payload(json.dumps(tampered))["ok"]
    raises(s.verify_chain_payload, "{not json")
    raises(s.verify_chain_payload, {"nope": []})
    raises(s.verify_chain_payload, 42)
    m = s.manifest({"a": 1})
    assert len(m["sha256"]) == 64 and m["verified"] is None
    assert s.manifest({"a": 1}, m["sha256"])["verified"] is True
    assert s.manifest({"a": 2}, m["sha256"])["verified"] is False
    raises(s.manifest, ["not", "a", "dict"])
    raises(s.manifest, {"a": object()})
    raises(s.manifest, {"a": 1}, "nothex")

if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn(); print(name, "ok")
