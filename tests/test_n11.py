from unittest import TestCase
from unittest.mock import Mock, patch
from xianyubao.workflow.steps import advance


class Check(TestCase):
    def test_change(self):
        jobs = Mock()
        j = dict(step=11,snapshot=dict(evidence=["¥1"]),recheck=True,url="url",draft="a")
        browser = Mock(pages={"url":Mock()})
        browser.pages["url"].is_closed.return_value=False
        with patch("xianyubao.adapters.source.collect",return_value=dict(evidence=["¥2"])):
            advance(j,dict(confirm=True),browser,jobs)
        self.assertEqual(jobs.save.call_args.args[0]["step"],7)
