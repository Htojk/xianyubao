from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QHeaderView, QLabel, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from .preview import PhotoStrip
from ..domain.freight import displayed
from ..domain.sale import recover_estimates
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
        self.strip = PhotoStrip()
        layout.addWidget(self.strip)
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
        members = recover_estimates(job)["members"]
        self.heading.setText(f"{job['title']}   ·   {len(members)} 款")
        self.strip.clear()
        for index, asset in enumerate(self.assets):
            label = "主图" if index == 0 else (f"规格 {index+1}" if asset["spec"] else asset["role"])
            self.strip.add_photo(asset.get("path"), asset["spec"] or asset["role"], label)
        self.note.setText(job.get("material_note") or "点击图片放大查看，规格序号对应下方价格表。")
        fee=displayed(job.get("snapshot",{}))
        if any(r.get("estimated") for r in members):
            self.note.setText("按运费起步价估算，实际成本和售价需按收货地区核实。")
        self.table.setRowCount(len(members))
        for i, row in enumerate(members):
            values = [row["spec"], row.get("price") or "—", row.get("shipping") or fee or "—"]
            for key, format_value in (("cost", money), ("sale", sale_price)):
                values.append(("约¥" if row.get("estimated") else "¥")+format_value(row[key]) if row.get(key) is not None else "待核价")
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(row.get("pending") or value)
                self.table.setItem(i, col, item)
