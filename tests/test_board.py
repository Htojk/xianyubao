import os
from unittest import TestCase

os.environ["QT_QPA_PLATFORM"]="offscreen"
from PySide6.QtWidgets import QApplication
from xianyubao.ui.shell import Desktop


class BoardTests(TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        self.w = Desktop(load=False)
        self.addCleanup(self.w.close)

    def test_counts_and_navigation(self):
        sold = dict(id="abc",step=19,source="123",title="印泥",shop="文具",
                    variant="青花",prices={"1":1690},costs={"1":980},item="777",
                    terms="成都",sku="42",listing="https://www.goofish.com/item?id=777",url="source")
        jobs = [sold,dict(sold,id="p",step=0),dict(sold,id="a",step=2),
                dict(sold,id="b",step=17)]
        self.w.tasks.jobs=jobs
        self.w.tasks.listing.addItems([j["id"] for j in jobs])
        self.w.loaded(jobs)
        b=self.w.board
        self.assertEqual([n.text() for n in b.counters],["1","1","1"])
        self.assertEqual(b.table.item(0,4).text(),"¥ 16.9")
        b.search.setText("unknown")
        self.assertEqual(b.table.rowCount(),0)
        b.cards[2].click()
        self.assertEqual(b.rows[0]["id"],"b")
        b.cards[0].click()
        b.table.cellWidget(0,5).click()
        self.assertEqual(self.w.stack.currentWidget(), self.w.tasks)
        self.assertIn("SKU 42",self.w.tasks.editor.toPlainText())
        b.create.emit()
        self.assertEqual(self.w.stack.currentWidget(),self.w.importer)

    def test_current_offer(self):
        from unittest.mock import Mock
        sent=[]
        self.w.tasks.send=sent.append
        self.w.show_page(3)
        panel=self.w.browser
        panel.start.click()
        self.assertFalse(sent)
        panel.child=Mock()
        panel.child.caption.return_value="商品 - Google Chrome for Testing"
        panel.start.click()
        self.assertEqual(sent,[dict(action="start_current",caption=panel.child.caption())])
        self.w.tasks.busy_changed.emit(True)
        self.assertFalse(panel.start.isEnabled())
        self.w.tasks.offer_selected.emit()
        self.assertEqual(self.w.stack.currentWidget(),self.w.tasks)

    def test_settings(self):
        sent=[]
        self.w.tasks.send=sent.append
        self.w.settings.click()
        for btn in self.w.accounts.actions:
            btn.click()
            self.w.tasks.notice.emit("已打开")
        self.assertEqual(sent,[{"action":"login1688"},{"action":"loginGoofish"},{"action":"seller_login"}])
        self.w.accounts.close()
