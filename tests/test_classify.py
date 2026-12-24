import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock
from xianyubao.adapters.model import Model
from xianyubao.domain.classify import classify,groups


class Classify(TestCase):
    def test_model_groups(self):
        m=Mock(cfg={"model":"demo"})
        m.ask.return_value={"name":"印泥","items":[dict(id=i,group=g)
                         for i,g in enumerate(["青花","青花","粉青",""])]}
        s=dict(title="批发印泥",specs=["蓝大","蓝小","粉","印泥油"])
        result=classify(s,m)
        self.assertEqual(len(groups(result["proposal"],s["specs"])),2)
        m.ask.return_value["items"].pop()
        self.assertIn("回退",classify(s,m)["origin"])

    def test_model_can_override_pack_color_and_exclusion(self):
        specs = ["基础六件套", "升级九件套", "配件", "红色", "黄色"]
        snap = dict(title="组合", specs=specs)
        labels = ["套装可选", "套装可选", "单买配件", "基础版", "特别版"]
        model = Mock(cfg={"model": "test"})
        model.ask.return_value = dict(name="组合", mode="category",
            items=[dict(id=i, group=name, difference="product") for i,name in enumerate(labels)])
        result = classify(snap, model)
        self.assertEqual([r["group"] for r in result["proposal"]], labels)
        self.assertIn("模型主导", result["origin"])
        self.assertIn("rule_hints", model.ask.call_args.args[1])
        model.ask.return_value["items"][0]["group"] = "已排除"
        self.assertEqual(classify(snap, model)["proposal"], classify(snap)["proposal"])

    def test_config(self):
        with tempfile.TemporaryDirectory() as d:
            m=Model(Path(d))
            req=dict(enabled=True,model="local",base="http://localhost:8888/v1",key="dummy-key")
            m.configure(req)
            self.assertNotIn("dummy-key",m.path.read_text())
            self.assertTrue(Model(Path(d)).public()["has_key"])
            m.configure(dict(req,base="https://example.org/v1",key=""))
            self.assertFalse(m.public()["has_key"])
