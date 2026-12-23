from PySide6.QtWidgets import (QWidget,QFormLayout,QLineEdit,QCheckBox,QPushButton,QHBoxLayout,QLabel)


class ModelSettings(QWidget):
    def __init__(self,tasks):
        super().__init__()
        self.tasks=tasks
        self.enable=QCheckBox("使用模型提炼名称、分类规格、起草文案")
        self.base=QLineEdit()
        self.base.setPlaceholderText("https://api.openai.com/v1")
        self.model=QLineEdit()
        self.model.setPlaceholderText("填写服务商提供的模型 ID")
        self.key=QLineEdit()
        self.key.setEchoMode(QLineEdit.EchoMode.Password)
        self.clear=QCheckBox("删除已保存的密钥")
        self.status=QLabel("启用后将向指定接口发送商品名和规格。使用 OpenAI 兼容接口。")
        self.status.setWordWrap(True)
        layout=QFormLayout(self)
        layout.setVerticalSpacing(15)
        layout.addRow(self.enable)
        layout.addRow("接口地址",self.base)
        layout.addRow("模型名称",self.model)
        layout.addRow("API Key",self.key)
        layout.addRow("",self.clear)
        row=QHBoxLayout()
        for action,title in [("save","保存设置"),("test","保存并测试连接")]:
            b=QPushButton(title)
            b.clicked.connect(lambda _,a=action:self.submit(a))
            row.addWidget(b)
        layout.addRow(row)
        layout.addRow(self.status)
        tasks.settings_received.connect(self.populate)

    def populate(self, cfg):
        self.enable.setChecked(cfg.get("enabled",False))
        self.model.setText(cfg.get("model",""))
        self.base.setText(cfg.get("base",""))
        self.key.clear()
        self.key.setPlaceholderText("已加密保存，留空保留原密钥" if cfg.get("has_key") else "本机模型可留空")
        self.clear.setChecked(False)

    def submit(self,action):
        if not self.tasks.isEnabled():
            self.status.setText("任务执行中，请稍后再试")
            return
        self.status.setText("正在处理…")
        self.tasks.send(dict(action=action,enabled=self.enable.isChecked(),base=self.base.text(),
                             model=self.model.text(),key=self.key.text(),clear=self.clear.isChecked()))
