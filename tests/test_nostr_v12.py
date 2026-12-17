#!/usr/bin/env python3
"""v12 NOSTR tests: NIP-44, entities, builders, DM wrap, signers, server API."""
import base64, json, os, sys, tempfile, time, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import nostr as n

A, B = "11" * 32, "22" * 32
PA, PB = n.pubkey_from_secret(A), n.pubkey_from_secret(B)

class TestNip44(unittest.TestCase):
    def test_conversation_key_symmetric(self):
        self.assertEqual(n.nip44_conversation_key(A, PB),
                         n.nip44_conversation_key(B, PA))
    def test_roundtrip(self):
        ck = n.nip44_conversation_key(A, PB)
        for msg in ["a", "hello nostr", "x" * 500, "₿ sats ⚡"]:
            self.assertEqual(n.nip44_decrypt(n.nip44_encrypt(msg, ck), ck), msg)
    def test_padding_lengths(self):
        cases = [(1,32),(32,32),(33,64),(100,128),(256,256),(257,320),(1024,1024)]
        for raw, padded in cases:
            self.assertEqual(n.nip44_calc_padded_len(raw), padded)
    def test_mac_tamper_rejected(self):
        ck = n.nip44_conversation_key(A, PB)
        raw = bytearray(base64.b64decode(n.nip44_encrypt("secret", ck)))
        raw[40] ^= 1
        with self.assertRaises(ValueError):
            n.nip44_decrypt(base64.b64encode(bytes(raw)).decode(), ck)
    def test_chacha_known_vector(self):
        # RFC 8439 ChaCha20 block-function test vector (keystream start)
        key = bytes(range(32)); nonce = bytes.fromhex("000000090000004a00000000")
        out = n._chacha20(key, nonce, b"\x00" * 64, counter=1)
        self.assertEqual(out[:16].hex(), "10f1e7e4d13b5915500fdd1fa32071c4")

class TestEntities(unittest.TestCase):
    def test_npub_roundtrip(self):
        self.assertEqual(n.npub_decode(n.npub_encode(PA)), PA)
    def test_nprofile_nevent_naddr(self):
        self.assertEqual(n.entity_decode(
            n.nprofile_encode(PA, ["wss://relay.example"]))["pubkey"], PA)
        ev = n.entity_decode(n.nevent_encode("ab"*32, author=PA, kind=1))
        self.assertEqual((ev["id"], ev["kind"]), ("ab"*32, 1))
        addr = n.entity_decode(n.naddr_encode(30009, PA, "first_blackjack"))
        self.assertEqual(addr["identifier"], "first_blackjack")
        self.assertEqual(addr["kind"], 30009)

class TestBuilders(unittest.TestCase):
    def test_all_builders_verify_and_carry_hgx_tag(self):
        events = [
            n.badge_definition_event(A, "b1", "Badge", "desc"),
            n.badge_award_event(A, "b1", PB),
            n.standings_event(A, "blackjack", "week", [{"player": "x"}]),
            n.proof_event(A, "Block 1 Round 1", {"chains": {}}),
            n.presence_event(A, "at Genesis Table"),
            n.live_table_event(A, "genesis-table", "Genesis", "https://x/blackjack"),
            n.live_chat_event(A, "30311:%s:d" % PA, "gg"),
            n.zap_request_event(A, PB, 21000, ["wss://r"]),
            n.nutzap_event(A, PB, [{"amount": 21}], "https://mint.example"),
            n.mint_recommendation_event(A, "https://mint.example"),
            n.registry_table_event(A, "t1", {"name": "T"}),
            n.game_catalog_event(A, "blackjack", {"name": "BJ"}),
            n.handler_event(A, "https://x"),
            n.reaction_event(A, "ab"*32, PB),
            n.comment_event(A, "ab"*32, PB, 1, "nice"),
            n.repost_event(A, n.sign_event(B, 1, "flex")),
            n.prefs_event(A, {"theme": "orange"}),
        ]
        for ev in events:
            self.assertTrue(n.verify_event(ev), ev["kind"])
            self.assertIn(["hgx", "arcade/1"], ev["tags"])
    def test_giftwrap_dm_roundtrip_and_metadata(self):
        wrap = n.giftwrap_dm(A, PB, "join https://x/blackjack code 123")
        self.assertEqual(wrap["kind"], 1059)
        self.assertNotEqual(wrap["pubkey"], PA)  # ephemeral wrap key
        rumor = n.unwrap_dm(B, wrap)
        self.assertEqual(rumor["kind"], 14)
        self.assertEqual(rumor["pubkey"], PA)
        self.assertIn("code 123", rumor["content"])
    def test_profile_relay_follows_parse(self):
        profile = n.parse_profile(n.sign_event(B, 0, json.dumps(
            {"name": "Satoshi", "lud16": "sat@example.com", "nip05": "sat@example.com"})))
        self.assertEqual(profile["lud16"], "sat@example.com")
        relays = n.parse_relay_list(n.sign_event(B, 10002, "", [
            ["r", "wss://read.example", "read"], ["r", "wss://write.example", "write"],
            ["r", "wss://both.example"]]))
        self.assertIn("wss://both.example", relays["read"])
        self.assertIn("wss://write.example", relays["write"])
        self.assertEqual(n.parse_follows(
            n.sign_event(B, 3, "", [["p", PA]])), [PA])

