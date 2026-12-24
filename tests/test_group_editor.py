import os
from unittest import TestCase
from unittest.mock import Mock, patch

os.environ["QT_QPA_PLATFORM"]="offscreen"
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox
from xianyubao.domain.classify import classify
from xianyubao.domain.sale import split
from xianyubao.ui.review import SplitReview


class GroupEditor(TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        specs = ["圆盘红色","方盘白色","圆盘白色"]
        snap = dict(title="盘子", specs=specs, offers={s:dict(price="5", stock="8",
                    minimum="1", shipping="0", sku=str(i)) for i,s in enumerate(specs)})
        self.job = dict(step=5, snapshot=snap, **classify(snap))
        self.w = SplitReview()
        self.addCleanup(self.w.close)
        self.w.load(self.job)
        self.w.resize(900, 550)
        self.w.show()
        self.app.processEvents()

    def drag(self, indices, target):
        tree = self.w.tree
        tree.expandAll()
        tree.clearSelection()
        for i in indices:
            self.w.items[i].setSelected(True)
        self.app.processEvents()
        event = Mock()
        event.source.return_value = tree
        event.position.return_value.toPoint.return_value = tree.visualItemRect(target).center()
        with patch("xianyubao.ui.group_tree.QDrag") as driver:
            def simulate(action):
                event.mimeData.return_value = driver.return_value.setMimeData.call_args.args[0]
                tree.dragEnterEvent(event)
                tree.dragMoveEvent(event)
                self.assertIs(tree.target, target)
                tree.dropEvent(event)
            driver.return_value.exec.side_effect = simulate
            tree.startDrag(Qt.MoveAction)
            event.accept.assert_called()

    def test_edit_and_confirm(self):
        w = self.w
        with patch.object(QInputDialog,"getText",side_effect=[("临时",True),("精选",True)]):
            w.create_group()
            self.assertEqual(w.parents["临时"].childCount(),0)
            self.assertIn("2 条链接",w.summary.text())
            w.rename()
        w.items[0].setText(1,"6.50")
        self.drag([0,1], w.parents["精选"])
        self.assertEqual(w.parents["精选"].childCount(),2)
        w.query.setText("方盘")
        w.find_next()
        self.assertIs(w.tree.currentItem(),w.items[1])
        with patch.object(QMessageBox,"question",return_value=QMessageBox.Yes):
            w.delete_group()
        self.assertEqual(w.parents[""].childCount(),2)
        self.drag([0],w.items[2])
        rows = w.values()
        self.assertEqual([r["sku"] for r in rows],["0","1","2"])
        self.assertEqual(rows[0]["price"],"6.50")
        self.assertEqual([r["group"] for r in rows],["圆盘","","圆盘"])
        self.assertEqual(len(split(self.job,rows,"店铺")["products"]["圆盘"]["members"]),2)

    def test_empty_and_readonly(self):
        w = self.w
        w.load(dict(self.job,empty_groups=["备选"]))
        w.tree.setCurrentItem(w.parents["备选"])
        w.delete_group()
        self.assertNotIn("备选",w.parents)
        w.load(dict(self.job,step=7,members=w.values()))
        self.assertFalse(w.tree.dragEnabled())
        self.assertTrue(all(b.isHidden() for b in w.manage))
