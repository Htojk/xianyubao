from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QHeaderView, QLabel, QTableWidget, QTableWidgetItem,
                               QHBoxLayout, QMessageBox, QPushButton, QVBoxLayout, QWidget)

from .preview import PhotoStrip
from ..domain.freight import displayed
from ..domain.sale import recover_estimates
from ..domain.quotes import money, sale_price


class Materials(QWidget):
    def __init__(self,task=None):
        super().__init__()
        self.task=task
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 0)
        self.heading = QLabel()
        self.heading.setTextFormat(Qt.TextFormat.PlainText)
        self.heading.setObjectName("subhead")
        line=QHBoxLayout()
        line.addWidget(self.heading,1)
        self.heading.setMinimumWidth(0)
        self.edit=QPushButton("调整图片")
        self.edit.clicked.connect(self.edit_images)
        self.match=QPushButton("重新选图")
        self.match.clicked.connect(self.rematch)
        line.addWidget(self.match)
        line.addWidget(self.edit)
        layout.addLayout(line)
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

    def edit_images(self):
        from .photo_edit import PhotoEditor
        job=self.job
        dialog=PhotoEditor(self,job)
        if dialog.exec():
            self.task.send(dict(action="save_photos",id=job["id"],rev=job["rev"],selection=dialog.selection))
        dialog.deleteLater()

    def rematch(self):
        job=self.job
        if QMessageBox.question(self,"重新选图","将按分组重新选择图片，替换当前商品图顺序。继续吗？")==QMessageBox.Yes:
            self.task.send(dict(action="match_photos",id=job["id"],rev=job["rev"]))

    def load(self, job):
        self.job=job
        for button in (self.edit,self.match):
            button.setEnabled(bool(self.task and job.get("auto") and job["step"]==10 and not job.get("seller")))
        self.assets = job["materials"]
        members = recover_estimates(job)["members"]
        self.heading.setText(f"{job['title']}   ·   {len(members)} 款")
        self.strip.clear()
        by_path={a["path"]:a for a in self.assets if a.get("path")}
        for index,path in enumerate(job.get("photo_order",list(by_path)[:9])):
            asset=by_path[path]
            label="主图" if index==0 else asset.get("role","附图")
            self.strip.add_photo(path,asset.get("spec") or label,label)
        self.note.setText(job.get("material_note") or "点击放大，调整图片可更换主图和排序。")
        if "photo_order" not in job and self.match.isEnabled():
            self.note.setText("旧版草稿保留原有选图。点击「重新选图」可按当前分组重新选择。")
        fee=displayed(job.get("snapshot",{}))
        if any(r.get("estimated") for r in members):
            self.note.setText(self.note.text()+" 运费按起步价估算。")
        self.table.setRowCount(len(members))
        for i, row in enumerate(members):
            values = [row["spec"], row.get("price") or "—", row.get("shipping") or fee or "—"]
            for key, format_value in (("cost", money), ("sale", sale_price)):
                values.append(("约¥" if row.get("estimated") else "¥")+format_value(row[key]) if row.get(key) is not None else "待核价")
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(row.get("pending") or value)
                self.table.setItem(i, col, item)
