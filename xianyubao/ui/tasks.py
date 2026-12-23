import json
import sys
from PySide6.QtCore import QProcess, Qt, Signal
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                               QListWidget, QPlainTextEdit, QSplitter,QLineEdit)

STEPS = {18: "保存映射", 17: "核对详情链接", 16: "核验结果", 15: "人工发布", 14: "登记发布意图", 13: "发布前确认", 12: "填写闲鱼", 11: "货源复核", 10: "审核文案", 9: "生成文案", 8: "核算售价", 7: "核对采购", 6: "准备图片", 5: "确认拆分", 4: "整理规格", 3: "采集商品", 2: "登录核对"}


class Tasks(QWidget):
    settings_received = Signal(dict)
    model_notice = Signal(str)
    loaded = Signal(list)
    notice = Signal(str)
    def __init__(self):
        super().__init__()
        self.jobs = []
        self.proc = QProcess(self)
        self.proc.readyReadStandardOutput.connect(self.receive)
        self.proc.finished.connect(lambda: self.unlock("任务进程已退出，请刷新"))
        layout = QVBoxLayout(self)
        split = QSplitter()
        self.listing = QListWidget()
        self.listing.currentRowChanged.connect(self.render)
        split.addWidget(self.listing)
        pane = QWidget()
        right = QVBoxLayout(pane)
        self.heading = QLabel()
        self.heading.setObjectName("heading")
        self.heading.setTextFormat(Qt.TextFormat.PlainText)
        right.addWidget(self.heading)
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        from .review import SplitReview
        self.split_review=SplitReview()
        self.account=QLineEdit()
        self.account.setPlaceholderText("核对发布页后输入当前闲鱼昵称")
        self.editor = QPlainTextEdit()
        self.thumbs = QLabel()
        right.addWidget(self.thumbs)
        self.info = QLabel()
        self.info.setTextFormat(Qt.TextFormat.PlainText)
        self.info.setWordWrap(True)
        for w in (self.hint, self.split_review,self.editor,self.account,self.info):
            right.addWidget(w)
        buttons = QHBoxLayout()
        self.login = QPushButton("登录 1688")
        self.login.clicked.connect(lambda: self.send({"action": "login1688"}))
        self.refresh = QPushButton("刷新队列")
        self.extra = QPushButton("打开商品")
        self.ok = QPushButton("确认并继续")
        for b in (self.refresh, self.login, self.extra, self.ok):
            buttons.addWidget(b)
        right.addLayout(buttons)
        split.addWidget(pane)
        split.setSizes([250, 600])

        self.search = QLineEdit()
        self.search.setPlaceholderText("刷新后按闲鱼 ID、详情链接、1688 ID、店铺或商品名查询，回车搜索")
        self.search.returnPressed.connect(self.lookup)
        layout.addWidget(self.search)
        layout.addWidget(split)
        self.refresh.clicked.connect(lambda: self.send({}))
        self.extra.clicked.connect(lambda: self.submit(False))
        self.ok.clicked.connect(lambda: self.submit(True))
        self.render()

    def lookup(self):
        from ..domain.item import item_id
        text = self.search.text().strip()
        try:
            text = item_id(text)
        except ValueError:
            pass
        hits = []
        for i,j in enumerate(self.jobs):
            match = not text or (j["step"]==19 and (text in (j["item"],j["source"])
                     or (not text.isdecimal() and any(text in j[k] for k in ("shop","title")))))
            self.listing.item(i).setHidden(not match)
            if match:
                hits.append(i)
        self.listing.setCurrentRow(hits[0] if hits else -1)
        if not hits:
            self.info.setText("无匹配记录，短链请先手动打开后粘贴完整链接")

    def current(self):
        i = self.listing.currentRow()
        return self.jobs[i] if 0 <= i < len(self.jobs) else {}

    def render(self, *_):
        j = self.current()
        n = j.get("step")
        self.info.clear()
        self.split_review.hide()
        self.account.hide()
        self.editor.show()
        self.editor.setPlaceholderText("")
        self.heading.setText(f"N{n:02d}   {STEPS[n]}   {j.get('variant','')}" if n in STEPS else
                             "货源详情" if n==19 else "已拆分，请选择下方规格任务" if n==0 else "任务队列")
        self.thumbs.clear()
        if j.get("images"):
            from PySide6.QtGui import QPixmap, QPainter
            from PySide6.QtCore import Qt
            canvas = QPixmap(540,60)
            canvas.fill(Qt.GlobalColor.transparent)
            painter = QPainter(canvas)
            for i,path in enumerate(j["images"]):
                painter.drawPixmap(i*60,0,QPixmap(path).scaled(58,58,Qt.AspectRatioMode.KeepAspectRatio))
            painter.end()
            self.thumbs.setPixmap(canvas)
        self.extra.setText("打开商品")
        self.extra.setVisible(n == 2)
        self.ok.setObjectName("primary")
        self.ok.setText({2:"已登录，确认商品",3:"读取页面",4:"整理规格",5:"确认创建任务",6:"处理图片",
            7:"提交采购条件",8:"确认报价",9:"生成文案",10:"保存审核稿",
            11:"核对变化" if j.get("recheck") else "打开货源复核",12:"尝试填表并检查",13:"确认当前表单",
            14:"登记人工发布",15:"进入核验",16:"查找候选",17:"确认本人商品",18:"保存货源"}.get(n,"继续"))
        self.ok.setEnabled(n in STEPS)
        self.editor.setReadOnly(True)
        self.hint.setText("先点「登录 1688」，可用手机扫码。登录完成后点「打开商品」重新载入，核对商品后确认。"
                          if n == 2 else "刷新队列后选择商品")
        self.editor.setPlainText(j.get("url", ""))

        if n == 19:
            from ..domain.quotes import money
            self.hint.setText("已绑定 · 可复制下方货源链接和采购规格")
            self.editor.setPlainText("\n".join([j["title"],j["listing"],j["url"],j["shop"],
                j["variant"],"SKU "+(j["sku"] or "请人工核对"),j["terms"],
                "单件售价 "+money(j["prices"]["1"]),"采购成本 "+money(j["costs"]["1"])]))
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
            from ..domain.quotes import quote, money
            self.extra.setVisible(True)
            self.extra.setText("修改成本")
            self.hint.setText("每行数量和整单售价，可在利润区间内修改。若无解请返回核价。")
            self.editor.setReadOnly(False)
            try:
                prices = quote(j["costs"])
                self.editor.setPlainText("\n".join(f"{q} {money(prices[q])}" for q in sorted(prices,key=int)))
            except ValueError as exc:
                self.editor.clear()
                self.hint.setText(str(exc))
            self.info.setText("整单成本："+"  ".join(f"{q}件 {money(c)} 元" for q,c in j["costs"].items()))

        if n == 9:
            from ..domain.quotes import money
            self.hint.setText("确认整单预计利润后，使用本地模板生成文案。")
            self.editor.setPlainText("\n".join(f"{q}件 售价 {money(p)} 元，预计利润 {money(p-j['costs'][q])} 元" for q,p in j["prices"].items()))

        if n == 10:
            self.hint.setText("编辑正文，保留四段及报价段。请核对图片与描述。重算会重新生成价格段。")
            self.editor.setReadOnly(False)
            self.editor.setPlainText(j["draft"])
            self.extra.setVisible(True)
            self.extra.setText("重选图 / 改成本")

        if n == 11 and not j.get('auto'):
            self.extra.setVisible(True)
            self.extra.setText("返回审核")
            self.hint.setText("确认后重新打开货源。对照页面核实规格、库存、地区和采购价，输入 已核对 再确认。若有变化请返回修正。")
            self.editor.setReadOnly(False)
            self.editor.clear()
            self.info.setText(j["variant"]+" "+j["sku"]+"\n"+j["terms"])

        if n == 12:
            self.hint.setText("先打开闲鱼并登录，确认账号后点确认填写。请在网页补全类目等必填项。此时不要提交！")
            self.extra.setVisible(True)
            self.extra.setText("打开闲鱼")
            self.editor.setPlainText(j["draft"])

        if n == 13:
            self.hint.setText("在闲鱼核对账号、图片顺序、类目、售价和运费，输入本人当前闲鱼账号昵称确认。尚不可点击发布。")
            self.editor.setReadOnly(False)
            self.editor.clear()
            self.extra.setVisible(True)
            self.extra.setText("退回填写")

        if n == 14:
            self.hint.setText("确认登记本次人工发布，登记后只能核验，不允许程序重发。若页面丢失，退回填写。")
            self.extra.setVisible(True)
            self.extra.setText("退回填写")
            self.editor.setPlainText(j["account"]+"\n"+j["draft"])

        if n == 15:
            self.hint.setText("已登记。先查闲鱼是否已发布。仅在确定本次从未提交且原页面仍在时，由你手动点击一次发布。已点过、重启或不确定时不要再点，直接继续核实。")
            self.editor.setPlainText(j["account"]+"\n"+j["draft"])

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

        if j.get("auto"):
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
            self.hint.setText("来源："+snap["title"][:90]+"\n"+j.get("origin","")+
                "。相同产品名合并为一条，清空产品名排除。请核对单件运费、价格与库存，包邮填 0。")
            self.split_review.load(j)
            self.split_review.show()
            self.editor.hide()
            self.ok.setText("确认拆分并自动准备" if n==5 else "更新采购条件")
            if n==7:
                self.info.setText("最新页面："+" · ".join(j["latest"]["evidence"])[:240])
        elif n==13:
            self.heading.setText("发布前确认  ·  "+j["title"][:36])
            self.account.clear()
            self.account.show()
            self.hint.setText("请在闲鱼页核对图片、类目、运费和账号。点击下方按钮将实际发布一次，请勿再点网页发布。")
            self.editor.setReadOnly(True)
            self.editor.setPlainText(j["terms"]+"\n\n"+j["writer"]+"\n"+j["draft"])
            self.ok.setText("确认并发布到闲鱼")
            self.extra.setVisible(True)
            self.extra.setText("重建表单")
        elif n==6:
            self.extra.setVisible(True)
        elif n==12:
            self.hint.setText("等待可用发布页。如有必填项缺失，请在浏览器补齐后恢复。请勿手动发布。")
            self.editor.setReadOnly(True)
            self.editor.setPlainText(j["draft"])
        elif n==17:
            self.ok.setText("核对并保存")
            self.hint.setText("发布结果不确定，请先人工查在售列表，核对账号和商品后粘贴本人商品链接。禁止重复发布。")
        elif n==19:
            self.editor.setReadOnly(True)
        elif n in (2,3,4):
            self.hint.setText("如需登录或认证，请在专用浏览器完成后恢复自动处理。")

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
            if n==13:
                req.update(action="publish" if confirm else "refill",account=self.account.text().strip())
            if n==6:
                req.update(images=self.editor.toPlainText())
            if n==17:
                req.update(text=self.editor.toPlainText())
            self.send(req)
            return
        if j:
            self.send(dict(id=j["id"], rev=j["rev"], confirm=confirm,
                           text=self.editor.toPlainText()))

    def send(self, req):
        self.refreshing = not req
        self.setEnabled(False)
        self.info.setText("正在处理，请稍候…")
        if self.proc.state() == QProcess.ProcessState.NotRunning:
            self.proc.start(sys.executable, ["--tasks"] if getattr(sys, "frozen", False) else ["-m", "xianyubao.worker.tasks"])
        self.proc.write((json.dumps(req) + "\n").encode())

    def unlock(self, message):
        self.setEnabled(True)
        self.info.setText(message)
        self.notice.emit(message)

    def receive(self):
        while self.proc.canReadLine():
            result = json.loads(bytes(self.proc.readLine()))
            if "progress" in result:
                self.info.setText("自动处理中 · "+STEPS[result["progress"]])
                continue
            if "config" in result:
                self.settings_received.emit(result["config"])
            if result.get("model_notice"):
                self.setEnabled(True)
                self.info.clear()
                self.model_notice.emit(result["message"])
                continue
            self.unlock(result["message"])
            if result["message"]:
                continue
            key = result.get("focus",self.current().get("id"))
            if not self.current().get("auto") and self.current().get("step")==17 and any(j["id"]==key and j["step"]==17 for j in result["jobs"]):
                if not getattr(self,"refreshing",False):
                    self.info.setText("请核对已打开的详情页，确认无误后再继续")
                    continue
            self.search.clear()
            self.listing.clear()
            self.jobs = result["jobs"]
            for j in self.jobs:
                self.listing.addItem(f"{j['source']} {j.get('variant','')} · {STEPS.get(j['step'], '已拆分' if not j['step'] else '已绑定')}")
            self.listing.setCurrentRow(next((i for i,j in enumerate(self.jobs) if j["id"] == key), 0))
            if self.current().get("step")==0:
                child=next((i for i,j in enumerate(self.jobs) if j.get("parent")==key and j["step"]==13),None)
                if child is None:
                    child=next((i for i,j in enumerate(self.jobs) if j.get("parent")==key),None)
                if child is not None:
                    self.listing.setCurrentRow(child)
            self.loaded.emit(self.jobs)
