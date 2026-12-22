import math, unittest
import counting18
class Loop10Guard(unittest.TestCase):
    def test_nonfinite_rejected(self):
        for bad in (math.inf,-math.inf,math.nan):
            with self.assertRaises(ValueError): counting18.bet_ramp(bad)
            with self.assertRaises(ValueError): counting18.deviations(bad)
    def test_overflow_clamps(self):
        r=counting18.bet_ramp(1e308)
        self.assertEqual(r["kelly_bet_sats"],21000)
        self.assertLessEqual(r["recommended_bet_sats"],21000)
    def test_normal_unchanged(self):
        self.assertEqual(counting18.bet_ramp(2)["kelly_bet_sats"],416)
if __name__=="__main__": unittest.main()
