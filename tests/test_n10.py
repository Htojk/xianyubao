import os
for key in ("LANGSMITH_TRACING","LANGCHAIN_TRACING","LANGCHAIN_TRACING_V2"):
    os.environ[key]="false"

from unittest import TestCase
from unittest.mock import Mock
from xianyubao.workflow.steps import advance


class Review(TestCase):
    def test_return(self):
        jobs = Mock()
        advance(dict(step=10),dict(confirm=False,text="保留"),None,jobs)
        self.assertEqual(jobs.save.call_args.args[0]["step"],6)
