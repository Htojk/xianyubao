import re
from decimal import Decimal, InvalidOperation

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QColor, QIcon
from PySide6.QtWidgets import (QAbstractItemView, QHeaderView, QHBoxLayout, QInputDialog,
    QLabel, QLineEdit, QMessageBox, QPushButton, QStyledItemDelegate,
    QTreeWidgetItem, QVBoxLayout, QWidget)

from ..domain.freight import displayed, estimate
from .group_tree import GroupTree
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

        search = QHBoxLayout()
        self.query = QLineEdit()
        self.query.setPlaceholderText("查找组名、规格或 SKU")
        self.query.setClearButtonEnabled(True)
        self.query.returnPressed.connect(self.find_next)
        search.addWidget(self.query, 1)
        self.matches = QLabel()
        self.query.textChanged.connect(self.matches.clear)
        search.addWidget(self.matches)
        find = QPushButton("查找下一项")
        find.clicked.connect(self.find_next)
        search.addWidget(find)
        self.manage = []
        for title, slot in [("＋ 新建组", self.create_group), ("改组名", self.rename),
                            ("删除组", self.delete_group)]:
            button = QPushButton(title)
            button.clicked.connect(slot)
            search.addWidget(button)
            self.manage.append(button)
        layout.addLayout(search)

        self.tree = tree = GroupTree()
        tree.moved.connect(self.assign)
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
        for title, slot in [("移动到组", self.move),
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
        self.tree.setDragEnabled(not self.locked)
        self.query.clear()
        self.empty = list(job.get("empty_groups", [])) if not self.locked else []
        for b in self.actions + self.manage:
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
        tree.reset_drag()
        self.matches.clear()
        opened = {tree.topLevelItem(i).name for i in range(tree.topLevelItemCount())
                  if focus is not None and tree.topLevelItem(i).isExpanded()}
        tree.blockSignals(True)
        tree.clear()
        self.parents = {}
        self.items = []
        names = dict.fromkeys(r["group"] for r in self.rows)
        self.empty = [k for k in self.empty if k not in names]
        for name in [*names, *self.empty]:
            parent = self.parents[name] = QTreeWidgetItem(tree)
            parent.name = name
            parent.setSizeHint(0, QSize(0, 48))
            font = parent.font(0)
            font.setBold(True)
            parent.setFont(0, font)
            parent.setForeground(1, QColor("#d94e13"))
            for col in range(len(self.fields)):
                parent.setBackground(col, QColor("#f2f7fc" if name else "#fff4ed"))
            parent.setExpanded(name in opened)
        for idx, row in enumerate(self.rows):
            parent = self.parents[row["group"]]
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
        self.expand_label()

    def update_group(self, parent):
        members = [self.rows[parent.child(i).idx] for i in range(parent.childCount())]
        title = parent.name or "已排除"
        parent.setText(0, f"{title}   ·   {len(members)} 款")
        parent.setToolTip(0, title)
        if not members:
            parent.setText(0, title + "   ·   拖入规格后生效")
            return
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
        total = len({r["group"] for r in self.rows if r["group"]})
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

    def find_next(self):
        key = self.query.text().strip().casefold()
        if not key:
            return
        results = []
        for parent in self.parents.values():
            if key in (parent.name or "已排除").casefold():
                results.append(parent)
            for i in range(parent.childCount()):
                child = parent.child(i)
                if any(key in child.text(col).casefold() for col in (0, 5)):
                    results.append(child)
        if not results:
            self.matches.setText("无匹配")
            return
        current = self.tree.currentItem()
        pos = (results.index(current)+1) % len(results) if current in results else 0
        item = results[pos]
        (item.parent() or item).setExpanded(True)
        self.tree.clearSelection()
        self.tree.setCurrentItem(item)
        self.tree.scrollToItem(item)
        self.matches.setText(f"{pos+1} / {len(results)}")

    def group_name(self, old=""):
        name, ok = QInputDialog.getText(self, "修改组名" if old else "新建组", "售卖链接名称", text=old)
        name = name.strip()
        if not ok or name == old:
            return
        if not name or len(name)>64 or not name.isprintable() or name == "已排除":
            QMessageBox.information(self, "组名无效", "请填写 1–64 个可显示字符，不能使用「已排除」。")
        elif name in self.parents:
            QMessageBox.information(self, "已有同名组", "可拖动规格到已有组。")
        else:
            return name

    def create_group(self):
        if not self.locked and (name := self.group_name()):
            self.empty.append(name)
            self.rebuild(name)

    def delete_group(self):
        item = self.tree.currentItem()
        if self.locked or not item:
            return
        parent = item.parent() or item
        if not parent.name:
            return
        if not parent.childCount():
            self.empty.remove(parent.name)
            self.rebuild()
        elif QMessageBox.question(self, "删除组",
                f"删除「{parent.name}」？组内 {parent.childCount()} 款将移到「已排除」，确认拆分前可拖回。",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            self.assign([parent.child(i).idx for i in range(parent.childCount())], "")

    def rename(self):
        item = self.tree.currentItem()
        if not item:
            self.summary.setText("请先选中需要改名的组")
            return
        parent = item.parent() or item
        if self.locked or not parent.name:
            return
        if name := self.group_name(parent.name):
            if parent.childCount():
                self.assign([parent.child(i).idx for i in range(parent.childCount())], name)
            else:
                self.empty[self.empty.index(parent.name)] = name
                self.rebuild(name)

    def move(self):
        indices = self.selected()
        if indices and any(self.parents):
            name, ok = QInputDialog.getItem(self, "调整分组", f"移动 {len(indices)} 项到",
                                            [k for k in self.parents if k], 0, False)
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
