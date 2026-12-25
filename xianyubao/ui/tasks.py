import json
import sys
from .preview import PhotoStrip
from .copy_review import CopyReview
from .progress import Progress, families, preferred
from PySide6.QtWidgets import QListWidgetItem
from PySide6.QtCore import QProcess, Qt, Signal, QTimer
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                               QListWidget, QPlainTextEdit, QSplitter,QLineEdit)

STEPS = {18: "保存映射", 17: "核对详情链接", 16: "核验结果", 15: "人工发布", 14: "登记发布意图", 13: "发布前确认", 12: "填写闲鱼", 11: "核对本地资料", 10: "本地草稿", 9: "生成文案", 8: "核算售价", 7: "核对采购", 6: "准备图片", 5: "确认拆分", 4: "整理规格", 3: "采集商品", 2: "登录核对"}


class Tasks(QWidget):
    window_ready = Signal(object)
    browser_requested = Signal()
    offer_selected = Signal()
    busy_changed = Signal(bool)
    settings_received = Signal(dict)
    model_notice = Signal(str)
    loaded = Signal(list)
    notice = Signal(str)
    def __init__(self):
        super().__init__()
        self.jobs = []
        self.groups=[]
        self.busy=False
        self.follow=True
        self.archived=[]
        self.drafts={}
        self.copy_edits={}
        self.copy_key=None
        self.editing=None
        self.proc = QProcess(self)
        from PySide6.QtCore import QProcessEnvironment
        env=QProcessEnvironment.systemEnvironment()
        env.insert("XIANYUBAO_EMBED","1")
        self.proc.setProcessEnvironment(env)
        self.polling=False
        self.monitor=QTimer(self,interval=6000)
        self.monitor.timeout.connect(self.poll_seller)
        self.monitor.start()
        self.proc.readyReadStandardOutput.connect(self.receive)
        self.proc.finished.connect(lambda: self.unlock("任务进程已退出，请刷新"))
        self.proc.finished.connect(lambda: setattr(self,"polling",False))
        layout = QVBoxLayout(self)
        split = QSplitter()
        self.listing = QListWidget()
        self.listing.currentRowChanged.connect(self.select_row)
        split.addWidget(self.listing)
        pane = QWidget()
        right = QVBoxLayout(pane)
        self.heading = QLabel()
        self.heading.setObjectName("heading")
        self.heading.setTextFormat(Qt.TextFormat.PlainText)
        right.addWidget(self.heading)
        self.heading.setWordWrap(True)
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        from .review import SplitReview
        self.split_review=SplitReview()
        self.account=QLineEdit()
        self.account.setPlaceholderText("核对发布页后输入当前闲鱼昵称")
        self.editor = QPlainTextEdit()
        self.copy_review = CopyReview()
        self.thumbs = PhotoStrip(compact=True)
        right.addWidget(self.thumbs)
        self.info = QLabel()
        self.info.setTextFormat(Qt.TextFormat.PlainText)
        self.info.setWordWrap(True)
        for w in (self.hint, self.split_review,self.copy_review,self.editor,self.account,self.info):
            right.addWidget(w)
        buttons = QHBoxLayout()
        self.login = QPushButton("登录 1688")
        self.login.clicked.connect(lambda: self.send({"action": "login1688"}))
        self.refresh = QPushButton("刷新队列")
        self.recapture = QPushButton("重新采集")
        self.recapture.clicked.connect(self.collect_again)
        self.extra = QPushButton("打开商品")
        self.ok = QPushButton("确认并继续")
        for b in (self.refresh, self.login, self.recapture, self.extra, self.ok):
            buttons.addWidget(b)
        right.addLayout(buttons)
        self.progress=Progress(self,pane)
        split.addWidget(self.progress)
        split.setCollapsible(0,False)
        split.setCollapsible(1,False)
        split.setSizes([255, 770])

        self.activity=QLabel()
        self.activity.setObjectName("activity")
        self.activity.hide()
        self.search = QLineEdit()
        self.search.setPlaceholderText("搜索链接任务 · 输入 1688 链接、商品名、规格、店铺或闲鱼 ID 后回车")
        self.search.returnPressed.connect(self.lookup)
        layout.addWidget(self.search)
        layout.addWidget(self.activity)
        layout.addWidget(split)
        self.refresh.clicked.connect(lambda: self.send({}))
        self.extra.clicked.connect(lambda: self.submit(False))
        self.ok.clicked.connect(lambda: self.submit(True))
        self.render()

    def status(self,j):
        if j.get("step")==10 and j.get("seller"):
            return j["seller"]["status"]+" · 待核验"
        if j.get("error"):
            return "需处理 · "+STEPS.get(j["step"],"")
        return STEPS.get(j["step"],"已绑定" if j["step"]==19 else "已拆分")

    def rebuild(self,jobs,key=None):
        self.jobs=jobs
        valid={(j["id"],j.get("rev")) for j in jobs}
        self.drafts={k:v for k,v in self.drafts.items() if k in valid}
        self.copy_edits={k:v for k,v in self.copy_edits.items() if k in valid}
        if self.copy_key not in valid:
            self.copy_key=None
        if self.editing not in valid:
            self.editing=None
        grouped=families(jobs)
        self.groups=list(grouped.values())
        self.listing.blockSignals(True)
        self.listing.clear()
        index=0
        for i,rows in enumerate(self.groups):
            parent=next((j for j in rows if "parent" not in j),rows[0])
            product=preferred(rows)
            title=parent.get("title") or parent.get("snapshot",{}).get("title") or "1688 商品"
            done=sum(j["step"]==19 for j in rows)
            label=self.status(product)
            if len(rows)>1:
                count=sum(j["step"]==10 for j in rows) if product["step"]==10 else done
                label+=f"   {count}/{len(rows)-1}"
            item=QListWidgetItem(title[:17]+"\n"+str(parent["source"])+" · "+label)
            item.setToolTip(title+"\n"+parent.get("url",""))
            self.listing.addItem(item)
            if any(j["id"]==key for j in rows):
                index=i
        self.listing.setCurrentRow(index if jobs else -1)
        self.listing.blockSignals(False)
        self.progress.show_family(self.groups[index] if jobs else [],key)

    def select_row(self,i):
        if not self.groups and self.jobs:
            self.groups=list(families(self.jobs).values())
        self.follow=False
        self.progress.show_family(self.groups[i] if 0<=i<len(self.groups) else [])

    def select_job(self,key):
        self.follow=False
        self.search.clear()
        self.rebuild(self.jobs,key)

    def lookup(self):
        from ..domain.item import item_id
        text=self.search.text().strip().casefold()
        try:
            text=item_id(text)
        except ValueError:
            pass
        hits=[]
        for i,rows in enumerate(self.groups):
            match=next((j for j in rows if any(text in str(j.get(k,"")).casefold()
                        for k in ("item","source","title","url","shop","variant","listing"))),None)
            self.listing.item(i).setHidden(not match)
            if match:
                hits.append((i,match["id"]))
        self.listing.setCurrentRow(hits[0][0] if hits else -1)
        if hits:
            self.progress.show_family(self.groups[hits[0][0]],hits[0][1])
        else:
            self.info.setText("没有匹配的链接任务")

    def current(self):
        rows=self.progress.rows
        key=self.progress.products.currentData()
        return next((j for j in rows if j["id"]==key),rows[0] if rows else {})


    def render(self, *_):
        j = self.current()
        if self.copy_key:
            self.copy_edits[self.copy_key]=(self.editor.toPlainText() if self.copy_review.isHidden() else self.copy_review.values())
            self.copy_key=None
        self.progress.update_view(j)
        n = j.get("step")
        self.recapture.setVisible(bool(n==5 and j.get("auto")))
        if self.editing:
            self.drafts[self.editing]=(self.split_review.values(),self.split_review.shop.text(),self.split_review.empty.copy())
            self.editing=None
        self.info.clear()
        self.heading.setToolTip("")
        self.split_review.hide()
        self.copy_review.hide()
        for widget in (self.hint,self.login,self.refresh,self.heading):
            widget.show()
        self.account.hide()
        self.editor.show()
        self.editor.setPlaceholderText("")
        self.heading.setText(f"N{n:02d}   {STEPS[n]}   {j.get('variant','')[:40]}" if n in STEPS else
                             "货源详情" if n==19 else "已拆分，请选择下方规格任务" if n==0 else "任务队列")
        self.thumbs.clear()
        self.thumbs.setVisible(bool(j.get("images")) and n not in (5,7))
        titles = {m["path"]:m["spec"] or m["role"] for m in j.get("materials",[]) if m.get("path")}
        for path in j.get("images",[]):
            self.thumbs.add_photo(path, titles.get(path, j.get("title","商品图片")))
        self.extra.setText("打开商品")
        self.extra.setVisible(n == 2)
        self.ok.setObjectName("primary")
        self.ok.setText({2:"已登录，确认商品",3:"读取页面",4:"整理规格",5:"确认创建任务",6:"处理图片",
            7:"提交采购条件",8:"确认报价",9:"生成文案",10:"保存审核稿",
            11:"核对变化" if j.get("recheck") else "打开货源复核",12:"尝试填表并检查",13:"确认当前表单",
            14:"登记人工发布",15:"进入核验",16:"查找候选",17:"确认本人商品",18:"保存货源"}.get(n,"继续"))
        self.ok.setEnabled(n in STEPS)
        self.heading.setMaximumWidth(760)
        self.editor.setReadOnly(True)
        self.hint.setText("先点「登录 1688」，可用手机扫码。登录完成后点「打开商品」重新载入，核对商品后确认。"
                          if n == 2 else "刷新队列后选择商品")
        self.editor.setPlainText(j.get("url", ""))

        if n == 19:
            from ..domain.quotes import money, sale_price
            self.hint.setText("已绑定 · 可复制下方货源链接和采购规格")
            self.editor.setPlainText("\n".join([j["title"],j["listing"],j["url"],j["shop"],
                j["variant"],"SKU "+(j["sku"] or "请人工核对"),j["terms"],
                "单件售价 "+sale_price(j["prices"]["1"]),"采购成本 "+money(j["costs"]["1"])]))
        if n == 3:
            self.hint.setText("采集当前页面可见的商品资料。若已重启，先重新打开商品并确认已登录。")
            self.extra.setVisible(True)

        if n == 4:
            self.hint.setText("第一行商品名，第二行店铺名，之后每行一条 规格名|SKU编号 。按下方采集证据核对，编号未知请留空。")
            self.editor.setReadOnly(False)
            self.editor.setPlainText(j.get("title",j["snapshot"]["title"])+"\n"+j.get("shop","")+"\n"+
                "\n".join(f"{a}|{b}" for a,b in j["variants"].items()) if "variants" in j else
                j["snapshot"]["title"]+"\n\n"+"\n".join(j["snapshot"].get("specs",[])))
            self.info.setText(" · ".join(j["snapshot"]["evidence"])[:360])

        if n == 5 and not j.get('auto'):
            self.hint.setText("每个规格建立独立任务。请确认下列规格与货源一致。")
            self.editor.setPlainText("\n".join(f"{a} | {b or '编号未知'}" for a,b in j["variants"].items()))
            self.info.setText("已排除："+"、".join(j["excluded"]))
            self.extra.setVisible(True)
            self.extra.setText("返回修改")

        if n == 6:
            self.hint.setText("每行一张，首行作封面。已跳过前两张，按需编辑。仅选有使用权的商品图，最多九张。")
            self.editor.setReadOnly(False)
            self.editor.setPlainText("\n".join(j.get("images",j["snapshot"]["photos"][2:11])))
            self.extra.setVisible(True)
            self.extra.setText("添加本地图片")

        if n == 7 and not j.get('auto'):
            self.hint.setText("按真实报价填写。第一行：收货地区 起批量 库存。其余每行：数量 采购单价 整单运费 其他整单费用。普通只填1件，消耗品填1、3、5、10件。")
            self.editor.setReadOnly(False)
            self.editor.setPlaceholderText("四川 1 50\n1 6.00 4.00 0")
            self.editor.setPlainText(j.get("terms",""))
            self.info.setText(" · ".join(j["snapshot"]["evidence"])[:300])

        if n == 8:
            from ..domain.quotes import quote, money, sale_price
            self.extra.setVisible(True)
            self.extra.setText("修改成本")
            self.hint.setText("每行数量和整单售价，可在利润区间内修改，售价以 .9 结尾。若无解请返回核价。")
            self.editor.setReadOnly(False)
            try:
                prices = quote(j["costs"])
                self.editor.setPlainText("\n".join(f"{q} {sale_price(prices[q])}" for q in sorted(prices,key=int)))
            except ValueError as exc:
                self.editor.clear()
                self.hint.setText(str(exc))
            self.info.setText("整单成本："+"  ".join(f"{q}件 {money(c)} 元" for q,c in j["costs"].items()))

        if n == 9:
            from ..domain.quotes import money, sale_price
            self.hint.setText("确认整单预计利润后，使用本地模板生成文案。")
            self.editor.setPlainText("\n".join(f"{q}件 售价 {sale_price(p)} 元，预计利润 {money(p-j['costs'][q])} 元" for q,p in j["prices"].items()))

        if n == 10:
            self.hint.setText("编辑正文，保留四段及报价段。请核对图片与描述。重算会重新生成价格段。")
            self.editor.setReadOnly(False)
            self.editor.setPlainText(j["draft"])
            self.extra.setVisible(True)
            self.extra.setText("重选图 / 改成本")

        if n == 16:
            self.hint.setText("仅核验，不重发。可在专用浏览器打开已发布的商品详情，再继续；未找到时可手动补链。")
            self.editor.setPlainText(j["draft"])

        if n == 17:
            self.hint.setText("输入闲鱼商品 ID 或完整分享链接，先点打开详情。请核对卖家、规格、价格及发布时间，确定是本人本次发布后再确认。")
            self.extra.setVisible(True)
            self.extra.setText("打开详情")
            self.editor.setReadOnly(False)
            self.editor.setPlainText(j["candidates"][0] if len(j["candidates"])==1 else "")
            self.info.setText("卖家 "+j["account"]+" 规格 "+j["variant"]+" 候选 "+", ".join(j["candidates"]))

        if n == 18:
            self.hint.setText("最后核对货源与详情，确认写入本地映射。")
            self.editor.setPlainText("\n".join([j["listing"],j["url"],j["shop"],j["variant"],j["terms"]]))

        if n in (11,12,13,14,15):
            self.heading.setText("发布已暂停")
            self.hint.setText("历史发布流程已暂停。请先转为本地草稿，再使用发布确认。")
            self.editor.setPlainText(j.get("draft",""))
            self.editor.setReadOnly(True)
            self.extra.hide()
            self.ok.setEnabled(bool(j.get("auto") and j.get("members") and n<=13))
            self.ok.setText("转为本地草稿" if self.ok.isEnabled() else "暂停发布")
            if n==15 and j.get("auto"):
                self.ok.setEnabled(True)
                self.ok.setText("仅核验，不重发")
        elif j.get("auto"):
            self.automatic(j)
        elif n==2:
            self.extra.hide()
            self.ok.setText("开始自动铺货")
            self.hint.setText("自动读取商品并整理规格，到拆分确认时暂停。")

    def automatic(self,j):
        n=j["step"]
        snap=j.get("snapshot",{})
        self.info.setText(j.get("error",""))
        self.extra.hide()
        self.ok.setText("恢复自动处理")
        if n in (5,7):
            self.heading.setText(("确认规格拆分" if n==5 else "采购条件有变化")+"  ·  "+j["title"][:32])
            self.hint.setTextFormat(Qt.TextFormat.PlainText)
            if n==5:
                self.extra.setText("重新分组")
                self.extra.show()
            self.heading.setToolTip(snap["title"])
            self.hint.setText((j.get("origin","")+"   ·   展开后拖动规格到目标组，Ctrl 可多选。"
                               if n==5 else "")+"运费带「起」按起步价估算，双击可改实际金额。包邮填 0。")
            self.editing=(j["id"],j.get("rev"))
            if self.editing in self.drafts:
                rows,shop,empty=self.drafts[self.editing]
                j=dict(j,proposal=rows,members=rows,shop=shop,empty_groups=empty)
            self.split_review.load(j)
            self.split_review.show()
            self.editor.hide()
            self.ok.setText("确认拆分并生成草稿" if n==5 else "更新采购条件")
            if n==7:
                self.info.setText("最新页面："+" · ".join(j["latest"]["evidence"])[:240])
        elif n==10:
            self.heading.setText(f"{j['title'][:32]}    ·    {len(j['members'])} 款    ·    {j.get('writer','本地草稿')}")
            self.copy_key=(j["id"],j["rev"])
            edits=self.copy_edits.get(self.copy_key)
            self.login.hide()
            self.refresh.hide()
            if self.copy_review.load(j,edits):
                self.editor.hide()
                self.hint.hide()
                self.heading.hide()
                self.copy_review.show()
            else:
                self.editor.setPlainText(edits if edits is not None else j["draft"])
                self.editor.setReadOnly(False)
                self.hint.setText("保留原稿格式。重新生成可使用分区编辑。")
            notes=[j.get("writer","本地草稿"),j.get("material_note","")]
            if any(m.get("estimated") for m in j["members"]):
                notes.append("按起步运费估算")
            if any(m.get("pending") for m in j["members"]):
                notes.append("部分规格待核价")
            self.info.setText(" · ".join(filter(None,notes)))
            self.ok.setText("保存本地草稿")
            self.extra.setText("重新生成文案")
            self.extra.show()
        elif n==17:
            self.ok.setText("核对并保存")
            self.hint.setText("发布结果不确定，请先人工查在售列表，核对账号和商品后粘贴本人商品链接。禁止重复发布。")
            if j.get("seller"):
                self.account.show()
                self.account.setPlaceholderText("本人闲鱼昵称（与详情页卖家一致）")
                self.account.setText(j.get("account",""))
                self.extra.show()
                self.extra.setText("返回发布确认")
                self.ok.setText("核验并记录货源")
                self.editor.setPlaceholderText("粘贴已发布商品的完整闲鱼链接或商品 ID")
                self.hint.setText("尚未自动匹配。可返回发布确认重新自动核验，或手动核对以下信息。")
        elif n==19:
            self.editor.setReadOnly(True)
        elif n in (2,3,4):
            self.hint.setText("如需登录或认证，请在专用浏览器完成后恢复自动处理。")

    def collect_again(self):
        from PySide6.QtWidgets import QMessageBox
        j = self.current()
        if j.get("step")==5 and QMessageBox.question(
                self,"重新采集","重新读取商品并分组？成功后将替换当前规格、手动分组及采购条件。",
                QMessageBox.Yes | QMessageBox.No,QMessageBox.No)==QMessageBox.Yes:
            self.send(dict(id=j["id"],rev=j["rev"],action="recapture"))

    def submit(self, confirm):
        j = self.current()
        if j.get("step") == 6 and not confirm:
            from PySide6.QtWidgets import QFileDialog
            paths, _ = QFileDialog.getOpenFileNames(self, "商品图片", "", "图片 (*.jpg *.png *.jpeg *.webp)")
            if paths:
                self.editor.appendPlainText("\n".join(paths))
            return
        if j.get("auto") or j.get("step")==2:
            req=dict(id=j["id"],rev=j["rev"],confirm=confirm,action="auto")
            n=j["step"]
            if n in (5,7):
                req.update(action="split",rows=self.split_review.values(),shop=self.split_review.shop.text())
            if n==5 and not confirm:
                from PySide6.QtWidgets import QMessageBox
                if QMessageBox.question(self,"重新分组","以当前规则和模型重新分组？将重置空组、原规格的分组和排除选择，保留采购条件和补录行。",
                        QMessageBox.Yes | QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
                    return
                req["action"]="regroup"
            if n==10:
                if not confirm:
                    from PySide6.QtWidgets import QMessageBox
                    if QMessageBox.question(self,"重新生成","确定覆盖当前文案？有起步运费的旧任务会尝试补算缺失报价。",QMessageBox.Yes | QMessageBox.No,
                                            QMessageBox.No)!=QMessageBox.Yes:
                        return
                text=self.editor.toPlainText()
                if not self.copy_review.isHidden():
                    if confirm and not all(s.strip() for s in self.copy_review.values()):
                        self.info.setText("请补齐开场、卖点和交易提醒")
                        return
                    text=self.copy_review.text()
                req.update(action="save_draft" if confirm else "rewrite",text=text)
            if n in (11,12,13):
                req.update(action="local_draft")
            if n==6:
                req.update(images=self.editor.toPlainText())
            if n==17:
                req.update(text=self.editor.toPlainText())
                if j.get("seller"):
                    req.update(action="seller_check" if confirm else "seller_back",account=self.account.text())
            self.send(req)
            return
        if j:
            self.send(dict(id=j["id"], rev=j["rev"], confirm=confirm,
                           text=self.editor.toPlainText()))

    def poll_seller(self):
        if self.busy or self.polling or self.proc.state()!=QProcess.Running:
            return
        if any(j.get("seller") and j["step"] in (10,17) for j in self.jobs):
            self.polling=True
            self.proc.write(b'{"action":"seller_poll"}\n')

    def send(self, req):
        self.refreshing = not req
        self.request=req.get("action")
        if self.request in ("login1688","loginGoofish","seller_login","seller_focus","seller_fill","seller_description"):
            self.browser_requested.emit()
        self.busy=True
        self.busy_changed.emit(True)
        self.follow=True
        self.setEnabled(False)
        self.info.setText("正在处理，请稍候…")
        if self.proc.state() == QProcess.ProcessState.NotRunning:
            self.proc.start(sys.executable, ["--tasks"] if getattr(sys, "frozen", False) else ["-m", "xianyubao.worker.tasks"])
        self.proc.write((json.dumps(req) + "\n").encode())

    def idle(self):
        self.busy=False
        self.busy_changed.emit(False)
        self.activity.hide()
        self.progress.seller.setEnabled(True)
        self.progress.pages.widget(0).setEnabled(True)
        self.setEnabled(True)
        self.progress.remove.setEnabled(not any(14<=j["step"]<=18 for j in self.progress.rows))

    def unlock(self, message):
        self.idle()
        self.info.setText(message)
        self.notice.emit(message)

    def receive(self):
        while self.proc.canReadLine():
            result = json.loads(bytes(self.proc.readLine()))
            if result.get("offer_selected"):
                self.search.clear()
                self.rebuild(result["jobs"],result["offer_selected"])
                self.offer_selected.emit()
                continue
            if "window" in result:
                self.window_ready.emit(result["window"])
                continue
            if result.get("poll"):
                self.polling=False
                if result["jobs"]:
                    self.rebuild(result["jobs"],self.current().get("id"))
                    self.loaded.emit(self.jobs)
                    self.notice.emit("已核验闲鱼商品并记录货源")
                elif result.get("warning"):
                    self.notice.emit(result["warning"])
                continue
            if "progress" in result:
                self.setEnabled(True)
                self.progress.seller.setEnabled(False)
                self.progress.pages.widget(0).setEnabled(False)
                active=next(j for j in result["jobs"] if j["id"]==result["key"])
                selected=self.current().get("id")
                previous=self.progress.pages.currentIndex()
                inspected=next((i for i,b in enumerate(self.progress.buttons) if b.isChecked()),None)
                self.rebuild(result["jobs"],result["key"] if self.follow else selected)
                if not self.follow and previous and inspected is not None and self.progress.buttons[inspected].isEnabled():
                    self.progress.inspect(inspected)
                self.activity.setText(f"正在处理   ·   1688 {active['source']}    /    {STEPS[result['progress']]}    ·    可切换链接查看进度")
                self.activity.show()
                continue
            if "config" in result:
                self.settings_received.emit(result["config"])
            if result.get("model_notice"):
                self.idle()
                self.info.clear()
                self.model_notice.emit(result["message"])
                continue
            self.unlock(result["message"])
            if result["message"] and self.request not in ("seller_fill","seller_focus","seller_reset","seller_description","seller_verify","seller_check","auto","rewrite","split","save_draft"):
                continue
            key = self.current().get("id")
            if self.follow:
                key=result.get("focus",key)
                if self.request=="split":
                    row=next((j for j in result["jobs"] if j["id"]==key),None)
                    if row:
                        key=preferred(families(result["jobs"])[family_id(row)])["id"]
            if not self.current().get("auto") and self.current().get("step")==17 and any(j["id"]==key and j["step"]==17 for j in result["jobs"]):
                if not getattr(self,"refreshing",False):
                    self.info.setText("请核对已打开的详情页，确认无误后再继续")
                    continue
            self.search.clear()
            self.archived=result.get("archived",[])
            self.rebuild(result["jobs"],key)
            if self.request in ("save_photos","match_photos") and self.follow and self.current().get("step")==10:
                self.progress.inspect(2)
            if result.get("existing"):
                self.info.setText("该商品已有任务，已打开原进度。"+self.info.text())
            if result["message"]:
                self.info.setText(result["message"])
            saved=self.request=="save_draft" and not result["message"] and self.follow
            if (saved or self.request in ("seller_fill","seller_reset","seller_focus","seller_description","seller_verify")) and self.current().get("step")==10 and self.progress.buttons[4].isEnabled():
                self.progress.inspect(4)
                if result["message"]:
                    self.progress.seller.note.setText(result["message"])
            self.loaded.emit(self.jobs)
