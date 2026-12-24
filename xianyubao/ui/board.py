from PySide6.QtCore import Qt, QSize, Signal
from PySide6.QtGui import QIcon, QPixmap, QPainter
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QWidget,QFrame,QLabel,QPushButton,QVBoxLayout,QHBoxLayout,QDialog,
    QStackedWidget,QLineEdit,QTableWidget,QTableWidgetItem,QHeaderView,
    QAbstractItemView,QApplication,
)
from .preview import IconPreview
from .tasks import Tasks, STEPS
from ..domain.quotes import money, sale_price

PATHS = {
    "store": "M3 10l2-7h14l2 7a3 3 0 0 1-6 0 3 3 0 0 1-6 0 3 3 0 0 1-6 0 M5 13v8h14v-8 M10 21v-5h4v5",
    "check": "M3 7l9-4 9 4-9 5z M3 7v10l9 5V12 M21 7v5 M15 18l2 2 5-5",
    "stack": "M3 7l9-4 9 4-9 4z M3 12l9 4 9-4 M3 17l9 4 9-4",
    "clock": "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0 M12 7v6l4 2",
    "gear": "M10 2h4l.6 2.4 2.4 1.4 2.4-.6 2 3.6-1.8 1.8v2.8l1.8 1.8-2 3.6-2.4-.6-2.4 1.4L14 22h-4l-.6-2.4L7 18.2l-2.4.6-2-3.6 1.8-1.8v-2.8L2.6 8.8l2-3.6 2.4.6 2.4-1.4z M15.5 12a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0",
    "plus": "M4 12h16 M12 4v16",
    "find": "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0 M15 15l6 6",
}


def icon(key, color="#17233b", size=20):
    svg = f'<svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><path stroke="{color}" fill="none" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" d="{PATHS[key]}"/></svg>'
    pix = QPixmap(size*2,size*2)
    pix.fill(Qt.GlobalColor.transparent)
    paint = QPainter(pix)
    QSvgRenderer(svg.encode()).render(paint)
    paint.end()
    pix.setDevicePixelRatio(2)
    return QIcon(pix)


def named(w, name):
    w.setObjectName(name)
    return w


def label(text, name="muted"):
    w = named(QLabel(text), name)
    w.setTextFormat(Qt.TextFormat.PlainText)
    return w


class Accounts(QDialog):
    def __init__(self, parent, tasks):
        super().__init__(parent)
        from PySide6.QtWidgets import QTabWidget
        from .model_settings import ModelSettings
        self.setWindowTitle("设置")
        self.setMinimumWidth(520)
        outer = QVBoxLayout(self)
        tabs=QTabWidget()
        outer.addWidget(tabs)
        login=QWidget()
        self.ai=ModelSettings(tasks)
        tabs.addTab(login,"平台账号")
        tabs.addTab(self.ai,"大模型")
        layout = QVBoxLayout(login)
        layout.setContentsMargins(18,12,18,12)
        layout.setSpacing(16)
        layout.addWidget(label("平台登录","heading"))
        layout.addWidget(label("在专用浏览器完成认证，铺货时会沿用同一登录会话。"))
        self.actions = []
        for text, purpose, action, color in [
            ("1688","采购价、规格和货源采集","login1688","#ff6619"),
            ("闲鱼","核对在售记录","loginGoofish","#ffda35"),
            ("卖家端","闲鱼专业工作台商品填写","seller_login","#ffda35"),
        ]:
            box = named(QFrame(),"card")
            row = QHBoxLayout(box)
            row.setContentsMargins(16,18,16,18)
            tile = label(text,"badge")
            tile.setAlignment(Qt.AlignmentFlag.AlignCenter)
            tile.setFixedSize(59,42)
            tile.setStyleSheet(f"background:{color};color:{'#fff' if text=='1688' else '#202330'};border-radius:10px;font-weight:bold")
            row.addWidget(tile)
            row.addSpacing(8)
            row.addWidget(label(purpose),1)
            btn = named(QPushButton("登录 "+text),"secondary")
            btn.clicked.connect(lambda _,a=action:self.login(tasks,a))
            row.addWidget(btn)
            self.actions.append(btn)
            layout.addWidget(box)
        self.status = label("登录完成后请在平台页面核对账号。")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        close = QPushButton("关闭设置")
        close.clicked.connect(self.accept)
        outer.addWidget(close)
        tasks.notice.connect(self.done_login)
        tasks.model_notice.connect(self.ai.status.setText)

    def login(self, tasks, action):
        if tasks.busy:
            self.status.setText("正在处理其他任务，请稍候")
            return
        for button in self.actions:
            button.setEnabled(False)
        self.status.setText("正在打开专用浏览器…")
        tasks.send({"action":action})

    def done_login(self, text):
        for button in self.actions:
            button.setEnabled(True)
        if text:
            self.status.setText(text)


