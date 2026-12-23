import os
import tempfile
import unittest
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from xianyubao.ui.import_window import QApplication, ImportWindow


class WindowTests(unittest.TestCase):
    def test_submit(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, LOCALAPPDATA=tmp):
            window = ImportWindow()
            window.button.click()
            self.assertIn("粘贴", window.message.text())
            window.links.setPlainText("https://m.1688.com/offer/321.html\n错误")
            for label in ("已入队", "已在队列"):
                window.button.click()
                self.assertTrue(window.process.waitForFinished(20000))
                app.processEvents()
                self.assertEqual(window.table.item(0, 1).text(), label)
                self.assertEqual(window.table.item(1, 1).text(), "链接无效")
            window.close()
