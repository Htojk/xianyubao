import os
from unittest import TestCase
from unittest.mock import patch
os.environ["QT_QPA_PLATFORM"]="offscreen"
from PySide6.QtWidgets import QApplication,QMessageBox
from xianyubao.ui.shell import Desktop


class ProgressTests(TestCase):
    def setUp(self):
        self.app=QApplication.instance() or QApplication([])
        self.w=Desktop(load=False)
        self.addCleanup(self.w.close)
        self.t=self.w.tasks
        self.jobs=[dict(id="a",source="11",step=0,title="印泥",rev=3),
                   dict(id="a-0",parent="a",source="11",step=12,title="青花",rev=4,draft="正文"),
                   dict(id="a-1",parent="a",source="11",step=13,title="粉青",rev=5,draft="样稿"),
                   dict(id="b",source="22",step=2,rev=2)]
        self.t.rebuild(self.jobs)
        self.w.loaded(self.jobs)

    def test_progress(self):
        t=self.t
        self.assertEqual(t.listing.count(),2)
        self.assertEqual(self.w.board.counters[1].text(),"2")
        self.assertEqual(t.current()["id"],"a-1")
        t.progress.buttons[3].click()
        self.assertIn("样稿",t.progress.detail.toPlainText())
        t.progress.products.setCurrentIndex(0)
        self.assertEqual(t.current()["id"],"a-0")
        t.listing.setCurrentRow(1)
        self.assertEqual(t.current()["id"],"b")
        t.search.setText("青花")
        t.lookup()
        self.assertEqual(t.current()["id"],"a-0")

    def test_remove(self):
        sent=[]
        self.t.send=sent.append
        with patch.object(QMessageBox,"question",return_value=QMessageBox.No):
            self.t.progress.confirm_remove()
        self.assertFalse(sent)
        with patch.object(QMessageBox,"question",return_value=QMessageBox.Yes):
            self.t.progress.confirm_remove()
        self.assertEqual(sent[0]["versions"],{"a":3,"a-0":4,"a-1":5})
        self.jobs[1].update(step=16)
        self.t.rebuild(self.jobs)
        self.assertFalse(self.t.progress.remove.isEnabled())