def bucket(step):
    if step == 19:
        return 0
    if step in (15,16,17,18):
        return 2
    return 1 if 2 <= step <= 14 else None


class Board(QWidget):
    selected = Signal(str)
    create = Signal()

    def __init__(self):
        super().__init__()
        self.jobs = []
        self.mode = 0
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0,0,0,0)
        outer.setSpacing(18)
        hero = named(QFrame(),"hero")
        bar = QHBoxLayout(hero)
        bar.setContentsMargins(28,22,28,22)
        titles = QVBoxLayout()
        titles.addWidget(label("从 1688 铺货到闲鱼","heroTitle"))
        titles.addWidget(label("确认分组后自动配图、核价并生成本地文案，暂不发布。","heroSub"))
        bar.addLayout(titles,1)
        start = named(QPushButton(icon("plus"),"  新建铺货"),"start")
        start.clicked.connect(self.create.emit)
        bar.addWidget(start)
        outer.addWidget(hero)

        row = QHBoxLayout()
        row.setSpacing(14)
        outer.addLayout(row)
        self.counters = []
        self.cards = []
        for i,(title,pic,fg,bg) in enumerate([
            ("已铺货商品","check","#11805b","#def7ea"),
            ("待处理任务","stack","#375cc7","#e8efff"),
            ("待核实发布","clock","#b16a10","#fff0d4"),
        ]):
            card = named(QPushButton(),"metric")
            card.setCheckable(True)
            card.setAccessibleName(title)
            card.setMinimumHeight(91)
            card.clicked.connect(lambda _,idx=i:self.filter(idx))
            grid = QHBoxLayout(card)
            grid.setContentsMargins(20,10,18,10)
            img = QLabel()
            img.setPixmap(icon(pic,fg,24).pixmap(QSize(24,24)))
            img.setStyleSheet(f"background:{bg};border-radius:12px;")
            img.setFixedSize(46,46)
            img.setAlignment(Qt.AlignmentFlag.AlignCenter)
            grid.addWidget(img)
            grid.addSpacing(8)
            numbers = QVBoxLayout()
            numbers.setSpacing(0)
            numbers.addWidget(label(title))
            number = label("—","number")
            numbers.addWidget(number)
            grid.addLayout(numbers,1)
            grid.addWidget(label("›","arrow"))
            self.counters.append(number)
            self.cards.append(card)
            row.addWidget(card,1)

        content = named(QFrame(),"card")
        body = QVBoxLayout(content)
        body.setContentsMargins(18,14,18,16)
        head = QHBoxLayout()
        self.heading = label("已铺货商品","heading")
        head.addWidget(self.heading)
        head.addStretch()
        self.search = QLineEdit()
        self.search.setPlaceholderText("搜索商品名、店铺、ID 或链接")
        self.search.addAction(icon("find","#748197"),QLineEdit.ActionPosition.LeadingPosition)
        self.search.setClearButtonEnabled(True)
        self.search.setMinimumWidth(290)
        self.search.textChanged.connect(self.display)
        head.addWidget(self.search)
        body.addLayout(head)
        self.table = QTableWidget(0,6)
        self.table.setShowGrid(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(64)
        self.table.setIconSize(QSize(42,42))
        hdr = self.table.horizontalHeader()
        hdr.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter)
        hdr.setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch)
        for col,width in enumerate([158,146,106,106,110],1):
            self.table.setColumnWidth(col,width)
        self.icons = IconPreview(self.table)
        self.table.cellDoubleClicked.connect(lambda r,_:self.selected.emit(self.rows[r]["id"]))
        self.empty = QWidget()
        blank = QVBoxLayout(self.empty)
        blank.addStretch()
        self.emptyIcon = QLabel()
        self.emptyIcon.setPixmap(icon("store","#748197",42).pixmap(42,42))
        blank.addWidget(self.emptyIcon,0,Qt.AlignmentFlag.AlignCenter)
        self.emptyTitle = label("正在读取本地记录…","subhead")
        self.emptyHint = label("")
        for w in (self.emptyTitle,self.emptyHint):
            blank.addWidget(w,0,Qt.AlignmentFlag.AlignCenter)
        blank.addStretch()
        body.addWidget(self.table)
        body.addWidget(self.empty,1)
        self.total = label("仅统计已核实并绑定货源的闲鱼商品")
        body.addWidget(self.total)
        outer.addWidget(content,1)
        self.cards[0].setChecked(True)
        self.table.hide()

    def update_jobs(self, jobs):
        from .progress import families,preferred
        listings=[j for j in jobs if j["step"]==19]
        active=[j for j in jobs if j["step"] not in (0,19)]
        jobs=listings+[preferred(rows) for rows in families(active).values()]
        self.jobs = jobs
        for i,number in enumerate(self.counters):
            number.setText(str(sum(bucket(j["step"])==i for j in jobs)))
        self.display()

    def filter(self, mode):
        self.mode = mode
        self.search.clear()
        self.display()

    def display(self):
        for i,card in enumerate(self.cards):
            card.setChecked(i==self.mode)
        self.heading.setText(self.cards[self.mode].accessibleName())
        q = self.search.text().strip().casefold()
        self.rows = [j for j in self.jobs if bucket(j["step"])==self.mode and
                     any(q in str(j.get(k,"")).casefold() for k in
                         ("title","variant","shop","source","item","url","listing"))]
        self.rows.sort(key=lambda j:j.get("bound_at",""),reverse=True)
        self.table.setRowCount(len(self.rows))
        self.table.setHorizontalHeaderLabels(["商品 / 规格","货源店铺","闲鱼 ID" if not self.mode else "当前步骤",
                                              "单件成本","单件售价","操作"])
        for r,j in enumerate(self.rows):
            text = j.get("title") or j.get("snapshot",{}).get("title") or "1688 商品"
            values = [text+"\n"+(j.get("variant") or j["source"]),j.get("shop","—"),
                      j["item"] if not self.mode else STEPS[j["step"]]]
            for k in ("costs","prices"):
                cents = j.get(k,{}).get("1")
                format_value = sale_price if k=="prices" else money
                values.append("¥ "+format_value(cents) if cents is not None else "—")
            for c,v in enumerate(values):
                item = QTableWidgetItem(v)
                item.setToolTip(v + ("\n绑定时间："+j["bound_at"] if c==0 and j.get("bound_at") else ""))
                if c==0 and j.get("images"):
                    item.setIcon(QIcon(j["images"][0]))
                    item.setData(Qt.UserRole, j["images"][0])
                self.table.setItem(r,c,item)
            btn = named(QPushButton("查看货源" if not self.mode else "继续处理"),"link")
            btn.clicked.connect(lambda _,key=j["id"]:self.selected.emit(key))
            self.table.setCellWidget(r,5,btn)
        self.table.setVisible(bool(self.rows))
        self.empty.setVisible(not self.rows)
        self.emptyTitle.setText("没有匹配的记录" if q else
            ["还没有已铺货商品","暂无待处理任务","没有待核实的发布"][self.mode])
        self.emptyHint.setText("试试其他关键词" if q else
            ["商品发布并绑定货源后，会在这里显示。","点击「新建铺货」添加 1688 商品。","等待确认发布结果的商品会在这里显示。"][self.mode])
        self.total.setText(f"共 {len(self.rows)} 条   ·   "+["已核实并绑定货源，价格为发布时记录","按 1688 链接统计，拆分后仍为一条任务","核实前请勿重复发布"][self.mode])
