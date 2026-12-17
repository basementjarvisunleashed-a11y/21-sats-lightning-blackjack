import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("LNBITS_MOCK", "1")
import server
class Audit(unittest.TestCase):
    def test_score_shape(self):
        server.init_db()
        with server.db() as c:
            a = server.quality_audit(c)
        self.assertTrue(0 <= a["score"] <= 100)
        self.assertEqual(sum(p["max"] for p in a["parts"]), 100)
        self.assertIn(a["grade"], "ABCDF")
if __name__ == "__main__":
    unittest.main()
