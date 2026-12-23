STYLE = """
QWidget { font: 10pt "Microsoft YaHei UI"; color:#18253b; }
QDialog, QWidget#Desktop { background:#f4f6fa; }
QFrame#header,QFrame#card,QPushButton#metric { background:white; border:1px solid #dfe5ee; border-radius:14px; }
QFrame#header {border:0; border-radius:0; border-bottom:1px solid #e2e7ee;}
QLabel {background:transparent;}
QComboBox { background:white; border:1px solid #d7e0eb; padding:8px; border-radius:7px; }
QPushButton#stage {padding:9px 2px; font-size:9pt; color:#146856; background:#e0f3ec;}
QPushButton#stage:checked {color:white; background:#233e60;}
QPushButton#stage:disabled {color:#79879a; background:#e9edf4;}
QPushButton#remove {background:#ffeded; color:#b33a34; padding:7px 13px;}
QPushButton#remove:disabled {color:#8e98a6;background:#e5eaf0;}
QLabel#activity {background:#def6ef;color:#106854;border-radius:8px;padding:8px;}
QLabel#logo {background:#ffda38; border-radius:12px;}
QLabel#brand {font-size:17pt;font-weight:800;}
QLabel#heading {font-size:13pt;font-weight:700;}
QLabel#subhead {font-size:12pt;font-weight:600;}
QLabel#number {font-size:19pt;font-weight:700;}
QLabel#muted,QLabel#arrow {color:#63738a;}
QLabel#arrow {font-size:18pt;}
QFrame#hero {background:#182a42;border-radius:15px;}
QLabel#heroTitle {font-size:17pt;font-weight:700;color:white;}
QLabel#heroSub {color:#ced9e9;}
QPushButton {border-radius:8px;padding:10px 15px;background:#e6ebf2;font-weight:600;}
QPushButton:hover {background:#d8e2ee;}
QPushButton#nav {background:white;color:#5d6b80;border-radius:0;padding:21px 16px;border-bottom:3px solid transparent;}
QPushButton#nav:checked {color:#16253c;border-bottom-color:#ffcf2c;}
QPushButton#nav:hover,QPushButton#link:hover {background:#f2f6fa;}
QPushButton#metric {padding:0;}
QPushButton#metric:checked {border:2px solid #29435e;}
QPushButton#metric:hover {background:#f9fbff;}
QPushButton#link {color:#1762ac;background:white;}
QPushButton#primary,QPushButton#start {background:#ffda38;color:#162237;}
QPushButton#start {font-size:11pt;padding:13px 23px;}
QPushButton#primary:hover,QPushButton#start:hover {background:#ffca0a;}
QPushButton#secondary {background:#f2f5f9;}
QPushButton#secondary:hover {background:#e2eaf4;}
QPushButton:disabled,QPushButton#primary:disabled {background:#e8edf4;color:#97a4b5;}
QPlainTextEdit,QTableWidget,QListWidget,QLineEdit {
    background:white;border:1px solid #dfe5ee;border-radius:8px;padding:9px;
    selection-background-color:#dceafb;selection-color:#12213b;
}
QTableWidget {border:0;padding:0;}
QListWidget::item {padding:12px 6px;border-bottom:1px solid #eef2f5;}
QListWidget::item:selected {background:#e8f1ff;color:#13497b;}
QHeaderView::section {padding:10px 6px;background:#f4f7fb;color:#54677d;border:none;}
QTableWidget::item {padding:5px;border-bottom:1px solid #edf1f6;}
"""
