import sys
from PySide6.QtCore import QTimer, Signal, Qt
from PySide6.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QPushButton, QLabel


class BrowserHost(QWidget):
    pressed = Signal()

    def nativeEvent(self,kind,message):
        if sys.platform=="win32" and kind==b"windows_generic_MSG":
            from ..native import child_pressed
            if child_pressed(message):
                self.pressed.emit()
        return False,0


class BrowserPanel(QWidget):
    requested = Signal(str)

    def __init__(self):
        super().__init__()
        self.child = None
        self.external = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        bar = QHBoxLayout()
        self.state = QLabel("浏览器未启动")
        bar.addWidget(self.state,1)
        self.entries = []
        for title, action in (("1688","login1688"),("闲鱼","loginGoofish"),("卖家工作台","seller_login")):
            button = QPushButton(title)
            button.clicked.connect(lambda _, a=action:self.requested.emit(a))
            bar.addWidget(button)
            self.entries.append(button)
        self.toggle = QPushButton("独立窗口")
        self.toggle.clicked.connect(self.switch)
        self.toggle.setEnabled(False)
        bar.addWidget(self.toggle)
        self.start = QPushButton("铺货至闲鱼")
        self.start.setObjectName("primary")
        self.start.setToolTip("采集当前 1688 商品并自动分组")
        self.start.clicked.connect(lambda:self.requested.emit("start_current"))
        self.entries.append(self.start)
        bar.addWidget(self.start)
        self.state.setMinimumWidth(0)
        self.state.setWordWrap(True)
        self.state.setTextFormat(Qt.PlainText)
        layout.addLayout(bar)
        self.host = BrowserHost()
        self.host.pressed.connect(self.activate_browser,Qt.QueuedConnection)
        layout.addWidget(self.host,1)
        self.watch = QTimer(self,interval=500)
        self.watch.timeout.connect(self.check)

    def activate_browser(self):
        if self.child and not self.external and self.host.isVisible():
            self.child.focus()

    def set_busy(self,busy):
        for button in self.entries:
            button.setEnabled(not busy)

    def attach(self, hwnd):
        if sys.platform!="win32" or not hwnd:
            self.state.setText("已使用独立浏览器")
            return
        from ..native import Window
        self.child = Window(hwnd)
        self.toggle.setEnabled(True)
        self.watch.start()
        self.mount()

    def mount(self):
        if not self.child or not self.child.valid():
            return
        if not self.external:
            self.external = not self.child.embed(int(self.host.winId()))
        if self.external:
            self.child.release()
        self.toggle.setText("嵌回程序" if self.external else "独立窗口")
        self.state.setText("独立浏览器" if self.external else "专用浏览器")
        self.fit()

    def switch(self):
        self.external = not self.external
        self.mount()

    def check(self):
        if self.child and not self.child.valid():
            self.watch.stop()
            self.child = None
            self.toggle.setEnabled(False)
            self.state.setText("浏览器已关闭")

    def fit(self):
        if self.child and not self.external and self.child.valid():
            self.child.fit()

    def resizeEvent(self,event):
        super().resizeEvent(event)
        QTimer.singleShot(0,self.fit)

    def showEvent(self,event):
        super().showEvent(event)
        QTimer.singleShot(0,self.fit)
