from unittest import TestCase
from unittest.mock import Mock
from xianyubao.adapters.publish import approve


class Approval(TestCase):
    def test_account(self):
        page=Mock()
        page.locator.return_value.inner_text.return_value="账户甲"
        with self.assertRaises(ValueError):
            approve(page,"账户乙")
        self.assertIn("approved_at", approve(page,"账户甲"))
