import os
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"]="offscreen"
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from xianyubao.ui.shell import Desktop


class ImportToBoard(TestCase):
    def test_import_and_reload(self):
        app=QApplication.instance() or QApplication([])
        with TemporaryDirectory() as tmp, patch.dict(os.environ,LOCALAPPDATA=tmp):
            w=Desktop()
            try:
                send=w.tasks.send
                calls=[]
                def local(req):
                    calls.append(req)
                    send({} if req.get("action")=="start" else req)
                w.tasks.send=local
                w.board.create.emit()
                w.importer.links.setPlainText("https://detail.1688.com/offer/321.html")
                w.importer.button.click()
                for _ in range(400):
                    if w.stack.currentIndex()==1 and w.tasks.isEnabled():
                        break
                    QTest.qWait(50)
                self.assertEqual(w.stack.currentIndex(),1)
                self.assertTrue(any(r.get("action")=="start" for r in calls))
                self.assertEqual(w.tasks.current()["source"],"321")
                self.assertEqual([c.text() for c in w.board.counters],["0","1","0"])
                w.nav[0].click()
                w.board.cards[1].click()
                self.assertEqual(w.board.table.rowCount(),1)
            finally:
                w.close()
                app.processEvents()
