"""Shared viewer for locally cached product images."""
import os
import re
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, QSize, Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QDialog, QGraphicsScene, QGraphicsView, QHBoxLayout,
    QLabel, QListView, QListWidget, QListWidgetItem, QPushButton, QStyle,
    QStyleOptionViewItem, QVBoxLayout)

from ..domain.materials import image_id
from ..adapters.photos import cache_path


def spec_paths(snap):
    root = Path(os.environ.get("LOCALAPPDATA", "")) / "XianhuoTai"
    gallery = {image_id(url):key for url,key in snap.get("gallery_cache", {}).items()}
    result = {}
    for spec, url in snap.get("spec_images", {}).items():
        for folder, key in (("gallery",gallery.get(image_id(url))),
                            ("thumbs",snap.get("thumbnails", {}).get(url))):
            if key and re.fullmatch("[0-9a-f]{64}",key):
                path = cache_path(root / folder, key)
                if path.is_file():
                    result[spec] = str(path)
                    break
    return result


class Canvas(QGraphicsView):
    def __init__(self, parent, pixmap):
        super().__init__(parent)
        scene = QGraphicsScene(self)
        self.setScene(scene)
        self.photo = scene.addPixmap(pixmap)
        self.photo.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setStyleSheet("background:#f5f7fa;border:0;border-radius:8px")
        self.level = 0

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not self.level:
            self.fitInView(self.photo, Qt.AspectRatioMode.KeepAspectRatio)

    def zoom(self, delta):
        target = min(10, max(0, self.level+delta))
        factor = 1.25 ** (target-self.level)
        self.level = target
        if target:
            self.scale(factor, factor)
        else:
            self.fitInView(self.photo, Qt.AspectRatioMode.KeepAspectRatio)

    def wheelEvent(self, event):
        self.zoom(1 if event.angleDelta().y()>0 else -1)
        event.accept()


def show_photo(parent, path, title):
    dialog = QDialog(parent)
    dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    dialog.setWindowTitle(title or "商品图片")
    layout = QVBoxLayout(dialog)
    pixmap = QPixmap(path)
    if pixmap.isNull():
        layout.addWidget(QLabel("本地预览图片不可用"))
    else:
        size = parent.screen().availableGeometry().size()
        dialog.resize(min(900, int(size.width()*.86)), min(780, int(size.height()*.84)))
        canvas = Canvas(dialog, pixmap)
        layout.addWidget(canvas, 1)
        controls = QHBoxLayout()
        controls.addWidget(QLabel("滚轮缩放  ·  拖动查看  ·  Esc 关闭"), 1)
        for text, delta in (("缩小",-1), ("适应窗口",-10), ("放大",1)):
            button = QPushButton(text)
            button.setAutoDefault(False)
            button.clicked.connect(lambda _, step=delta: canvas.zoom(step))
            controls.addWidget(button)
        layout.addLayout(controls)
    dialog.open()


class IconPreview(QObject):
    """Intercept only the decoration so clicks never toggle a tree group."""
    def __init__(self, view):
        super().__init__(view)
        self.view = view
        view.viewport().installEventFilter(self)
        view.viewport().setMouseTracking(True)
        self.pressed = False

    def eventFilter(self, widget, event):
        kind = event.type()
        if kind not in (QEvent.MouseMove, QEvent.MouseButtonPress, QEvent.MouseButtonRelease,
                        QEvent.MouseButtonDblClick):
            return False
        if kind != QEvent.MouseMove and event.button() != Qt.LeftButton:
            return False
        pos = event.position().toPoint()
        view = self.view
        index = view.indexAt(pos)
        path = index.data(Qt.UserRole) if index.column() == 0 else None
        hit = False
        if path:
            option = QStyleOptionViewItem()
            option.initFrom(view)
            option.rect = view.visualRect(index)
            option.decorationSize = view.iconSize()
            option.decorationAlignment = Qt.AlignCenter
            option.features = QStyleOptionViewItem.HasDecoration | QStyleOptionViewItem.HasDisplay
            option.icon = index.data(Qt.DecorationRole)
            rect = view.style().subElementRect(QStyle.SE_ItemViewItemDecoration, option, view)
            hit = rect.contains(pos)
        if kind == QEvent.MouseMove:
            widget.setCursor(Qt.PointingHandCursor if hit else Qt.ArrowCursor)
            return self.pressed
        if kind == QEvent.MouseButtonRelease:
            pressed, self.pressed = self.pressed, False
            if pressed and hit:
                show_photo(view, path, index.data().split("\n")[0])
            return pressed
        self.pressed = hit
        return hit


class PhotoStrip(QListWidget):
    def __init__(self, compact=False):
        super().__init__()
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setMovement(QListView.Movement.Static)
        self.setWrapping(False)
        self.setGridSize(QSize(64,62) if compact else QSize(106,116))
        edge = 56 if compact else 84
        self.setIconSize(QSize(edge,edge))
        self.setFixedHeight(82 if compact else 142)
        self.setStyleSheet("QListWidget{padding:0} QListWidget::item{padding:2px}")
        self.viewport().setCursor(Qt.PointingHandCursor)
        self.itemClicked.connect(self.preview)

    def add_photo(self, path, title, label=""):
        item = QListWidgetItem(label)
        if path:
            item.setIcon(QIcon(path))
            item.setData(Qt.UserRole, path)
        else:
            item.setText(label+" · 缺图")
        item.setToolTip(title)
        self.addItem(item)

    def preview(self, item):
        if path := item.data(Qt.UserRole):
            show_photo(self, path, item.toolTip())
