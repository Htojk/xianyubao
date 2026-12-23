from unittest import TestCase
from unittest.mock import Mock
from xianyubao.domain.sale import split,draft


class Sales(TestCase):
    def test_each_price(self):
        rows=[dict(group="印泥",spec=name,minimum="1",stock="8",shipping="3",price=str(p))
              for name,p in [("红",4),("蓝",8)]]
        source=dict(snapshot={"specs":["红","蓝"]})
        j=split(source,rows,"shop")["products"]["印泥"]
        self.assertEqual(j["prices"],{"1":1200})
        model=Mock()
        model.ask.return_value=dict(question="怎么选",guide="看颜色",description="红蓝",note="包邮")
        copy,how=draft(j,model)
        self.assertIn("模板",how)
        self.assertIn("红 12.00元\n蓝 17.00元",copy)
        rows[0]["shipping"]=""
        with self.assertRaises(ValueError):
            split(source,rows,"shop")
