import json
import sys

from PySide6.QtCore import QProcess, Signal
from PySide6.QtWidgets import (
    QApplication, QHeaderView, QLabel, QPlainTextEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)


class ImportWindow(QWidget):
    completed = Signal(list)
    def __init__(self):
        super().__init__()
        self.setWindowTitle("闲鱼宝 · 商品导入 0.10.3")
        self.resize(820, 540)
        layout = QVBoxLayout(self)
        heading = QLabel("新建铺货")
        heading.setObjectName("heading")
        layout.addWidget(heading)
        layout.setSpacing(14)
        layout.addWidget(QLabel("1688 商品链接 · 每行一条，支持电脑端和手机端，自动忽略空行"))
        self.links = QPlainTextEdit()
        self.links.setPlaceholderText("https://detail.1688.com/offer/123456789.html")
        self.button = QPushButton("导入并自动整理规格")
        self.button.setObjectName("primary")
        self.message = QLabel("导入后自动采集和分组，确认拆分后生成本地草稿，不会发布。")
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["原行号", "处理结果", "规范链接"])
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        for widget in (self.links, self.button, self.message, self.table):
            layout.addWidget(widget)
        self.process = QProcess(self)
        self.button.clicked.connect(self.submit)
        self.process.finished.connect(self.finish)
        self.process.errorOccurred.connect(self.error)

    def submit(self):
        text = self.links.toPlainText()
        if not text.strip():
            self.message.setText("请先粘贴商品链接。")
            return
        self.table.setRowCount(0)
        self.button.setEnabled(False)
        self.links.setReadOnly(True)
        self.message.setText("正在核对链接…")
        self.process.start(sys.executable, ["--ingest"] if getattr(sys, "frozen", False) else ["-m", "xianyubao.worker.ingest"])
        self.process.write(text.encode())
        self.process.closeWriteChannel()

    def error(self, *_):
        self.button.setEnabled(True)
        self.links.setReadOnly(False)
        self.message.setText("导入未确认，请检查本地数据目录和数据库版本后重试。")

    def finish(self, code, _status):
        if code:
            return self.error()
        try:
            result = json.loads(bytes(self.process.readAllStandardOutput()))
        except ValueError:
            return self.error()
        labels = {"created": "已入队", "duplicate": "已在队列", "invalid_url": "链接无效"}
        counts = dict.fromkeys(labels, 0)
        self.table.setRowCount(len(result["rows"]))
        for index, row in enumerate(result["rows"]):
            counts[row["status"]] += 1
            for col, value in enumerate((str(row["line"]), labels[row["status"]], row["url"])):
                self.table.setItem(index, col, QTableWidgetItem(value))
        summary = "   ".join(f"{labels[key]} {num}" for key, num in counts.items())
        self.message.setText(f"批次 {result['batch'][:8]} · {summary}")
        self.links.setReadOnly(False)
        self.button.setEnabled(True)

        self.completed.emit([r["task"] for r in result["rows"] if r["status"]=="created"])

    def closeEvent(self, event):
        if self.process.state() != QProcess.ProcessState.NotRunning:
            event.ignore()
        else:
            super().closeEvent(event)


def main():
    from .shell import Desktop
    from .style import STYLE
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    prefill = sys.argv[1] if len(sys.argv)==2 and sys.argv[1].startswith("https://") else ""
    window = Desktop(prefill)
    window.show()
    sys.exit(app.exec())
