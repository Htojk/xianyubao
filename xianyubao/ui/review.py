import re
from decimal import Decimal, InvalidOperation

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QColor, QIcon
from PySide6.QtWidgets import (QAbstractItemView, QHeaderView, QHBoxLayout, QInputDialog,
    QLabel, QLineEdit, QMessageBox, QPushButton, QStyledItemDelegate, QTreeWidget,
    QTreeWidgetItem, QVBoxLayout, QWidget)

from ..domain.freight import displayed, estimate
from .preview import IconPreview, spec_paths


class CellEditor(QStyledItemDelegate):
    def createEditor(self, parent, option, index):
        item = self.parent().itemFromIndex(index)
        if not item.parent() or (index.column() == 0 and item.original):
            return None
        return super().createEditor(parent, option, index)


class SplitReview(QWidget):
    fields = ("spec", "price", "shipping", "minimum", "stock", "sku")

    def __init__(self, history=False):
        super().__init__()
        self.history = history
        self.rows = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        line = QHBoxLayout()
        self.summary = QLabel()
        self.summary.setStyleSheet("color:#126d59;font-weight:700")
        line.addWidget(self.summary)
        self.shop = QLineEdit()
        self.shop.setPlaceholderText("补录店铺名称")
        line.addWidget(self.shop, 1)
        if history:
            self.preview = QPushButton("预览新规则")
            self.preview.setToolTip("只使用当前本地规则试分，不修改原任务或草稿")
            self.preview.clicked.connect(self.preview_rules)
            line.addWidget(self.preview)
        self.expand = QPushButton("全部展开")
        self.expand.clicked.connect(self.toggle_all)
        line.addWidget(self.expand)
        layout.addLayout(line)

        self.tree = tree = QTreeWidget()
        tree.setHeaderLabels(["售卖链接 / 原规格", "采购价 ¥", "运费 ¥", "起批", "库存", "SKU"])
        tree.setIconSize(QSize(36, 36))
        tree.setIndentation(18)
        tree.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        tree.setItemDelegate(CellEditor(tree))
        tree.setExpandsOnDoubleClick(False)
        tree.header().setStretchLastSection(False)
        tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        tree.header().setMinimumSectionSize(54)
        for i, width in enumerate((108, 82, 56, 100, 70), 1):
            tree.setColumnWidth(i, width)
        tree.setStyleSheet("""
            QTreeWidget {background:white;border:1px solid #dfe5ee;border-radius:8px;
                selection-background-color:#dceafb;selection-color:#12213b;}
            QTreeWidget::item {padding:5px 2px;border-bottom:1px solid #edf1f6;}
            QTreeWidget::item:hover {background:#edf5ff;}
            QTreeWidget QLineEdit {padding:2px;}
        """)
        tree.itemChanged.connect(self.changed)
        self.icons = IconPreview(tree)
        tree.itemClicked.connect(self.clicked)
        tree.itemExpanded.connect(self.expand_label)
        tree.itemCollapsed.connect(self.expand_label)
        layout.addWidget(tree, 1)

        tools = QHBoxLayout()
        self.actions = []
        for title, slot in [("改组名", self.rename), ("移到 / 新建组", self.move),
                            ("排除", self.exclude), ("补录规格", self.add)]:
            button = QPushButton(title)
            button.clicked.connect(slot)
            tools.addWidget(button)
            self.actions.append(button)
        self.fill = QPushButton("补齐本组空项")
        self.fill.clicked.connect(self.fill_missing)
        tools.addWidget(self.fill)
        layout.addLayout(tools)

    def preview_rules(self):
        self.load(self.job, not self.previewing)

    def load(self, job, preview=False):
        self.job = job
        self.previewing = preview
        self.snap = job.get("snapshot", {})
        self.paths = spec_paths(self.snap)
        self.locked = job["step"] == 7 or self.history
        self.shop.setText(job.get("shop", ""))
        self.shop.setReadOnly(self.locked)
        for b in self.actions:
            b.setVisible(not self.locked)
        self.fill.setVisible(not self.history)
        rows = job.get("members", []) if job["step"] == 7 else job.get("proposal", [])
        if self.history:
            self.preview.setText("返回已确认分组" if preview else "预览新规则")
            self.preview.setEnabled(bool(self.snap.get("specs")))
        if preview:
            from ..domain.classify import classify
            rows = classify(self.snap)["proposal"]
        elif self.history:
            rows = [dict(r, group=name) for name, product in job["products"].items()
                    for r in product["members"]]
            included = {r["spec"] for r in rows}
            rows.extend(dict(self.snap.get("offers", {}).get(spec, {}), spec=spec, group="")
                        for spec in self.snap.get("specs", []) if spec not in included)
        self.rows = [dict(row) for row in rows] or [dict(spec="", group="")]
        fee = displayed(self.snap)
        if fee:
            for row in self.rows:
                if not row.get("shipping") and not row.get("edited_fee") and row.get("spec") in self.snap.get("specs",[]):
                    row["shipping"]=fee
        self.original = [bool(r.get("spec")) for r in self.rows]
        self.rebuild()

    def rebuild(self, focus=None):
        tree = self.tree
        tree.blockSignals(True)
        tree.clear()
        self.parents = {}
        self.items = []
        for idx, row in enumerate(self.rows):
            name = row["group"]
            if name not in self.parents:
                parent = self.parents[name] = QTreeWidgetItem(tree)
                parent.name = name
                parent.setSizeHint(0, QSize(0, 48))
                font = parent.font(0)
                font.setBold(True)
                parent.setFont(0, font)
                parent.setForeground(1, QColor("#d94e13"))
                for col in range(len(self.fields)):
                    parent.setBackground(col, QColor("#f2f7fc" if name else "#fff4ed"))
            parent = self.parents[name]
            child = QTreeWidgetItem(parent, [str(row.get(k, "")) for k in self.fields])
            self.items.append(child)
            child.idx = idx
            child.original = self.original[idx]
            child.setToolTip(0, row.get("spec", ""))
            child.setSizeHint(0, QSize(0, 44))
            if not self.history:
                child.setFlags(child.flags() | Qt.ItemFlag.ItemIsEditable)
            if path := self.paths.get(row.get("spec", "")):
                child.setIcon(0, QIcon(path))
                child.setData(0, Qt.UserRole, path)
                if parent.icon(0).isNull():
                    parent.setIcon(0, child.icon(0))
                    parent.setData(0, Qt.UserRole, path)
        tree.setColumnHidden(5, self.history and not any(r.get("sku") for r in self.rows))
        for parent in self.parents.values():
            self.update_group(parent)
        self.count()
        self.expand.setText("全部收起" if len(self.parents) == 1 else "全部展开")
        if focus in self.parents or len(self.parents) == 1:
            target = self.parents.get(focus) or next(iter(self.parents.values()))
            target.setExpanded(True)
            tree.setCurrentItem(target)
            tree.scrollToItem(target)
        else:
            tree.scrollToTop()
        tree.blockSignals(False)

    def update_group(self, parent):
        members = [self.rows[parent.child(i).idx] for i in range(parent.childCount())]
        title = parent.name or "已排除"
        parent.setText(0, f"{title}   ·   {len(members)} 款")
        parent.setToolTip(0, title)
        for col, key in enumerate(self.fields[1:5], 1):
            try:
                raw = [r.get(key, "") for r in members]
                if not all(re.fullmatch(r"\d{1,12}(?:\.\d{1,2})?", x) for x in raw):
                    raise InvalidOperation
                values = [Decimal(x) for x in raw]
                low, high = min(values), max(values)
                if col == 1:
                    low, high = f"{low:.2f}", f"{high:.2f}"
                text = str(low) if low == high else f"{low}–{high}"
            except InvalidOperation:
                text = raw[0] if key=="shipping" and len(set(raw))==1 and estimate(raw[0]) else "待核实"
            parent.setText(col, text)
            parent.setToolTip(col, text)

    def count(self):
        excluded = sum(not r["group"] for r in self.rows)
        total = len(self.parents) - int("" in self.parents)
        kind = "规则预览" if self.previewing else "已确认" if self.history else "预计"
        self.summary.setText(f"{len(self.rows)} 个规格   →   {kind} {total} 条链接    排除 {excluded} 项")

    def clicked(self, item, column):
        if not item.parent():
            item.setExpanded(not item.isExpanded())

    def expand_label(self, *_):
        self.expand.setText("全部收起" if all(p.isExpanded() for p in self.parents.values()) else "全部展开")

    def toggle_all(self):
        if all(p.isExpanded() for p in self.parents.values()):
            self.tree.collapseAll()
            self.expand.setText("全部展开")
        else:
            self.tree.expandAll()
            self.expand.setText("全部收起")

    def changed(self, item, col):
        if not item.parent():
            return
        if col==2:
            self.rows[item.idx]["edited_fee"]=True
        self.rows[item.idx][self.fields[col]] = item.text(col).strip()
        self.update_group(item.parent())

    def selected(self):
        indices = set()
        for item in self.tree.selectedItems():
            if item.parent():
                indices.add(item.idx)
            else:
                indices.update(item.child(i).idx for i in range(item.childCount()))
        if not indices:
            self.summary.setText("请先选中组或规格")
        return indices

    def assign(self, indices, name):
        if self.locked or not indices:
            return
        for i in indices:
            self.rows[i]["group"] = name
        self.rebuild(name)

    def rename(self):
        item = self.tree.currentItem()
        if not item:
            self.summary.setText("请先选中需要改名的组")
            return
        parent = item.parent() or item
        name, ok = QInputDialog.getText(self, "修改组名", "售卖链接名称", text=parent.name)
        if ok and name.strip():
            if name.strip() in self.parents and name.strip() != parent.name:
                QMessageBox.information(self, "已有同名组", "合并分组请使用「移到 / 新建组」。")
                return
            self.assign([parent.child(i).idx for i in range(parent.childCount())], name.strip())

    def move(self):
        indices = self.selected()
        if indices:
            name, ok = QInputDialog.getItem(self, "调整分组", f"移动 {len(indices)} 项到已有组，或输入新组名",
                                            [k for k in self.parents if k], 0, True)
            if ok and name.strip():
                self.assign(indices, name.strip())

    def exclude(self):
        self.assign(self.selected(), "")

    def add(self):
        item = self.tree.currentItem()
        name = (item.parent() or item).name if item else ""
        self.rows.append(dict(spec="", group=name or "补录产品"))
        self.original.append(False)
        self.rebuild(self.rows[-1]["group"])
        self.tree.setCurrentItem(self.items[-1])
        self.tree.editItem(self.items[-1], 0)

    def fill_missing(self):
        item = self.tree.currentItem()
        if not item or not item.parent() or not item.parent().name:
            self.summary.setText("请展开分组并选中一条保留规格")
            return
        if QMessageBox.question(self, "核对采购条件",
                "确认本组规格的单价、运费、起批量和库存一致？仅填入空白项。",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        parent = item.parent()
        for i in range(parent.childCount()):
            child = parent.child(i)
            for col in range(1, 5):
                if not child.text(col).strip():
                    child.setText(col, item.text(col))

    def values(self):
        return [dict(group=r["group"], **({"edited_fee":True} if r.get("edited_fee") else {}), **{key:r.get(key, "").strip() for key in self.fields})
                for r in self.rows]
