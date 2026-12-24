"""Edit one listing, keeping its quote block outside the editable fields."""
from PySide6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel, QPlainTextEdit,
                               QPushButton, QVBoxLayout, QWidget)

from ..domain.copy import MAX_COPY, old_pricing, pricing
from ..domain.quotes import money


class CopyReview(QWidget):
    def __init__(self):
        super().__init__()
        self.quote = ""
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        layout.setSpacing(14)
        left = QVBoxLayout()
        left.setSpacing(5)
        self.fields = []
        for title, stretch in (("商品标题与使用需求", 4), ("本组卖点与选款建议", 5), ("交易提醒", 2)):
            label = QLabel(title)
            label.setStyleSheet("color:#146856;font-weight:700" if stretch==4 else "font-weight:600")
            left.addWidget(label)
            field = QPlainTextEdit()
            field.setAccessibleName(title)
            field.setMinimumHeight(40)
            field.setStyleSheet("QPlainTextEdit{padding:4px;} QPlainTextEdit:focus{border:1px solid #1b9179;}")
            field.textChanged.connect(self.update_preview)
            self.fields.append(field)
            left.addWidget(field,stretch)
        layout.addLayout(left, 10)
        card = QFrame()
        card.setObjectName("card")
        pane = QVBoxLayout(card)
        top = QHBoxLayout()
        self.count = QLabel()
        self.count.setStyleSheet("font-weight:600")
        top.addWidget(self.count,1)
        self.copy = QPushButton("复制全文")
        self.copy.setStyleSheet("padding:5px 10px;color:#106854;background:#e1f4ee;")
        self.copy.clicked.connect(self.copy_text)
        top.addWidget(self.copy)
        pane.addLayout(top)
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setStyleSheet("border:0;padding:0;background:white;")
        pane.addWidget(self.preview,1)
        self.price_info = QLabel()
        self.price_info.setObjectName("muted")
        self.price_info.setWordWrap(True)
        pane.addWidget(self.price_info)
        layout.addWidget(card,11)

    def load(self, job, edits=None):
        blocks = job["draft"].strip().split("\n\n")
        self.quote = pricing(job)
        if len(blocks)!=4 or blocks[2] not in (self.quote,pricing(job,money),old_pricing(job),old_pricing(job,money)):
            return False
        self.original = (blocks[0], blocks[1], blocks[3])
        for field, text in zip(self.fields, edits if edits is not None else self.original):
            field.setPlainText(text)
        self.update_preview()
        return True

    def values(self):
        return tuple(field.toPlainText() for field in self.fields)

    def text(self):
        opening, selling, note = ("\n".join(line.strip() for line in s.splitlines() if line.strip()) for s in self.values())
        return "\n\n".join([opening,selling,self.quote,note])

    def update_preview(self):
        text = self.text()
        self.preview.setPlainText(text)
        self.copy.setText("复制全文")
        self.count.setText(f"全文预览  ·  {len(text)} / {MAX_COPY} 字")
        empty = any(not item.strip() for item in self.values())
        self.copy.setEnabled(not empty and len(text)<=MAX_COPY)
        if len(text)>MAX_COPY:
            self.price_info.setText(f"超出 {len(text)-MAX_COPY} 字，请精简后复制或保存")
        elif empty:
            self.price_info.setText("请补齐开场、卖点和交易提醒")
        else:
            self.price_info.setText("报价自动填入  ·  "+("修改未保存" if self.values()!=self.original else "只保存到本地"))

    def copy_text(self):
        QApplication.clipboard().setText(self.text())
        self.copy.setText("已复制")
