import os
from unittest import TestCase
from unittest.mock import Mock, patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PySide6.QtWidgets import QApplication

from xianyubao.domain.copy import compose, pricing, review
from xianyubao.domain.sale import draft
from xianyubao.ui.shell import Desktop


def product(name="六件套", key="p-0"):
    members = [dict(spec=name+"难度"+level,sale=1690,price="秘密成本") for level in ("一","二")]
    job = dict(id=key,source="123",parent="p",rev=1,step=10,auto=True,title=name,
               snapshot=dict(title="鲁班锁全系列"),members=members,materials=[{}])
    return dict(job,draft=compose(job))


class CopyTests(TestCase):
    def test_model(self):
        job=product()
        model=Mock()
        fields=dict(headline="鲁班锁六件套",question="第一次玩从哪档开始？",
                    guide="想试试可以先看难度一。",selling="六件套有两档难度，和朋友轮流拆解，再试着装回去。",
                    note="看好款式可以留言。")
        model.ask.return_value=fields
        text,writer=draft(job,model)
        self.assertEqual(writer,"模型草稿")
        self.assertEqual(text.split("\n\n")[1:3],[fields["selling"],pricing(job)])
        prompt,facts=model.ask.call_args.args
        self.assertIn("selling",prompt)
        self.assertEqual(set(facts),{"title","source","specs"})
        self.assertNotIn("秘密成本",str(facts))
        for tail in ("九件套","清仓包邮","配有视频","适合12岁","原价99元","助眠"):
            model.ask.return_value=dict(fields,selling=fields["selling"]+tail)
            text,writer=draft(job,model)
            self.assertIn("模板",writer)
            self.assertNotIn(tail,text)
            self.assertIn("六件套",text.split("\n\n")[1])

    def test_group_specific(self):
        a,b=product(),product("九件套")
        self.assertNotIn("九件套",a["draft"])
        self.assertNotIn("六件套",b["draft"])
        single=product("彩盒装")
        single["members"]=[dict(spec="彩盒装+说明书+图解",sale=None)]
        text=compose(single)
        self.assertIn("图解",text.split("\n\n")[1])
        self.assertNotIn("视频",text)
        self.assertIn("待核价",text)
        self.assertEqual(len(text.split("\n\n")),4)

    def test_edit_switch_save(self):
        app=QApplication.instance() or QApplication([])
        win=Desktop(load=False)
        self.addCleanup(win.close)
        t=win.tasks
        t.rebuild([dict(id="p",source="123",step=0,rev=1),product(),product("九件套","p-1")])
        win.show_page(1)
        app.processEvents()
        w=t.copy_review
        self.assertFalse(w.isHidden())
        w.fields[1].setPlainText("六件套测试卖点")
        self.assertIn("六件套测试卖点",w.preview.toPlainText())
        t.progress.products.setCurrentIndex(1)
        self.assertIn("九件套",w.fields[1].toPlainText())
        t.progress.products.setCurrentIndex(0)
        self.assertEqual(w.fields[1].toPlainText(),"六件套测试卖点")
        with patch("xianyubao.ui.copy_review.QApplication") as gui:
            w.copy.click()
            gui.clipboard().setText.assert_called_once_with(w.text())
        sent=[]
        t.send=sent.append
        t.submit(True)
        self.assertEqual(sent[0]["action"],"save_draft")
        self.assertEqual(review(product(),sent[0]["text"]),w.preview.toPlainText())
        self.assertEqual(w.preview.toPlainText().count("16.9元"),2)
        w.fields[1].clear()
        t.submit(True)
        self.assertEqual(len(sent),1)
        self.assertFalse(w.copy.isEnabled())
