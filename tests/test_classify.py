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

    def test_config(self):
        with tempfile.TemporaryDirectory() as d:
            m=Model(Path(d))
            req=dict(enabled=True,model="local",base="http://localhost:8888/v1",key="dummy-key")
            m.configure(req)
            self.assertNotIn("dummy-key",m.path.read_text())
            self.assertTrue(Model(Path(d)).public()["has_key"])
            m.configure(dict(req,base="https://example.org/v1",key=""))
            self.assertFalse(m.public()["has_key"])
