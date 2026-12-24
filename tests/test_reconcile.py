from unittest import TestCase
from unittest.mock import Mock, patch
from xianyubao.workflow.reconcile import reconcile


class Binding(TestCase):
    def setUp(self):
        self.agent=Mock()
        self.agent.browser.blocked=False
        self.job=dict(id="one",step=10,draft="带有名称的商品描述和价格",seller={"opened":"2026-01-01"})
        self.agent.jobs.all.return_value=[self.job]
        self.agent.jobs.is_bound.return_value=False

    @patch("xianyubao.workflow.reconcile.detail_matches")
    @patch("xianyubao.workflow.reconcile.active_rows")
    def test_unique_only(self,rows,detail):
        row=("带有名称的商品描述","2026-03-04")
        rows.return_value={"123":row,"456":row}
        detail.return_value=["one"]
        self.assertEqual(reconcile(self.agent,"one"),[])
        rows.return_value={"123":row}
        detail.return_value=["one","two"]
        self.assertEqual(reconcile(self.agent,"one"),[])
        detail.return_value=["one"]
        self.job["seller"]["opened"]="2026-04-01"
        self.assertEqual(reconcile(self.agent,"one"),[])
        self.job["seller"]["opened"]="2026-01-01"
        self.agent.jobs.is_bound.return_value=True
        self.assertEqual(reconcile(self.agent,"one"),[])
        self.agent.save.assert_not_called()
        self.agent.jobs.is_bound.return_value=False
        self.assertEqual(reconcile(self.agent,"one"),["one"])
        self.assertEqual(self.agent.save.call_args.kwargs["item"],"123")
