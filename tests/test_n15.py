from unittest import TestCase
from unittest.mock import Mock
from xianyubao.workflow.steps import advance


class Manual(TestCase):
    def test_no_click(self):
        browser=Mock()
        jobs=Mock()
        advance(dict(step=15,attempt="x"),{},browser,jobs)
        self.assertEqual(browser.mock_calls,[])
        self.assertEqual(jobs.save.call_args.args[0]["step"],16)
