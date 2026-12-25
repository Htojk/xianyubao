import os
from pathlib import Path
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QDialog,QFileDialog,QHBoxLayout,QLabel,QListWidget,
                               QListWidgetItem,QMessageBox,QPushButton,QVBoxLayout)
from ..adapters.photo_edit import candidates
from .preview import show_photo


class PhotoEditor(QDialog):
    def __init__(self,parent,job):
        super().__init__(parent)
        self.setWindowTitle("选择闲鱼商品图")
        self.resize(760,540)
        self.items=candidates(job,Path(os.environ.get("LOCALAPPDATA",""))/"XianhuoTai")
        layout=QVBoxLayout(self)
        layout.addWidget(QLabel("第一张为主图，拖动可排序，双击可放大。移出商品图不会删除规格绑定。"))
        panes=QHBoxLayout()
        layout.addLayout(panes,1)
        self.pool=QListWidget()
        self.chosen=QListWidget()
        self.chosen.setDragDropMode(QListWidget.InternalMove)
        self.chosen.setDefaultDropAction(Qt.MoveAction)
        for title,view in (("候选图库 · 包含其他款式",self.pool),("发布顺序 · 最多 9 张",self.chosen)):
            col=QVBoxLayout()
            panes.addLayout(col)
            col.addWidget(QLabel(title))
            view.setIconSize(QSize(74,74))
            view.itemDoubleClicked.connect(lambda item:show_photo(self,item.data(Qt.UserRole),item.text()))
            col.addWidget(view)
        for path,a in self.items.items():
            self.add(self.pool,path,a.get("spec") or a.get("role","图片"))
        initial=[a["path"] for a in job["materials"] if a.get("path")]
        for path in job.get("photo_order",job.get("images",initial))[:9]:
            if path in self.items:
                a=self.items[path]
                self.add(self.chosen,path,a.get("spec") or a.get("role","图片"))
        bar=QHBoxLayout()
        layout.addLayout(bar)
        for label,fn in (("加入选中图",self.include),("添加本地图片",self.local),
                         ("设为主图",self.cover),("移出",self.remove),("取消",self.reject),("保存选图",self.save)):
            button=QPushButton(label)
            button.setAutoDefault(False)
            button.clicked.connect(fn)
            bar.addWidget(button)
        button.setObjectName("primary")

    def add(self,view,path,title):
        item=QListWidgetItem(QIcon(path),title)
        item.setData(Qt.UserRole,path)
        view.addItem(item)

    def paths(self):
        return [self.chosen.item(i).data(Qt.UserRole) for i in range(self.chosen.count())]

    def include(self):
        item=self.pool.currentItem()
        if item:
            self.append(item.data(Qt.UserRole),item.text())

    def append(self,path,title):
        if path in self.paths():
            self.chosen.setCurrentRow(self.paths().index(path))
        elif self.chosen.count()<9:
            self.add(self.chosen,path,title)
            self.chosen.setCurrentRow(self.chosen.count()-1)
        else:
            QMessageBox.information(self,"已选满","请先移出一张图片")

    def local(self):
        path,_=QFileDialog.getOpenFileName(self,"添加图片","","图片 (*.png *.jpg *.jpeg *.webp)")
        if path:
            self.append(str(Path(path)),Path(path).name)

    def cover(self):
        i=self.chosen.currentRow()
        if i>0:
            self.chosen.insertItem(0,self.chosen.takeItem(i))
            self.chosen.setCurrentRow(0)

    def remove(self):
        self.chosen.takeItem(self.chosen.currentRow())

    def save(self):
        if not self.paths():
            QMessageBox.information(self,"缺少主图","请至少选择一张图片")
            return
        self.selection=[dict(path=p,local=p not in self.items) for p in self.paths()]
        self.accept()
