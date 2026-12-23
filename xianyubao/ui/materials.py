from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QDialog, QHeaderView, QLabel, QListView, QListWidget,
    QListWidgetItem, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ..domain.quotes import money, sale_price


class Materials(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 0)
        self.heading = QLabel()
        self.heading.setTextFormat(Qt.TextFormat.PlainText)
        self.heading.setObjectName("subhead")
        layout.addWidget(self.heading)
        self.strip = strip = QListWidget()
        strip.setViewMode(QListView.ViewMode.IconMode)
        strip.setMovement(QListView.Movement.Static)
        strip.setWrapping(False)
        strip.setGridSize(QSize(106, 116))
        strip.setIconSize(QSize(84, 84))
        strip.setFixedHeight(142)
        strip.setStyleSheet("QListWidget{padding:0} QListWidget::item{padding:2px}")
        strip.itemClicked.connect(self.preview)
        layout.addWidget(strip)
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.note.setObjectName("muted")
        layout.addWidget(self.note)
        self.table = table = QTableWidget(0, 5)
        table.setHorizontalHeaderLabels(["规格", "采购价", "运费", "单件成本", "建议售价"])
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        table.verticalHeader().setDefaultSectionSize(40)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.setShowGrid(False)
        for i in range(1, 5):
            table.setColumnWidth(i, 90)
        layout.addWidget(table, 1)

    def load(self, job):
        self.assets = job["materials"]
        members = job["members"]
        self.heading.setText(f"{job['title']}   ·   {len(members)} 款")
        self.strip.clear()
        for index, asset in enumerate(self.assets):
            label = "主图" if index == 0 else (f"规格 {index+1}" if asset["spec"] else asset["role"])
            item = QListWidgetItem(label)
            if asset.get("path"):
                item.setIcon(QIcon(asset["path"]))
            else:
                item.setText(label+" · 缺图")
            item.setToolTip(asset["spec"] or asset["role"])
            self.strip.addItem(item)
        self.note.setText(job.get("material_note") or "点击图片放大查看，规格序号对应下方价格表。")
        self.table.setRowCount(len(members))
        for i, row in enumerate(members):
            values = [row["spec"], row.get("price") or "—", row.get("shipping") or "—"]
            for key, format_value in (("cost", money), ("sale", sale_price)):
                values.append("¥"+format_value(row[key]) if row.get(key) is not None else "待核价")
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(row.get("pending") or value)
                self.table.setItem(i, col, item)

    def preview(self, item):
        asset = self.assets[self.strip.row(item)]
        pixmap = QPixmap(asset.get("path", ""))
        if pixmap.isNull():
            self.note.setText("当前素材没有本地预览")
            return
        dialog = QDialog(self)
        dialog.setWindowTitle(asset["spec"] or asset["role"])
        image = QLabel()
        image.setPixmap(pixmap.scaled(640, 520, Qt.AspectRatioMode.KeepAspectRatio,
                                      Qt.TransformationMode.SmoothTransformation))
        QVBoxLayout(dialog).addWidget(image)
        dialog.exec()