class TestSigners(unittest.TestCase):
    def test_local_and_readonly(self):
        signer = n.LocalSigner(A)
        self.assertEqual(signer.get_pubkey(), PA)
        ct = signer.nip44_encrypt(PB, "hi")
        self.assertEqual(n.nip44_decrypt_from(B, PA, ct), "hi")
        ro = n.ReadOnlySigner(PA)
        with self.assertRaises(PermissionError):
            ro.sign_event(1, "no")
    def test_bunker_parse_and_rpc(self):
        parsed = n.parse_bunker_uri(
            f"bunker://{PB}?relay=wss://relay.example&secret=abc")
        self.assertEqual(parsed["remote_pubkey"], PB)
        self.assertEqual(parsed["relays"], ["wss://relay.example"])
        ev, rpc_id = n.nip46_request(A, PB, "connect", [PB, "abc"])
        self.assertEqual(ev["kind"], 24133)
        self.assertTrue(n.verify_event(ev))
        # bunker side decrypts
        rpc = json.loads(n.nip44_decrypt_from(B, PA, ev["content"]))
        self.assertEqual(rpc["method"], "connect")
    def test_nip55_intent(self):
        uri = n.nip55_intent_uri(22242, "challenge123")
        self.assertTrue(uri.startswith("nostrsigner:"))
        self.assertIn("type=sign_event", uri)
    def test_nip98(self):
        url = "https://x.example/api/nostr"
        ev = n.sign_event(A, 27235, "", [["u", url], ["method", "GET"]])
        header = "Nostr " + base64.b64encode(json.dumps(ev).encode()).decode()
        self.assertEqual(n.verify_nip98(header, url, "GET"), PA)
        self.assertIsNone(n.verify_nip98(header, url, "POST"))
        self.assertIsNone(n.verify_nip98(header, "https://evil.example/", "GET"))

class TestServerV12(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        os.environ["DATA_DIR"] = cls.tmp
        os.environ["NOSTR_RELAYS"] = ""
        os.environ["BLOCK_TIP_URL"] = ""
        for mod in list(sys.modules):
            if mod == "server":
                del sys.modules[mod]
        import server
        cls.s = server
        server.init_db()
    def test_version_and_registry(self):
        self.assertEqual(self.s.VERSION, 15)
        self.assertGreaterEqual(len(self.s.FEATURE_REGISTRY), 140)
        ids = [f[0] for f in self.s.FEATURE_REGISTRY]
        self.assertEqual(len(ids), len(set(ids)))
    def test_compliance_matrix(self):
        with self.s.db() as c:
            data = self.s.nostr_compliance(c)
        self.assertEqual(data["version"], 15)
        self.assertIn("nip46-bunker", data["signers"])
        self.assertTrue(any(x["nip"] == 44 for x in data["nips"]))
        self.assertIn("zaps", data["honest_gates"])
    def test_readonly_login_and_queue(self):
        with self.s.db() as c:
            result = self.s.nostr_readonly_login(c, n.npub_encode(PA))
            self.assertTrue(result["readonly"])
            # no relays -> publish queues offline, never fakes success
            ev = n.sign_event(A, 7, "+", [["e", "ab"*32]])
            pub = self.s.publish_event(c, ev)
            self.assertFalse(pub["published"]); self.assertTrue(pub["queued"])
            flushed = self.s.flush_nostr_queue(c)
            self.assertEqual(flushed["sent"], 0)
            c.commit()
    def test_dm_invite_fallback_and_badges(self):
        with self.s.db() as c:
            invite = self.s.nostr_dm_invite(c, n.npub_encode(PB), "CODE21")
            self.assertIn("fallback_join_url", invite)
            self.assertFalse(invite["published"])  # queued, honest
            badges = self.s.nostr_badges(c, PA)
            self.assertTrue(badges["badges"])
            published = self.s.publish_badges(c, PA)
            self.assertTrue(published["published"])
            c.commit()
    def test_zap_nutzap_honest_gates(self):
        with self.s.db() as c:
            zap = self.s.nostr_zap(c, PB, 21, lud16="")
            self.assertFalse(zap["settled"]); self.assertIn("gate", zap)
            nut = self.s.nostr_nutzap(c, PB, proofs=[])
            self.assertFalse(nut["settled"]); self.assertIn("gate", nut)
            c.commit()
    def test_registry_publish_queues(self):
        with self.s.db() as c:
            result = self.s.nostr_registry_publish(c)
            kinds = [p["kind"] for p in result["published"]]
            self.assertIn(31990, kinds); self.assertIn(30311, kinds)
            c.commit()

if __name__ == "__main__":
    unittest.main(verbosity=2)
