import unittest
from main import fixed_fractional_size, kelly_fraction, kelly_size, monte_carlo_var, stop_take_profit_levels

class TestRisk(unittest.TestCase):
    def test_fixed_fractional(self):
        s=fixed_fractional_size(10000,1.0,100,90)
        self.assertEqual(s["risk_amount"],100)
        self.assertEqual(s["quantity"],10)
        self.assertEqual(s["position_value"],1000)
    def test_kelly_known_value(self):
        # W=0.6, R=2 -> 0.6 - 0.4/2 = 0.4
        self.assertAlmostEqual(kelly_fraction(0.6,200,100),0.4)
    def test_kelly_negative_edge_floored(self):
        self.assertEqual(kelly_fraction(0.3,100,100),0.0)
    def test_half_kelly_allocation(self):
        k=kelly_size(10000,0.6,200,100)
        self.assertEqual(k["suggested_allocation"],2000)
    def test_levels_long(self):
        lv=stop_take_profit_levels(100,90,2.0)
        self.assertEqual(lv["direction"],"long")
        self.assertEqual(lv["take_profit_2r"],120)
    def test_levels_short(self):
        lv=stop_take_profit_levels(100,110,2.0)
        self.assertEqual(lv["direction"],"short")
        self.assertEqual(lv["take_profit_2r"],80)
    def test_var_seeded_reproducible(self):
        pos=[{"symbol":"BTC","weight":1.0,"daily_volatility":0.03}]
        a=monte_carlo_var(10000,pos,simulations=2000,seed=1)
        b=monte_carlo_var(10000,pos,simulations=2000,seed=1)
        self.assertEqual(a,b)
        self.assertGreater(a["var"],0)
        self.assertGreaterEqual(a["expected_shortfall"],a["var"])
    def test_var_99_above_95(self):
        pos=[{"symbol":"BTC","weight":1.0,"daily_volatility":0.03}]
        v95=monte_carlo_var(10000,pos,simulations=5000,confidence=0.95)
        v99=monte_carlo_var(10000,pos,simulations=5000,confidence=0.99)
        self.assertGreater(v99["var"],v95["var"])

if __name__=="__main__":
    unittest.main()
