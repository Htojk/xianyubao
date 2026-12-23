import unittest
from xianyubao.adapters.source import snapshot


class Capture(unittest.TestCase):
    def test_ink(self):
        from xianyubao.domain.variants import group
        result = snapshot("印泥","规格\n青花6CM、青花7CM、蓖麻油（印泥油）\n¥\n6.90",[])
        self.assertIn("¥6.90", result["evidence"])
        data = group("印泥\n测试店铺\n"+"\n".join(result["specs"]))
        self.assertEqual(len(data["variants"]),2)

    def test_examples(self):
        for text in ("¥6\n库存10", "颜色红 ¥6\n颜色蓝 ¥8\n运费3", "3件起 ¥5\n库存30"):
            result = snapshot("商品", text, ["a", "a", "b"])
            self.assertEqual(result["photos"], ["a", "b"])
            self.assertEqual(result["evidence"], text.splitlines())
