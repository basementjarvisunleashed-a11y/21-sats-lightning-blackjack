#!/usr/bin/env python3
"""v13 iPhone/iPad tests: icons, splash, AES-GCM, VAPID, handoff, push."""
import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
os.environ.setdefault("LNBITS_MOCK", "1")
import server as s


class TestIcons(unittest.TestCase):
    def test_png_magic_and_sizes(self):
        for size in (32, 180, 192, 512):
            png = s._coin_png(size, size)
            self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
            self.assertEqual(int.from_bytes(png[16:20], "big"), size)
    def test_splash_sizes_known(self):
        self.assertIn((1179, 2556), s.SPLASH_SIZES)
        self.assertIn((2048, 2732), s.SPLASH_SIZES)
        png = s._coin_png(750, 1334)
        self.assertEqual(int.from_bytes(png[20:24], "big"), 1334)
    def test_registry_v13(self):
        ids = {f[0] for f in s.FEATURE_REGISTRY}
        for fid in ("ios_pwa_icons", "ios_install_coach", "ipad_split_table",
                    "web_push", "session_handoff", "capacitor_shell"):
            self.assertIn(fid, ids)
        self.assertEqual(s.VERSION, 19)


class TestCrypto(unittest.TestCase):
    def test_aes128_known_vector(self):
        key = bytes.fromhex("000102030405060708090a0b0c0d0e0f")
        pt = bytes.fromhex("00112233445566778899aabbccddeeff")
        self.assertEqual(s._aes128_block(key, pt).hex(),
                         "69c4e0d86a7b0430d8cdb78070b4c55a")
    def test_aes_gcm_known_vector(self):
        out = s._aes_gcm_encrypt(bytes(16), bytes(12), bytes(16))
        self.assertEqual(out.hex(),
                         "0388dace60b6a392f328c2b971b2fe78"
                         "ab6e47d42cec13bdf53a67b21257bddf")
    def test_p256_and_es256_shape(self):
        x, y = s._p256_mul(2)
        self.assertEqual((y * y - x ** 3 - s._P256_A * x - s._P256_B)
                         % s._P256_P, 0)
        self.assertEqual(len(s._es256_sign(12345, b"msg")), 64)


class TestHandoffPush(unittest.TestCase):
    def setUp(self):
        s.init_db()
    def test_guest_handoff_single_use(self):
        with s.db() as c:
            g = s.create_guest_token(c)
            player = s._guest_player_for_token(c, g["guest_token"])
            code = s.session_handoff_create(c, player)["code"]
            out = s.session_handoff_redeem(c, code)
            self.assertEqual(out["player"], player)
            self.assertNotEqual(out["guest_token"], g["guest_token"])
            with self.assertRaises(ValueError):
                s.session_handoff_redeem(c, code)
    def test_push_subscribe_and_vapid(self):
        with s.db() as c:
            g = s.create_guest_token(c)
            player = s._guest_player_for_token(c, g["guest_token"])
            sub = {"endpoint": "https://push.example/abc",
                   "keys": {"p256dh": s._b64u(b"\x04" + bytes(64)),
                            "auth": s._b64u(bytes(16))}}
            self.assertTrue(s.push_subscribe(c, player, sub)["ok"])
            d, pub = s.vapid_keys(c)
            self.assertEqual(len(pub), 65)
            d2, pub2 = s.vapid_keys(c)
            self.assertEqual(pub, pub2)
    def test_ios_info_honest_gates(self):
        info = s.ios_info()
        self.assertIn("5.3.4", info["app_store"])
        self.assertIn("NIP-46", info["identity_order"][0])


if __name__ == "__main__":
    unittest.main()
