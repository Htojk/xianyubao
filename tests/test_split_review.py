import os
from unittest import TestCase
from unittest.mock import Mock, patch

os.environ["QT_QPA_PLATFORM"]="offscreen"
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QInputDialog
from xianyubao.domain.classify import classify, groups
from xianyubao.domain.sale import split
from xianyubao.ui.review import SplitReview


class Cluster(TestCase):
    def test_serial_and_embedded_color(self):
        specs = ["T-12-1 收纳盒【白色】opp", "T-12-2收纳盒【黑色】OPP",
                 "T-12-3收纳盒【白色】裸装", "T-12-4收纳盒【黑色】裸装"]
        snap = dict(title="收纳盒", specs=specs, offers={s:dict(price="6") for s in specs})
        rows = classify(snap)["proposal"]
        self.assertEqual([r["group"] for r in rows],
                         ["T-12 收纳盒 OPP"]*2 + ["T-12 收纳盒 裸装"]*2)
        self.assertEqual([r["spec"] for r in rows], specs)
        for other in ["T-13-2收纳盒【黑色】opp", "T-12-2工具箱【黑色】opp",
                      "T-12-2收纳盒【白色】opp"]:
            rows = classify(dict(snap, specs=[specs[0],other],
                                 offers={other:dict(price="6"), **snap["offers"]}))["proposal"]
            self.assertNotEqual(rows[0]["group"], rows[1]["group"])

    def test_sets(self):
        cases = {
            "经典礼盒款-六件套": ["经典礼盒款-六件套难度一", "经典礼盒款-六件套难度二"],
            "经典礼盒款-九件套": ["经典礼盒款-九件套难度一入门"],
            "彩盒装全套36件套": ["彩盒装全套36件套+说明书+视频"],
            "【初学试玩装】": ["【初学试玩装】孔明锁三件套入门款"],
            "【实惠6件套】": ["【实惠6件套】难度一 送图解"],
            "【升级9件套】": ["推荐难度一 【升级9件套】送图解", "超值难度二 【升级9件套】送图解"],
            "竹盒全套36件套": ["竹盒全套36件套 (适合各年龄)"],
            "十二件套【精美礼盒装】": ["十二件套入门款【精美礼盒装】", "十二件套高阶款【精美礼盒装】"],
            "鲁班锁9件套+1个魔方": ["鲁班锁9件套+1个魔方"],
        }
        specs = sum(cases.values(), [])
        model = Mock(cfg={"model":"fixture"})
        model.ask.return_value = dict(name="益智锁",mode="category",
                                      items=[dict(id=i,group="全部") for i in range(len(specs))])
        result = classify(dict(title="益智锁", specs=specs), model)
        model.ask.assert_called_once()
        self.assertEqual({name:[r["spec"] for r in rows] for name, rows in
                          groups(result["proposal"], specs).items()}, cases)

    def test_other_categories(self):
        cases = [
            ("卫衣",["圆领-白色-S","圆领-黑色-XL","连帽 红色 M","连帽 蓝色 L"],["圆领","连帽"]),
            ("收纳",["抽屉盒 ２个装 白色","抽屉盒 2个装 蓝色","抽屉盒 4个装 白色","抽屉盒 4个装 蓝色"],
             ["抽屉盒2个装","抽屉盒4个装"]),
            ("中性笔",["磨砂款/黑色","磨砂款/蓝色","透明款/黑色","透明款/蓝色"],["磨砂款","透明款"]),
            ("配件",["A100-白色","A100-蓝色","A200-白色","A200-蓝色"],["A100","A200"]),
            ("清洁用品",["【2件套】抹布 红色","【2件套】抹布 绿色","【2件套】刷子 红色","【2件套】刷子 蓝色"],
             ["【2件套】抹布","【2件套】刷子"]),
            ("餐具",["简约款/方盘","简约款/圆盘","复古款/方盘","复古款/圆盘"],["简约款","复古款"]),
        ]
        for title,specs,names in cases:
            with self.subTest(title=title):
                data = classify(dict(title=title,specs=specs))
                self.assertEqual([r["group"] for r in data["proposal"]], [n for n in names for _ in range(2)])
                self.assertEqual([r["spec"] for r in data["proposal"]], specs)

    def test_mixed(self):
        model = Mock(cfg={"model":"fixture"})
        model.ask.return_value = dict(name="玩具", items=[dict(id=i,group=g) for i,g in enumerate(["六件礼盒","九件礼盒","积木"])])
        snap = dict(title="玩具",specs=["礼盒六件套","礼盒九件套","木制积木"])
        self.assertEqual([r["group"] for r in classify(snap,model)["proposal"]],["六件礼盒","九件礼盒","积木"])
        self.assertEqual(set(model.ask.call_args.args[1]), {"title","specs"})
        model.ask.return_value["items"][1]["id"] = 0
        self.assertIn("回退",classify(snap,model)["origin"])
        snap["specs"]=["青花 6cm","青花 7cm","粉青 6cm","粉青 8cm"]
        self.assertEqual([r["group"] for r in classify(snap)["proposal"]],["青花","青花","粉青","粉青"])


class Review(TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        specs = ["甲六件套难度一","乙九件套","甲六件套难度二"]
        self.snap = dict(title="积木",specs=specs,offers={s:dict(price="5",stock="4",minimum="1",shipping="0") for s in specs})
        self.job = dict(step=5,snapshot=self.snap,**classify(self.snap))
        self.w = SplitReview()
        self.addCleanup(self.w.close)
        self.w.load(self.job)

    def test_adjust_and_confirm(self):
        w = self.w
        tree = w.tree
        self.assertEqual(tree.topLevelItemCount(), 2)
        w.resize(800, 500)
        w.show()
        self.app.processEvents()
        parent = tree.topLevelItem(0)
        QTest.mouseClick(tree.viewport(),Qt.LeftButton,pos=tree.visualItemRect(parent).center())
        self.assertTrue(parent.isExpanded())
        self.assertEqual(parent.childCount(),2)
        item = parent.child(1)
        tree.setCurrentItem(item)
        item.setText(1,"9.50")
        self.assertEqual(parent.text(1),"5.00–9.50")
        with patch.object(QInputDialog,"getItem",return_value=("乙九件套", True)):
            w.move()
        self.assertEqual(w.values()[2]["price"],"9.50")
        self.assertEqual(w.values()[2]["group"],"乙九件套")
        tree.setCurrentItem(w.items[0])
        w.exclude()
        self.assertEqual(w.values()[0]["group"],"")
        self.assertEqual([r["spec"] for r in w.values()],self.snap["specs"])
        w.assign([0],"新产品")
        result = split(self.job,w.values(),"测试")
        self.assertEqual(list(result["products"]),["新产品","乙九件套"])
        history = SplitReview(history=True)
        self.addCleanup(history.close)
        history.load(result)
        self.assertIn("新产品",history.parents)
        history.preview.click()
        self.assertIn("甲六件套",history.parents)
        history.preview.click()
        self.assertIn("新产品",history.parents)
        history.assign([0],"禁止修改")
        self.assertNotIn("禁止修改",history.parents)
