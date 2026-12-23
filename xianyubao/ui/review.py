from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QTableWidget,QTableWidgetItem,QWidget,QVBoxLayout,
                              QHeaderView,QLabel,QLineEdit,QPushButton,QHBoxLayout)


class SplitReview(QWidget):
    fields=("spec","group","price","shipping","minimum","stock","sku")

    def __init__(self):
        super().__init__()
        layout=QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        self.summary=QLabel()
        self.summary.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.summary)
        line=QHBoxLayout()
        self.shop=QLineEdit()
        self.shop.setPlaceholderText("1688 店铺名（未识别可补录）")
        line.addWidget(self.shop)
        self.add=QPushButton("补录规格")
        self.add.clicked.connect(lambda:self.append({}))
        line.addWidget(self.add)
        layout.addLayout(line)
        self.table=QTableWidget(0,7)
        self.table.setHorizontalHeaderLabels(["原规格","售卖产品名","采购价","运费","起批","库存","SKU"])
        self.table.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setMinimumSectionSize(58)
        for col,width in enumerate([145,160,80,72,58,62,110]):
            self.table.setColumnWidth(col,width)
        self.table.itemChanged.connect(self.count)
        layout.addWidget(self.table,1)

    def append(self,row,locked=False):
        i=self.table.rowCount()
        self.table.insertRow(i)
        for col,key in enumerate(self.fields):
            cell=QTableWidgetItem(str(row.get(key,"")))
            if (col==0 and row.get("spec")) or (locked and col==1):
                cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(i,col,cell)
        self.count()

    def count(self,*_):
        cells=[self.table.item(i,1) for i in range(self.table.rowCount())]
        names=[c.text().strip() for c in cells if c and c.text().strip()]
        self.summary.setText(f"共 {len(cells)} 个规格    →    {len(set(names))} 个售卖产品    ·    排除 {len(cells)-len(names)} 项")

    def load(self,job):
        self.table.setRowCount(0)
        self.shop.setText(job.get("shop",""))
        locked=job["step"]==7
        self.add.setVisible(not locked)
        self.shop.setReadOnly(locked)
        for row in (job["members"] if locked else job["proposal"]):
            self.append(row,locked)
        if not self.table.rowCount():
            self.append({})

    def values(self):
        return [{key:self.table.item(i,c).text().strip() for c,key in enumerate(self.fields)}
                for i in range(self.table.rowCount())]
