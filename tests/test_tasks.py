import os
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"]="offscreen"
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from xianyubao.ui.tasks import Tasks
from xianyubao.adapters.imports import persist


class Queue(TestCase):
    def test_login_does_not_require_task_or_save_edits(self):
        app=QApplication.instance() or QApplication([])
        tasks=Tasks()
        sent=[]
        tasks.send=sent.append
        tasks.editor.setPlainText("未提交的修改")
        tasks.login.click()
        self.assertEqual(sent,[{"action":"login1688"}])
        self.assertEqual(tasks.editor.toPlainText(),"未提交的修改")
        tasks.close()
        app.processEvents()

    def test_worker(self):
        app=QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,LOCALAPPDATA=tmp):
            path=Path(tmp)/"XianhuoTai/data.sqlite"
            persist(path,"batch",[dict(line=1,source="123",url="https://detail.1688.com/offer/123.html")])
            tasks=Tasks()
            try:
                tasks.refresh.click()
                for _ in range(300):
                    if tasks.isEnabled():
                        break
                    QTest.qWait(50)
                self.assertEqual(tasks.current()["step"],2)
                self.assertTrue(tasks.ok.isEnabled())
                job=tasks.current()
                tasks.send(dict(id=job["id"],rev=job["rev"],confirm=True))
                for _ in range(100):
                    if tasks.isEnabled():
                        break
                    QTest.qWait(50)
                self.assertIn("会话已关闭",tasks.info.text())
                self.assertEqual(tasks.current()["step"],2)
            finally:
                tasks.proc.closeWriteChannel()
                tasks.proc.waitForFinished(5000)
                tasks.close()
                app.processEvents()
