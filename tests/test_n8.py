import unittest
from xianyubao.domain.quotes import quote, bounds


class Quote(unittest.TestCase):
    def test_ranges(self):
        for k,profit in zip([10,20,30,50,100,300,1000],[5,6,10,12,15,25,50]):
            self.assertEqual(bounds(k*100)[0],(k+profit)*100)
            self.assertGreater(bounds(k*100+1)[0],(k+profit)*100)
        self.assertEqual(quote({"1":1050}),{"1":1650})
        with self.assertRaises(ValueError):
            quote({"1":1050},"1 1")
        with self.assertRaises(ValueError):
            quote({"1":1,"3":999999})
        p = quote({"1":600,"3":1000,"5":1500,"10":2000})
        self.assertGreater(p["3"]*5,p["5"]*3)
