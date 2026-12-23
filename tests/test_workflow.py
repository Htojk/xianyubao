import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from xianyubao.worker.demo import IMPORT, LISTING, config, demo_graph


class GraphTests(unittest.TestCase):
    def test_isolated_resume_after_reopen(self):
        with TemporaryDirectory() as folder:
            path = str(Path(folder) / "test.sqlite")
            with SqliteSaver.from_conn_string(path) as db:
                root = demo_graph(IMPORT, db).invoke({"task_id": "root"}, config("root"))
                self.assertEqual(root["trace"], list(IMPORT))
                graph = demo_graph(LISTING, db)
                for key in root["group_ids"]:
                    event = graph.invoke({"task_id": key, "group_id": key}, config(key))
                    self.assertTrue(event["__interrupt__"])
            with SqliteSaver.from_conn_string(path) as db:
                graph = demo_graph(LISTING, db)
                a = graph.invoke(Command(resume="ok"), config("A"))
                self.assertEqual(a["trace"][-1], "save_mapping")
                self.assertNotIn("reconcile_link", a["trace"])
                self.assertEqual(graph.get_state(config("B")).next, ("approve_publish",))
                b = graph.invoke(Command(resume="ok"), config("B"))
                self.assertTrue(b["__interrupt__"])
                self.assertNotIn("save_mapping", b["trace"])
                b = graph.invoke(Command(resume="confirmed"), config("B"))
                self.assertEqual(b["trace"], list(LISTING))

    def test_cancel(self):
        with SqliteSaver.from_conn_string(":memory:") as db:
            graph = demo_graph(LISTING, db)
            graph.invoke({"group_id": "C"}, config("C"))
            result = graph.invoke(Command(resume="cancel"), config("C"))
            self.assertNotIn("reserve_attempt", result["trace"])
