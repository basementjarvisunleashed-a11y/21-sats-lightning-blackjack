import unittest, rail16
class T(unittest.TestCase):
 def test_100(self):
  d=rail16.features();self.assertEqual(d["total"],100);self.assertEqual(d["live"],90);self.assertEqual(len({f["id"] for f in d["features"]}),100)
 def test_odds(self):
  o=rail16.odds(100);self.assertEqual(o["rail_picks"]["blackjack"]["payout"],900);self.assertIn("perfect_pairs",o["side_bets"])
 def test_lb_watcher(self):
  rows=[{"bettor":"a","status":"won","amount":100,"payout":190,"pick":"seat_wins"}]
  self.assertEqual(rail16.leaderboard(rows)["leaderboard"][0]["net"],90)
  self.assertGreater(rail16.watcher(rows,10)["xp"],0);self.assertTrue(rail16.party("a")["code"])
if __name__=="__main__":unittest.main()
