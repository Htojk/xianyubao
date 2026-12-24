from unittest import TestCase
from unittest.mock import Mock

from xianyubao.domain.classify import classify, groups


def offer(options, packs, axes=True):
    specs = [f"{color} / {pack}" for pack in packs for color in options]
    snap = dict(title="商品", specs=specs, offers={
        s:dict(price="4.50" if i%2 else "4.5",stock=str(i)) for i,s in enumerate(specs)})
    if axes:
        snap["dimensions"]={s:[["颜色",s.split(" / ")[0]],["包装规格",s.split(" / ")[1]]] for s in specs}
    return snap


def simulate(labels, difference="color"):
    m=Mock(cfg={"model":"test"})
    m.ask.return_value=dict(name="测试商品",mode="category",
                            items=[dict(id=i,group=g,difference=difference) for i,g in enumerate(labels)])
    return m


class Colors(TestCase):
    def test_old_snapshot_and_model_failure(self):
        colors="白色 黑色 浅橡木 象牙白 胡桃木 柚木 山毛榉 黄枫".split()
        snap=offer(colors,["25g/支，送工具+手套"],False)
        m=simulate(["修补膏"]*len(colors))
        for model in (None,m):
            result=classify(snap,model)
            self.assertEqual(len(groups(result["proposal"],snap["specs"])),1)
        facts=m.ask.call_args.args[1]
        self.assertEqual(facts["equal_price_ids"],[list(range(8))])
        self.assertNotIn("4.5",str(facts))
        m.ask.side_effect=ValueError
        result=classify(snap,m)
        self.assertIn("回退",result["origin"])
        self.assertEqual(len(groups(result["proposal"],snap["specs"])),1)

    def test_palette_over_eight_keeps_capacity(self):
        colors="海盐 晨雾 秋水 冬雪 暮光 流沙 奶茶 天空 夕阳 云朵".split()
        snap=offer(colors,["100ml","250ml"])
        m=simulate(["任意款"]*20)
        m.ask.return_value["mode"]="independent"
        result=classify(snap,m)
        self.assertEqual(m.ask.call_args.args[1]["dimensions"][0][0],["颜色","海盐"])
        self.assertEqual([len(g) for g in groups(result["proposal"],snap["specs"]).values()],[10,10])
        self.assertEqual([r["stock"] for r in result["proposal"]],list(map(str,range(20))))

    def test_model_can_correct_bad_axis_and_rule_stems(self):
        snap=offer(["保湿","清洁"],["100ml"])
        m=simulate(["保湿","清洁"],"product")
        self.assertEqual([r["group"] for r in classify(snap,m)["proposal"]],["保湿","清洁"])
        snap=dict(title="涂料",specs=["雾面白色","磨砂蓝色","哑光灰色"])
        m=simulate(["哑光系列"]*3)
        self.assertEqual([r["group"] for r in classify(snap,m)["proposal"]],["哑光系列"]*3)

    def test_product_with_color_suffix(self):
        specs=["方盘红色","圆盘红色","方盘白色","圆盘白色"]
        snap=dict(title="餐具",specs=specs,offers={s:dict(price="5") for s in specs})
        self.assertEqual([r["group"] for r in classify(snap)["proposal"]],["方盘","圆盘","方盘","圆盘"])

    def test_price_alone_does_not_merge_models(self):
        snap=offer(["A100","A200"],["标准包装"])
        self.assertEqual(len(groups(classify(snap)["proposal"],snap["specs"])),2)
