import os
from unittest import TestCase
from unittest.mock import Mock, patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PySide6.QtWidgets import QApplication

from xianyubao.domain.copy import assemble, compose, old_pricing, pricing, review
from xianyubao.domain.sale import draft
from xianyubao.domain.listing_copy import STYLES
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
        fields=dict(headline="鲁班锁六件套 动手拆解复原",need="周末在家想找点能一起玩的。",solution="可以两个人轮流拆解，再交换复原。",
                    guide="想试试可以先看难度一。",selling="六件套有两档难度，和朋友轮流拆解，再试着装回去。",
                    note="看好款式可以留言。")
        model.ask.return_value=fields
        text,writer=draft(job,model)
        self.assertIn("模型草稿",writer)
        self.assertEqual(text.split("\n\n")[1:3],[fields["selling"]+fields["guide"],pricing(job)])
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

        for change in ({"headline":"经典礼盒六件套"},{"headline":"鲁班锁"},
                       {"need":"六件套怎么选？"},{"solution":"先看规格，再选款式。"}):
            model.ask.return_value=dict(fields,**change)
            text,writer=draft(job,model)
            self.assertIn("模板",writer)
            self.assertTrue(text.startswith("鲁班锁 六件套"))

    def test_random_style_per_generation(self):
        job=product()
        model=Mock()
        model.ask.return_value=None
        with patch("xianyubao.domain.listing_copy.choice",side_effect=list(STYLES)) as choose:
            copies=[draft(job,model) for _ in STYLES]
        self.assertEqual(choose.call_count,3)
        self.assertEqual(len({text.splitlines()[1] for text,_ in copies}),3)
        for style,(text,writer),call in zip(STYLES,copies,model.ask.call_args_list):
            self.assertIn(style,writer)
            self.assertIn(STYLES[style],call.args[0])
            opening,pitch,prices,_=text.split("\n\n")
            title,need,solution=opening.splitlines()
            self.assertIn("鲁班锁",title)
            self.assertIn("六件套",title)
            self.assertNotRegex(need+solution,"选|规格|款式")
            self.assertIn("难度一",pitch)
            self.assertEqual(prices,pricing(job))

    def test_storage_box(self):
        job=product("透明款")
        job["snapshot"]["title"]="桌面收纳盒"
        opening=compose(job).split("\n\n")[0]
        self.assertTrue(opening.startswith("收纳盒 透明款"))
        self.assertIn("桌",opening)
        self.assertNotIn("鲁班锁",opening)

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

    def test_short_copy_and_old_estimates(self):
        job=product()
        job["members"]=[dict(spec=f"色号{i} / 100ml，送刷子",sale=1390,estimated=True)
                        for i in range(8)]
        text=assemble(job,("商品标题"*12,"需求"*40,"用法"*50,"卖点"*80,"提醒"*45))
        self.assertLess(len(text),350)
        self.assertEqual(text.count("13.9元"),1)
        self.assertNotIn("预估",text)
        for i in range(8):
            self.assertIn(f"色号{i}",text)
        job["draft"]=text.replace(pricing(job),old_pricing(job))
        self.assertEqual(review(job,job["draft"]),text)
        with self.assertRaises(ValueError):
            review(job,text+"补"*350)

    def test_multiple_prices(self):
        job=product()
        job["members"]=[dict(spec=f"款式{i} / 礼盒装",sale=1090+i*100,estimated=True)
                        for i in range(12)]
        text=compose(job)
        self.assertLess(len(text),350)
        for i in range(12):
            self.assertIn(f"款式{i} {10+i}.9元",text)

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
        w.fields[1].setPlainText("长"*350)
        self.assertFalse(w.copy.isEnabled())
        self.assertIn("超出",w.price_info.text())
        w.fields[1].clear()
        t.submit(True)
        self.assertEqual(len(sent),1)
        self.assertFalse(w.copy.isEnabled())
