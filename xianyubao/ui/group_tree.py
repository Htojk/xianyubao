"""Move source row IDs inside one review. Qt must never copy or remove rows."""
from PySide6.QtCore import QMimeData, Qt, Signal, QTimer
from PySide6.QtGui import QDrag, QPainter, QColor, QPen
from PySide6.QtWidgets import QTreeWidget


class GroupTree(QTreeWidget):
    moved = Signal(list, str)
    mime = "application/x-xianyubao-specs"

    def __init__(self):
        super().__init__()
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(False)
        self.drag_rows = []
        self.target = None
        self.scroll = QTimer(self, interval=65)
        self.scroll.timeout.connect(self.scroll_edge)

    def reset_drag(self):
        self.scroll.stop()
        self.drag_rows = []
        self.target = None
        self.viewport().update()

    def startDrag(self, actions):
        items = self.selectedItems()
        if not self.dragEnabled() or not items or any(not i.parent() for i in items):
            return
        self.drag_rows = [i.idx for i in items]
        self.sources = {i.parent().name for i in items}
        drag = QDrag(self)
        mime = QMimeData()
        mime.setData(self.mime, b"1")
        drag.setMimeData(mime)
        try:
            drag.exec(Qt.MoveAction)
        finally:
            self.reset_drag()
            drag.deleteLater()

    def internal(self, event):
        return (self.dragEnabled() and self.drag_rows and event.source() is self
                and event.mimeData().hasFormat(self.mime))

    def dragEnterEvent(self, event):
        if self.internal(event):
            event.setDropAction(Qt.MoveAction)
            event.accept()
        else:
            event.ignore()

    def destination(self, pos):
        item = self.itemAt(pos)
        if not item:
            return None
        group = item.parent() or item
        return item if self.sources != {group.name} else None

    def scroll_edge(self):
        bar = self.verticalScrollBar()
        bar.setValue(bar.value() + self.direction)
        self.target = self.destination(self.point)
        self.viewport().update()

    def dragMoveEvent(self, event):
        if not self.internal(event):
            event.ignore()
            return
        self.point = event.position().toPoint()
        y = self.point.y()
        self.direction = -1 if y < 22 else 1 if y > self.viewport().height()-22 else 0
        if self.direction and not self.scroll.isActive():
            self.scroll.start()
        elif not self.direction:
            self.scroll.stop()
        self.target = self.destination(self.point)
        self.viewport().update()
        if self.target:
            event.setDropAction(Qt.MoveAction)
            event.accept()
        else:
            event.ignore()

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.target:
            painter = QPainter(self.viewport())
            painter.setPen(QPen(QColor("#138368"), 2))
            painter.setBrush(QColor(19, 131, 104, 32))
            painter.drawRect(self.visualItemRect(self.target).adjusted(1, 1, -2, -2))
            painter.end()

    def dragLeaveEvent(self, event):
        self.scroll.stop()
        self.target = None
        self.viewport().update()
        event.accept()

    def dropEvent(self, event):
        item = self.destination(event.position().toPoint()) if self.internal(event) else None
        if not item:
            event.ignore()
            return
        name = (item.parent() or item).name
        indices = self.drag_rows
        self.reset_drag()
        event.setDropAction(Qt.MoveAction)
        event.accept()
        self.moved.emit(indices, name)
