import unittest
from xianyubao.domain.cost import costs


class Cost(unittest.TestCase):
    def test_cost(self):
        self.assertEqual(costs("四川 1 10\n1 6 4 0.5"), {"1":1050})
        for row in ("北京 2 3\n1 1 0 0", "北京 1 0\n1 2 3 0","北京 1 8\n1 1"):
            with self.assertRaises(ValueError):
                costs(row)
