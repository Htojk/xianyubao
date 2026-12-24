from unittest import TestCase

from xianyubao.adapters.source import snapshot
from xianyubao.domain.copy import pricing
from xianyubao.domain.freight import displayed, freight
from xianyubao.domain.sale import recover_estimates, split


class Freight(TestCase):
    def test_evidence(self):
        for text, expected in [
            ("运费¥3.5起\n退货包运费\n运费￥3.50起","3.5起"),
            ("运费\n￥\n3.5\n起","3.5起"),("运费 ¥6\n起","6起"),
            ("快递费： 4.50 元","4.5"),("包邮\n退货包运费","0"),
            ("退货包运费\n满100元包邮",""),("运费3元\n运费6元",""),
            ("运费3元起\n包邮",""),("运费¥3-8元","")]:
            with self.subTest(text=text):
                self.assertEqual(displayed(snapshot("商品",text,[])),expected)
        self.assertEqual(freight([]),"")

    def test_estimates_and_overrides(self):
        job=dict(snapshot=dict(specs=["白色"],evidence=["运费¥3.5起"]))
        row=dict(group="商品",spec="白色",minimum="1",stock="5",price="4.5",shipping="")
        def product(**changes):
            return split(job,[dict(row,**changes)],"店",draft_only=True)["products"]["商品"]
        preview=product()
        self.assertEqual(preview["costs"],{"1":800})
        self.assertEqual(pricing(preview),"白色 预估13.9元")
        with self.assertRaises(ValueError):
            split(job,[dict(row,shipping="3.5起")],"店")
        self.assertEqual(pricing(product(shipping="5")),"白色 14.9元")
        self.assertEqual(pricing(product(edited_fee=True)),"白色 待核价")
        self.assertEqual(pricing(product(stock="0")),"白色 待核价")
        old=dict(job,members=[dict(row,sale=None,pending="采购条件不全")])
        recovered=recover_estimates(old)
        self.assertEqual(pricing(recovered),pricing(preview))
        self.assertNotIn("待核价",recovered["terms"])
        self.assertIsNone(old["members"][0]["sale"])
