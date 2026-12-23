from unittest import TestCase
from xianyubao.domain.item import confirm_item


class Details(TestCase):
    def test_conflict(self):
        job=dict(account="卖家甲",variant="青花",title="印泥")
        confirm_item(job,"卖家甲 青花 印泥")
        with self.assertRaises(ValueError):
            confirm_item(job,"卖家乙 青花 印泥")
