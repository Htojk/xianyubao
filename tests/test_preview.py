import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"]="offscreen"
from PySide6.QtCore import Qt, QPoint
from PySide6.QtGui import QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog
from xianyubao.ui.capture import CaptureView
from xianyubao.ui.preview import Canvas, spec_paths
from xianyubao.ui.review import SplitReview
from xianyubao.ui.shell import Desktop
from xianyubao.ui.style import STYLE


class PreviewTests(TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, LOCALAPPDATA=tmp.name)
        env.start()
        self.addCleanup(env.stop)
        self.path = Path(tmp.name)/"XianhuoTai"/"gallery"/("a"*64+".png")
        self.path.parent.mkdir(parents=True)
        pic = QPixmap(320,240)
        pic.fill(Qt.red)
        self.assertTrue(pic.save(str(self.path)))
        self.snap = dict(title="杯", specs=["红杯","蓝杯"],
            spec_images={"红杯":"https://img.example/a.jpg_sum.jpg"},
            gallery_cache={"https://img.example/a.jpg_.webp":"a"*64})

    def display(self, widget):
        self.addCleanup(widget.close)
        widget.setStyleSheet(STYLE)
        widget.resize(1040,720)
        widget.show()
        self.app.processEvents()
        return widget

    def click_icon(self, view, index):
        rect = view.visualRect(index)
        pos = QPoint(rect.left()+view.iconSize().width()//2, rect.center().y())
        QTest.mouseClick(view.viewport(), Qt.LeftButton, pos=pos)
        self.check_dialog(view)

    def check_dialog(self, widget):
        self.app.processEvents()
        dialog = next(d for d in widget.findChildren(QDialog) if d.isVisible())
        canvas = dialog.findChild(Canvas)
        self.assertEqual(canvas.photo.pixmap().width(),320)
        old = canvas.transform().m11()
        canvas.zoom(1)
        self.assertGreater(canvas.transform().m11(),old)
        QTest.keyClick(dialog, Qt.Key_Escape)
        self.assertFalse(dialog.isVisible())

    def test_capture(self):
        view = self.display(CaptureView())
        view.load(dict(snapshot=self.snap))
        self.click_icon(view.table, view.table.model().index(0,0))
        QTest.mouseClick(view.preview, Qt.LeftButton)
        self.check_dialog(view)
        view.table.setCurrentCell(1,0)
        self.assertFalse(view.preview.path)
        self.assertFalse(view.preview.pixmap())

    def test_review(self):
        view = self.display(SplitReview())
        view.load(dict(snapshot=self.snap,shop="",step=5,
                       proposal=[dict(spec=s,group=s) for s in self.snap["specs"]]))
        tree = view.tree
        parent = tree.topLevelItem(0)
        tree.setCurrentItem(tree.topLevelItem(1))
        self.click_icon(tree,tree.indexFromItem(parent))
        self.assertFalse(parent.isExpanded())
        self.assertEqual(tree.currentItem(),tree.topLevelItem(1))
        QTest.mouseClick(tree.viewport(), Qt.LeftButton, pos=tree.visualItemRect(parent).center())
        self.assertTrue(parent.isExpanded())
        self.click_icon(tree,tree.indexFromItem(parent.child(0)))

    def test_board_and_draft(self):
        window = self.display(Desktop(load=False))
        job = dict(id="s",source="123",step=10,auto=True,rev=1,title="测试",variant="红杯",
                   draft="草稿",snapshot=self.snap,images=[str(self.path)],members=[dict(spec="红杯")],
                   materials=[dict(path=str(self.path),spec="红杯",role="规格图")])
        window.loaded([job])
        window.board.cards[1].click()
        table = window.board.table
        self.click_icon(table,table.model().index(0,0))
        window.tasks.rebuild([job])
        window.show_page(1)
        self.app.processEvents()
        tasks = window.tasks
        tasks.editor.setPlainText("尚未保存")
        for strip in (tasks.thumbs,tasks.progress.materials.strip):
            if strip is not tasks.thumbs:
                tasks.progress.buttons[2].click()
            self.app.processEvents()
            QTest.mouseClick(strip.viewport(), Qt.LeftButton, pos=strip.visualItemRect(strip.item(0)).center())
            self.check_dialog(strip)
        self.assertEqual(tasks.editor.toPlainText(),"尚未保存")

    def test_thumb_fallback(self):
        self.path.unlink()
        thumb = self.path.parent.parent/"thumbs"/self.path.name
        thumb.parent.mkdir()
        thumb.touch()
        self.snap["thumbnails"]={self.snap["spec_images"]["红杯"]:"a"*64}
        self.assertEqual(spec_paths(self.snap),{"红杯":str(thumb)})
