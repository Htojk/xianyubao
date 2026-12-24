"""Read-only projection of the collected offer. Never fetch images from the UI."""
import re
from decimal import Decimal
from ..domain.freight import displayed
from ..domain.location import label as location_label
from .preview import IconPreview, show_photo, spec_paths

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (QApplication, QHeaderView, QHBoxLayout, QLabel,
                               QPushButton, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)


class Cover(QLabel):
    path = ""

    def mouseReleaseEvent(self, event):
        if self.path and event.button() == Qt.LeftButton:
            show_photo(self, self.path, self.toolTip())
        else:
            super().mouseReleaseEvent(event)


def price_text(snap):
    listed = snap.get("display_price")
    if listed:
        return "¥" + listed.lstrip("￥¥").replace("~", "  ~  ")
    values = [Decimal(row["price"]) for row in snap.get("offers", {}).values() if row.get("price")]
    if not values:
        return "价格待核实"
    low, high = min(values), max(values)
    label = f"¥{low:.2f}" + (f" ~ ¥{high:.2f}" if low != high else "")
    return label + ("  (部分规格)" if len(values) < len(snap["specs"]) else "")


def label(style=""):
    widget = QLabel()
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setObjectName(style)
    widget.setWordWrap(True)
    widget.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return widget


class CaptureView(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 0)
        top = QHBoxLayout()
        self.preview = Cover()
        self.preview.setFixedSize(120, 120)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setStyleSheet("background:#f5f7fa;color:#748398;border-radius:10px")
        top.addWidget(self.preview)
        top.setSpacing(16)
        info = QVBoxLayout()
        self.title = label("subhead")
        self.price = label()
        self.price.setStyleSheet("font-size:18pt;font-weight:700;color:#e54b16")
        self.meta = label("muted")
        for item in (self.title, self.price, self.meta):
            info.addWidget(item)
        top.addLayout(info, 1)
        layout.addLayout(top)
        self.table = table = QTableWidget(0, 4)
        table.setHorizontalHeaderLabels(["规格图片 / 名称", "采购单价", "库存", "图片链接"])
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        table.verticalHeader().hide()
        table.verticalHeader().setDefaultSectionSize(56)
        table.setShowGrid(False)
        table.setWordWrap(False)
        table.setIconSize(QSize(42, 42))
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        table.horizontalHeader().setMinimumSectionSize(85)
        table.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        table.setColumnWidth(3, 110)
        table.currentCellChanged.connect(self.select)
        self.icons = IconPreview(table)
        table.cellClicked.connect(self.copy_link)
        layout.addWidget(table, 1)
        foot = QHBoxLayout()
        self.status = label("muted")
        foot.addWidget(self.status, 1)
        evidence = QPushButton("采集原文")
        evidence.clicked.connect(self.show_evidence)
        foot.addWidget(evidence)
        layout.addLayout(foot)

    def load(self, job):
        snap = self.snap = job["snapshot"]
        self.url = job.get("url", "")
        self.title.setText(snap.get("title") or "未识别商品名")
        self.price.setText(price_text(snap))
        self.specs = snap.get("specs", [])
        self.links = snap.get("spec_images", {})
        shop = job.get("shop") or snap.get("shop")
        minimum = next((s for s in snap.get("evidence", []) if re.fullmatch(r"\d+\s*.起批", s)), "")
        fee = displayed(snap)
        freight = ("包邮" if fee=="0" else "运费 ¥"+fee) if fee else "运费待核实"
        location = location_label(snap.get("location") or {})
        self.meta.setText("   ·   ".join(filter(None, [shop, location, minimum, freight, snap.get("layout"), f"{len(self.specs)} 个规格",
                            f"{len(self.links)} 条图片链接"])))
        self.paths = spec_paths(snap)
        self.preview.path = ""
        self.preview.setToolTip("")
        self.preview.unsetCursor()
        self.preview.setText("暂无规格图")
        self.status.setText("点击规格预览图片")
        table = self.table
        table.setRowCount(0)
        table.setRowCount(len(self.specs))
        for i, spec in enumerate(self.specs):
            row = snap.get("offers", {}).get(spec, {})
            link = self.links.get(spec)
            name = QTableWidgetItem(spec or "未识别规格")
            name.setToolTip(spec)
            if path := self.paths.get(spec):
                name.setIcon(QIcon(path))
                name.setData(Qt.UserRole, path)
            table.setItem(i, 0, name)
            price = row.get("price")
            cost = QTableWidgetItem(f"¥{Decimal(price):.2f}" if price else "待核实")
            cost.setForeground(QColor("#d94713" if price else "#778399"))
            table.setItem(i, 1, cost)
            table.setItem(i, 2, QTableWidgetItem(row.get("stock") or "—"))
            action = QTableWidgetItem("复制链接" if link else "—")
            action.setToolTip(link or "未采集到图片链接")
            action.setForeground(QColor("#1762ac" if link else "#778399"))
            table.setItem(i, 3, action)
        if self.specs:
            table.setCurrentCell(0, 0)

    def select(self, row, *_):
        if row < 0:
            return
        spec = self.specs[row]
        self.preview.path = self.paths.get(spec, "")
        self.preview.setCursor(Qt.PointingHandCursor if self.preview.path else Qt.ArrowCursor)
        self.preview.setToolTip(spec)
        photo = QPixmap(self.preview.path) if self.preview.path else QPixmap()
        if photo.isNull():
            self.preview.setText("预览不可用" if self.links.get(spec) else "暂无规格图")
        else:
            self.preview.setPixmap(photo.scaled(116, 116, Qt.AspectRatioMode.KeepAspectRatio,
                                                Qt.TransformationMode.SmoothTransformation))
        self.status.setText("当前规格   " + (spec or "未识别"))

    def copy_link(self, row, column):
        url = self.links.get(self.specs[row])
        if column == 3 and url:
            QApplication.clipboard().setText(url)
            self.status.setText("已复制图片链接   " + self.specs[row])

    def show_evidence(self):
        from PySide6.QtWidgets import QDialog, QPlainTextEdit
        dialog = QDialog(self)
        dialog.setWindowTitle("采集原文")
        dialog.resize(500, 440)
        view = QPlainTextEdit()
        view.setReadOnly(True)
        view.setPlainText("\n".join([self.url, self.snap.get("captured", ""), *self.snap.get("evidence", [])]))
        QVBoxLayout(dialog).addWidget(view)
        dialog.exec()
