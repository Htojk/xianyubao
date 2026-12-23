STYLE = """
QWidget { font: 10pt "Microsoft YaHei UI"; color: #172f42; background: #f4f7fa; }
QTabWidget::pane {border: none;}
QTabBar::tab {padding: 12px 28px; color:#577186;}
QTabBar::tab:selected {border-bottom: 3px solid #08786d; color:#08685f;}
QPlainTextEdit, QTableWidget, QListWidget, QLineEdit {
    background:white; border:1px solid #d6e0e6; border-radius:7px; padding:8px;
    selection-background-color:#106860; selection-color:white;
}
QListWidget::item { padding:10px 6px; border-bottom:1px solid #eef2f5; }
QListWidget::item:selected {background:#d9f2ee; color:#08564d;}
QHeaderView::section {padding:7px; background:#e5edf2; border:none;}
QLabel {padding:6px 0;}
QLabel#heading {font-size:14pt; font-weight:bold;}
QPushButton {border-radius:6px; padding:9px 16px; background:#dfe9ef;}
QPushButton:hover {background:#c9dfe9;}
QPushButton#primary {background:#08786d; color:white;}
QPushButton#primary:hover {background:#05544d;}
QPushButton:disabled, QPushButton#primary:disabled {background:#d2dde2;color:#657684;}
"""
