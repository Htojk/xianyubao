from unittest import TestCase
from xianyubao.adapters.publish import verify


class Form(TestCase):
    def test_fill(self):
        job = dict(images=["a"],prices={"1":100},draft="x")
        values = dict(price="1",body="x")
        verify(values,job,1,False)
        for count,missing,price in [(0,False,"1"),(1,True,"1"),(1,False,"2")]:
            with self.assertRaises(ValueError):
                verify(dict(values,price=price),job,count,missing)
