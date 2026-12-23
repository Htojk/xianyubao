import unittest
from xianyubao.domain.quotes import quote, bounds, money, sale_price


class Quote(unittest.TestCase):
    def test_nine_endings(self):
        for cost, expected in [(1050,1690), (1090,1690), (1091,1790), (1300,1990), (2390,3390)]:
            price = quote({"1":cost})["1"]
            self.assertEqual(price, expected)
            self.assertEqual(sale_price(price), f"{expected//100}.9")
        self.assertEqual(money(1090), "10.90")
        self.assertEqual(sale_price(1650), "16.50")
        self.assertEqual(quote({"1":1050}, "1 19.9"), {"1":1990})
        with self.assertRaisesRegex(ValueError, "结尾"):
            quote({"1":1050}, "1 19.8")

    def test_ranges(self):
        for k,profit in zip([10,20,30,50,100,300,1000],[5,6,10,12,15,25,50]):
            self.assertEqual(bounds(k*100)[0],(k+profit)*100)
            self.assertGreater(bounds(k*100+1)[0],(k+profit)*100)
        self.assertEqual(quote({"1":1050}),{"1":1690})
        with self.assertRaises(ValueError):
            quote({"1":1050},"1 1")
        with self.assertRaises(ValueError):
            quote({"1":1,"3":999999})
        p = quote({"1":600,"3":1000,"5":1500,"10":2000})
        self.assertTrue(all(v%100==90 for v in p.values()))
        self.assertGreater(p["3"]*5,p["5"]*3)
