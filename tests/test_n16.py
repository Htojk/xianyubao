from unittest import TestCase
from xianyubao.domain.item import item_id


class Item(TestCase):
    def test_links(self):
        self.assertEqual(item_id("分享 https://www.goofish.com/item?id=12&x=3"),"12")
        for bad in ["https://evil.com/item?id=1","https://goofish.com/item?id=1&id=2","商品123"]:
            with self.assertRaises(ValueError):
                item_id(bad)
