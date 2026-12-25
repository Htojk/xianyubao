import os
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QComboBox,QHeaderView,QHBoxLayout,QLabel,QMessageBox,
    QPushButton,QSpinBox,QTableWidget,QTableWidgetItem,QVBoxLayout,QWidget)
from .preview import IconPreview
from ..adapters.photos import cached_job
from ..domain.seller import DEFAULT_STOCK,options,plan
from ..domain.quotes import sale_price


def local_draft(job):
    return cached_job(job,Path(os.environ.get("LOCALAPPDATA",""))/"XianhuoTai")


class SellerReview(QWidget):
    def __init__(self,task):
        super().__init__()
        self.task=task
        self.axes={}
        layout=QVBoxLayout(self)
        layout.setContentsMargins(0,4,0,0)
        self.title=QLabel()
        self.title.setObjectName("subhead")
        self.title.setTextFormat(Qt.PlainText)
        self.title.setWordWrap(True)
        layout.addWidget(self.title)
        line=QHBoxLayout()
        self.axis=QComboBox()
        self.axis.setEditable(True)
        self.axis.setMinimumContentsLength(7)
        self.axis.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.axis.setInsertPolicy(QComboBox.NoInsert)
        self.axis.setToolTip("可输入自定义规格名称，最多 4 个字。下方各款规格值不受此限制。")
        self.axis.addItems(["颜色","款式","尺码","容量","大小","份数","总量","高度"])
        self.axis.currentTextChanged.connect(self.axis_changed)
        self.stock=QSpinBox()
        self.stock.setRange(1,9999)
        self.stock.setValue(DEFAULT_STOCK)
        login=QPushButton("登录卖家工作台")
        login.clicked.connect(lambda:self.task.send(dict(action="seller_login")))
        self.stock_label=QLabel("每款库存")
        for widget in (QLabel("规格名（可填1–4字）"),self.axis,self.stock_label,self.stock):
            line.addWidget(widget)
        line.addStretch()
        self.repair=QPushButton("补填描述")
        self.repair.clicked.connect(self.repair_description)
        line.addWidget(self.repair)
        line.addWidget(login)
        layout.addLayout(line)
        self.table=t=QTableWidget(0,4)
        t.setHorizontalHeaderLabels(["商家图 / 规格值","1688 原规格","售价 ¥","货源库存"])
        t.horizontalHeader().setSectionResizeMode(1,QHeaderView.Stretch)
        t.setColumnWidth(0,185)
        t.setColumnWidth(2,85)
        t.setIconSize(QSize(48,48))
        t.verticalHeader().setDefaultSectionSize(56)
        t.setEditTriggers(QTableWidget.NoEditTriggers)
        t.setSelectionBehavior(QTableWidget.SelectRows)
        self.icons=IconPreview(t)
        layout.addWidget(t,1)
        self.note=QLabel()
        self.note.setWordWrap(True)
        self.note.setTextFormat(Qt.PlainText)
        layout.addWidget(self.note)
        actions=QHBoxLayout()
        self.reset=QPushButton("解除填写记录")
        self.reset.clicked.connect(self.release)
        self.one=QPushButton("填写当前商品")
        self.one.clicked.connect(self.open_one)
        self.all=QPushButton("填写全部待填商品")
        self.all.setObjectName("primary")
        self.all.clicked.connect(lambda:self.start(True))
        self.verify=QPushButton("重新自动核验")
        self.verify.setObjectName("primary")
        self.verify.clicked.connect(self.verify_result)
        for button in (self.reset,self.one,self.all,self.verify):
            actions.addWidget(button)
        layout.addLayout(actions)

    def axis_changed(self,value):
        self.axes[self.job["id"]]=value.strip()
        self.axis.setStyleSheet("border:1px solid #dc2626" if len(value.strip())>4 else "")

    def load(self,job,rows):
        self.stock.setValue(DEFAULT_STOCK)
        self.job=job
        self.family=[r for r in rows if r.get("parent")]
        self.pending=[r for r in self.family if not r.get("seller")]
        rec=job.get("seller") or {}
        axis,labels=options(job)
        local=local_draft(job)
        paths={a["spec"]:a.get("path") for a in local["materials"] if a.get("spec")}
        missing=rec.get("missing",False) if rec else any(not paths.get(m["spec"]) for m in job["members"])
        self.stock_label.setText("整条库存" if missing else "每款库存")
        if rec and not self.pending:
            self.stock.setValue(rec["stock"])
        self.stock.setEnabled(not rec or bool(self.pending))
        self.axis.blockSignals(True)
        self.axis.setCurrentText("无规格" if missing else rec.get("axis") or self.axes.get(job["id"],axis))
        self.axis.setStyleSheet("border:1px solid #dc2626" if len(self.axis.currentText().strip())>4 else "")
        self.axis.blockSignals(False)
        self.axis.setEnabled(not missing and not rec and len(labels)>1)
        self.title.setText(f"计划 {len(self.family)} 条商品链接   ·   {rec.get('status','待填写')}   ·   "+job["draft"].splitlines()[0][:55])
        self.table.setRowCount(len(labels))
        from ..domain.seller import location_for_snapshot
        from ..domain.location import label
        self.title.setText(self.title.text()+"   ·   "+(rec.get("location") or label(location_for_snapshot(job["snapshot"]))))
        for i,(label,row) in enumerate(zip(labels,job["members"])):
            path=paths.get(row["spec"])
            price=sale_price(row["sale"]) if row.get("sale") else "待核价"
            for col,value in enumerate((label if path else "缺图 · "+label,row["spec"],price,row.get("stock",""))):
                cell=QTableWidgetItem(str(value))
                cell.setToolTip(str(value))
                if col==0 and path:
                    cell.setIcon(QIcon(path))
                    cell.setData(Qt.UserRole,path)
                self.table.setItem(i,col,cell)
        self.repair.setVisible(bool(rec))
        self.verify.setVisible(bool(rec))
        self.reset.setVisible(bool(rec))
        self.one.setText("查看闲鱼表单" if rec else "填写当前商品")
        self.all.setVisible(len(self.family)>1 and bool(self.pending))
        self.one.setObjectName("primary" if len(self.family)==1 else "secondary")
        self.all.setEnabled(bool(self.pending))
        self.all.setText(f"填写全部待填商品（{len(self.pending)}）")
        self.note.setText((rec.get("reason") or f"本次每款库存 {rec['stock']}。请核对工作台表单、类目、发货设置和所在地。" if rec else
            "每组打开独立表单。使用已保存的采购信息，不重查库存，逐款上传图片。请在工作台核对类目、运费和所在地。")+" 不会自动发布。")

        if missing:
            prices=[m.get("sale") for m in job["members"]]
            price=rec.get("price") or (sale_price(min(prices)) if all(prices) else "待核价")
            note=f"缺少规格图，整组按 1 条无规格商品填写，售价 ¥{price}。表格仅供核对原款式。"
            if not any(a.get("path") for a in local["materials"]):
                note+=" 请在「素材定价 → 调整图片」中选择主图。"
            if rec:
                note+=f" 已填表单库存设置为 {rec['stock']} 件。"
            self.note.setText(note+" "+rec.get("reason","")+" 不会自动发布。")

    def repair_description(self):
        self.task.send(dict(action="seller_description",id=self.job["id"],rev=self.job["rev"]))

    def verify_result(self):
        self.task.send(dict(action="seller_verify",id=self.job["id"],rev=self.job["rev"]))

    def open_one(self):
        if self.job.get("seller"):
            self.task.send(dict(action="seller_focus",id=self.job["id"]))
        else:
            self.start(False)

    def release(self):
        if QMessageBox.question(self,"解除记录","确认该商品未发布且已关闭旧表单？解除记录不会删除平台商品。",
                QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes:
            self.task.send(dict(action="seller_reset",id=self.job["id"],rev=self.job["rev"]))

    def start(self,batch):
        jobs=self.pending if batch else [self.job]
        versions={}
        singles={}
        for j in jobs:
            key=(j["id"],j["rev"])
            edits=self.task.copy_edits.get(key)
            if key==self.task.copy_key:
                edits=(self.task.editor.toPlainText() if self.task.copy_review.isHidden()
                       else self.task.copy_review.values())
            if isinstance(edits,tuple):
                blocks=j["draft"].strip().split("\n\n")
                changed=len(blocks)!=4 or edits!=(blocks[0],blocks[1],blocks[3])
            else:
                changed=edits is not None and edits!=j.get("draft")
            if changed:
                self.note.setText("请先保存修改过的文案 · "+j["title"])
                return
            try:
                data=plan(local_draft(j),self.axes.get(j["id"],""),self.stock.value())
                if data.get("missing"):
                    singles[j["id"]]=data["rows"][0]["price"]
            except ValueError as exc:
                self.note.setText(j.get("title","")+" · "+str(exc))
                return
            versions[j["id"]]=j["rev"]
        details=""
        if singles:
            details="\n缺图组不创建规格，按组内最低售价填写，库存按整条计算。\n"+"\n".join(
                f"{j['title']}  ¥{singles[j['id']]}" for j in jobs if j["id"] in singles)
        if QMessageBox.question(self,"确认填写闲鱼工作台",
                f"将向当前登录的卖家工作台上传 {len(jobs)} 组已保存的文案和图片，库存设置为 {self.stock.value()} 件。请确认账号和图片使用权。仅填写，不点击发布。"+details,
                QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes:
            self.task.send(dict(action="seller_fill",versions=versions,axes=self.axes,stock=self.stock.value(),singles=singles))
