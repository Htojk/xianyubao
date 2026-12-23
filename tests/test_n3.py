import unittest
from xianyubao.adapters.source import snapshot


class Capture(unittest.TestCase):
    def test_examples(self):
        for text in ("¥6\n库存10", "颜色红 ¥6\n颜色蓝 ¥8\n运费3", "3件起 ¥5\n库存30"):
            result = snapshot("商品", text, ["a", "a", "b"])
            self.assertEqual(result["photos"], ["a", "b"])
            self.assertEqual(result["evidence"], text.splitlines())
