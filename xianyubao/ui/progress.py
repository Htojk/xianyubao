"""Task centre projections. Product jobs stay independent in the worker."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox,QHBoxLayout,QLabel,QMessageBox,
                               QPlainTextEdit,QPushButton,QStackedWidget,QVBoxLayout,QWidget)


PHASES = ("商品采集","规格拆分","素材定价","文案复核","发布确认","结果核验","货源记录")


def phase(step):
    if not step:
        return 1
    return next(i for i,end in enumerate((3,5,8,11,14,18,19)) if step<=end)


def family_id(job):
    return job.get("parent",job["id"])


def families(jobs):
    grouped={}
    for j in jobs:
        grouped.setdefault(family_id(j),[]).append(j)
    return grouped


def preferred(rows):
    return min(rows,key=lambda j:(
        0 if 14<=j["step"]<=18 else 1 if j["step"]==13 else
        2 if j.get("error") else 3 if j["step"] not in (0,19) else
        4 if j["step"]==19 else 5,j["id"]))


def summary(j,parent,index):
    snap=j.get("snapshot",{})
    if index==0:
        return "\n".join([snap.get("title","尚未获取商品名"),j.get("url",""),
            "采集时间  "+snap.get("captured","—"),"店铺  "+j.get("shop",snap.get("shop","—")),
            "发货地  "+((snap.get("location") or {}).get("label","待识别")),
            "",f"原始规格（{len(snap.get('specs',[]))}）",*snap.get("specs",[]),
            "", "页面价格、库存与运费",*snap.get("evidence",[])])
    if index==1:
        lines=[parent.get("title",""),parent.get("origin",""),""]
        for title,product in parent.get("products",{}).items():
            lines.extend([title,"    "+product["variant"],""])
        if not parent.get("products"):
            lines.extend(parent.get("variants",{}).keys())
        return "\n".join(lines)
    if index==2:
        return "\n".join([j.get("terms","尚未取得采购条件"),"",
            f"已处理图片（{len(j.get('images',[]))}）",*j.get("images",[])])
    if index==3:
        return j.get("writer","商品文案")+"\n\n"+j.get("draft","等待生成")
    if index==4:
        return "发布账号  "+j.get("account","待确认")+"\n\n"+j.get("draft","")
    if index==5:
        return "\n".join(["已核实" if j.get("item") else "尚未取得明确结果",
            j.get("verification") or "提交记录  "+j.get("attempt","—"),j.get("listing",""),*j.get("candidates",[])])
    return j.get("listing","")+"\n"+j.get("url","")


class Progress(QWidget):
    def __init__(self,task,form):
        super().__init__()
        self.task=task
        self.rows=[]
        self.active={}
        layout=QVBoxLayout(self)
        layout.setContentsMargins(8,0,0,0)
        layout.setSpacing(10)
        top=QHBoxLayout()
        self.caption=QLabel()
        self.caption.setObjectName("subhead")
        self.caption.setTextFormat(Qt.TextFormat.PlainText)
        self.remove=QPushButton("移除任务")
        self.remove.setObjectName("remove")
        self.remove.clicked.connect(self.confirm_remove)
        top.addWidget(self.caption,1)
        top.addWidget(self.remove)
        layout.addLayout(top)
        self.products=QComboBox()
        self.products.currentIndexChanged.connect(self.choose)
        self.products.activated.connect(self.freeze)
        layout.addWidget(self.products)
        steps=QHBoxLayout()
        steps.setSpacing(3)
        self.buttons=[]
        for i,text in enumerate(PHASES):
            button=QPushButton(text)
            button.setObjectName("stage")
            button.setCheckable(True)
            button.clicked.connect(self.freeze)
            button.clicked.connect(lambda _,idx=i:self.inspect(idx))
            steps.addWidget(button,1)
            self.buttons.append(button)
        layout.addLayout(steps)
        self.detail=QPlainTextEdit()
        self.detail.setReadOnly(True)
        self.pages=QStackedWidget()
        self.pages.addWidget(form)
        self.pages.addWidget(self.detail)
        from .capture import CaptureView
        self.capture=CaptureView()
        self.pages.addWidget(self.capture)
        from .review import SplitReview
        self.group_history=SplitReview(history=True)
        self.pages.addWidget(self.group_history)
        from .materials import Materials
        self.materials=Materials(task)
        self.pages.addWidget(self.materials)
        from .seller import SellerReview
        self.seller=SellerReview(task)
        self.pages.addWidget(self.seller)
        layout.addWidget(self.pages,1)

    def show_family(self,rows,key=None):
        self.rows=rows
        products=sorted([j for j in rows if j.get("parent")],key=lambda j:(len(j["id"]),j["id"]))
        self.products.blockSignals(True)
        self.products.clear()
        self.products.setVisible(bool(products))
        for j in products:
            detail=f"{len(j['members'])} 款" if j.get("members") else j.get("variant","")
            name=j.get("title","")+"  ·  "+detail
            self.products.addItem(f"{self.task.status(j)}    {name[:64]}",j["id"])
        if rows:
            root=family_id(rows[0])
            key=key or self.active.get(root)
            target=next((j for j in products if j["id"]==key),None) or preferred(rows)
            self.products.setCurrentIndex(self.products.findData(target["id"]))
            self.active[root]=target["id"]
        self.products.blockSignals(False)
        self.task.render()

    def freeze(self,*_):
        self.task.follow=False

    def choose(self):
        if self.rows:
            on_seller=self.pages.currentWidget()==self.seller
            self.active[family_id(self.rows[0])]=self.products.currentData()
            self.task.render()
            if on_seller and self.buttons[4].isEnabled():
                self.inspect(4)

    def update_view(self,j):
        rows=self.rows
        n=j.get("step",2)
        done=sum(r["step"]==19 for r in rows)
        self.caption.setText(f"1688  ·  {j.get('source','')}     已铺货 {done} / {self.products.count()} 个产品"
                             if self.products.count() else "1688  ·  "+j.get("source","请选择任务"))
        if j.get("step")==10 and j.get("auto"):
            ready=sum(r["step"]==10 for r in rows)
            self.caption.setText(f"1688  ·  {j['source']}     本地草稿 {ready} / {self.products.count()}")
        self.remove.setVisible(bool(rows))
        self.remove.setEnabled(not self.task.busy and not any(14<=r["step"]<=18 for r in rows))
        self.remove.setToolTip("发布结果尚未核实，请先核实后移除" if not self.remove.isEnabled() else "移除这条链接的整个任务")
        for i,b in enumerate(self.buttons):
            can_fill=i==4 and n==10 and j.get("auto") and j.get("parent") and j.get("members")
            can_verify=i==5 and n==10 and j.get("seller") and not self.task.busy
            b.setEnabled(bool(j) and (i<=phase(n) or bool(can_fill) or bool(can_verify)))
            b.setText(("✓ " if i<phase(n) or n==19 else "")+PHASES[i])
        self.inspect(4 if n==10 and j.get("seller") else phase(n))

    def inspect(self,index):
        j=self.task.current()
        for i,b in enumerate(self.buttons):
            b.setChecked(i==index)
        if index==5 and j.get("step")==10 and j.get("seller"):
            self.seller.verify_result()
            return
        history=index!=phase(j.get("step",2))
        if index==4 and j.get("step")==10 and j.get("members"):
            self.seller.load(j,self.rows)
            self.pages.setCurrentWidget(self.seller)
            return
        if index==0 and j.get("snapshot") and history:
            self.capture.load(j)
            self.pages.setCurrentWidget(self.capture)
            return
        if index==2 and history and j.get("materials"):
            self.materials.load(j)
            self.pages.setCurrentWidget(self.materials)
            return
        if history:
            parent=next((r for r in self.rows if "parent" not in r),j)
            if index==1 and parent.get("products"):
                self.group_history.load(parent)
                self.pages.setCurrentWidget(self.group_history)
                return
            self.detail.setPlainText(summary(j,parent,index))
        self.pages.setCurrentIndex(int(history))

    def confirm_remove(self):
        if not self.rows or self.task.busy:
            return
        root=family_id(self.rows[0])
        versions={j["id"]:j["rev"] for j in self.rows}
        answer=QMessageBox.question(self,"移除铺货任务",
            f"移除 1688 商品 {self.rows[0]['source']} 的全部任务进度和未发布草稿？\n"
            "已绑定货源仍可在工作台查询，闲鱼商品不会下架。可重新导入该链接。",
            QMessageBox.Yes | QMessageBox.No,QMessageBox.No)
        if answer==QMessageBox.Yes:
            self.task.send(dict(action="remove",root=root,versions=versions))
