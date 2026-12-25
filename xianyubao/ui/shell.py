from PySide6.QtCore import QProcess, Qt
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QFrame, QPushButton, QStackedWidget
from .board import Board, Accounts, icon, named, label
from .tasks import Tasks
from .import_window import ImportWindow
from .browser_panel import BrowserPanel


class Desktop(QWidget):
    def __init__(self, prefill="", load=True):
        super().__init__()
        self.setObjectName("Desktop")
        self.setWindowTitle("闲鱼宝   /   0.14.3")
        self.setWindowIcon(icon("store"))
        self.resize(1120,760)
        self.setMinimumSize(940,640)
        root = QVBoxLayout(self)
        root.setContentsMargins(0,0,0,0)
        root.setSpacing(0)
        header = named(QFrame(),"header")
        row = QHBoxLayout(header)
        row.setContentsMargins(32,0,32,0)
        header.setFixedHeight(70)
        logo = label("","logo")
        logo.setPixmap(icon("store","#17233b",26).pixmap(26,26))
        logo.setFixedSize(40,40)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        row.addWidget(logo)
        row.addWidget(label("闲鱼宝","brand"))
        row.addSpacing(32)
        self.nav = []
        for i,title in enumerate(["铺货工作台","任务中心","批量导入","浏览器工作台"]):
            btn = named(QPushButton(title),"nav")
            btn.setCheckable(True)
            btn.clicked.connect(lambda _,idx=i:self.show_page(idx))
            row.addWidget(btn)
            self.nav.append(btn)
        row.addStretch()
        self.settings = named(QPushButton(icon("gear"),"  设置"),"secondary")
        row.addWidget(self.settings)
        root.addWidget(header)
        self.stack = QStackedWidget()
        self.stack.setContentsMargins(32,22,32,22)
        self.board = Board()
        self.tasks = Tasks()
        self.importer = ImportWindow()
        self.browser=BrowserPanel()
        self.tasks.window_ready.connect(self.browser.attach)
        self.tasks.busy_changed.connect(self.browser.set_busy)
        self.tasks.browser_requested.connect(self.show_browser)
        self.tasks.offer_selected.connect(lambda:self.show_page(1))
        self.browser.requested.connect(self.open_browser)
        for w in (self.board,self.tasks,self.importer,self.browser):
            self.stack.addWidget(w)
        root.addWidget(self.stack,1)
        self.accounts = Accounts(self,self.tasks)
        self.settings.clicked.connect(self.accounts.open)
        self.board.create.connect(lambda:self.show_page(2))
        self.board.selected.connect(self.select_job)
        self.tasks.loaded.connect(self.loaded)
        self.tasks.notice.connect(self.report)
        self.importer.completed.connect(self.imported)
        self.new_ids = set()
        self.reload_pending = False
        self.importer.links.setPlainText(prefill)
        self.show_page(2 if prefill else 0)
        if load:
            self.tasks.send({})

    def show_browser(self):
        self.accounts.hide()
        self.show_page(3)

    def open_browser(self,action):
        if not self.tasks.busy:
            req=dict(action=action)
            if action=="start_current":
                if not self.browser.child or not self.browser.child.valid():
                    self.browser.state.setText("请先打开 1688 商品详情页")
                    return
                req["caption"]=self.browser.child.caption()
                self.browser.state.setText("正在识别当前商品…")
            self.tasks.send(req)

    def show_page(self, idx):
        margin=4 if idx==3 else 32
        self.stack.setContentsMargins(margin,6 if idx==3 else 22,margin,6 if idx==3 else 22)
        self.stack.setCurrentIndex(idx)
        for i,btn in enumerate(self.nav):
            btn.setChecked(i==idx)
        if idx==2:
            self.importer.links.setFocus()

    def select_job(self, key):
        t = self.tasks
        archived=next((j for j in t.archived if j["id"]==key),None)
        if archived:
            from PySide6.QtWidgets import QDialog,QPlainTextEdit
            dialog=QDialog(self)
            dialog.setWindowTitle("货源详情 · 铺货任务已移除")
            dialog.resize(590,360)
            view=QPlainTextEdit()
            view.setReadOnly(True)
            view.setPlainText("\n".join(str(archived.get(k,"")) for k in
                ("title","listing","url","shop","variant","sku","terms")))
            QVBoxLayout(dialog).addWidget(view)
            dialog.exec()
            return
        if t.current().get("id") != key:
            t.select_job(key)
        self.show_page(1)

    def report(self, message):
        if getattr(self.tasks,"request",None)=="start_current":
            self.browser.state.setText(message or "专用浏览器")
            if message:
                return
        if message and any(word in message for word in ("扫码","请完成登录","请人工完成验证","请先在专用浏览器登录")):
            self.show_browser()
        if message and not self.tasks.jobs and not message.startswith("已打开") and not self.accounts.isVisible():
            self.board.emptyTitle.setText("暂时无法读取任务")
            self.board.emptyHint.setText(message)
        if message and self.reload_pending:
            self.reload_pending=False
            self.tasks.send({"action":"start","ids":sorted(self.new_ids)})

    def imported(self, ids):
        self.new_ids.update(ids)
        if ids:
            self.show_page(1)
        if not self.tasks.busy:
            self.tasks.send({"action":"start","ids":sorted(self.new_ids)})
        else:
            self.reload_pending=True

    def loaded(self, jobs):
        self.board.update_jobs(jobs+self.tasks.archived)
        if self.reload_pending:
            self.reload_pending=False
            self.tasks.send({"action":"start","ids":sorted(self.new_ids)})
        elif self.new_ids:
            created = next((j for j in jobs if j["id"] in self.new_ids), None)
            self.new_ids.clear()
            if created and self.tasks.follow:
                self.board.filter(1)
                self.select_job(created["id"])

    def closeEvent(self,event):
        if self.importer.process.state()!=QProcess.ProcessState.NotRunning or self.tasks.busy:
            event.ignore()
            return
        proc=self.tasks.proc
        if proc.state()!=QProcess.NotRunning:
            from PySide6.QtCore import QEventLoop, QTimer
            self.tasks.monitor.stop()
            self.hide()
            # Keep servicing native child messages while Playwright closes.
            loop=QEventLoop()
            proc.finished.connect(loop.quit)
            proc.closeWriteChannel()
            QTimer.singleShot(10000,loop.quit)
            if proc.state()!=QProcess.NotRunning:
                loop.exec()
            if proc.state()!=QProcess.NotRunning:
                proc.kill()
                proc.waitForFinished(2000)
        if self.browser.child and self.browser.child.valid() and not self.browser.external:
            self.browser.child.release()
        super().closeEvent(event)
