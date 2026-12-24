from unittest import TestCase
from xianyubao.adapters.source import snapshot


class Dispatch(TestCase):
    def test_city(self):
        for text,city in [("浙江义乌送至北京","金华市"),("安徽合肥\n送至\n陕西西安","合肥市"),
                          ("发货地\n广东省\n东莞市","东莞市"),("发货地址：江苏苏州","苏州市"),
                          ("店铺地址广东广州\n产地杭州\n送至北京",""),
                          ("运费包邮\n送至陕西西安","")]:
            with self.subTest(text=text):
                self.assertEqual(snapshot("商品",text,[])["location"]["city"],city)
