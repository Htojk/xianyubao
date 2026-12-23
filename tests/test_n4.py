import unittest
from xianyubao.domain.variants import group


class Variants(unittest.TestCase):
    def test_group(self):
        g = group("印章\n文具店\n补充液\n红色|12\n规格9")
        self.assertEqual(g["variants"], {"红色":"12"})
        with self.assertRaises(ValueError):
            group("印章\n文具店\n规格1")
