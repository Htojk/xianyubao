# 开发手册

在仓库根执行，Python 3.11–3.13，建议使用 uv。

```powershell
git config --local core.hooksPath .githooks
uv venv
uv pip install -e .
.venv/Scripts/python -m playwright install chromium --no-shell
.venv/Scripts/python -m xianyubao
.venv/Scripts/python -m unittest discover -s tests -v
git diff --cached --check
git diff --cached --stat
```

按路径暂存。提交示例为「修复：恢复待核实任务时禁止再次提交」。超限先拆成可独立回滚、可验证的变更。移动、生成文件也计入 Git numstat，不提交二进制、缓存或本地数据。不要绕过钩子。新克隆需重新启用钩子，CI 复查推送中的每个提交。

## 登录与人工认证

遇到登录、扫码、验证码、账号风险或二次认证时，暂停对应平台任务，保留专用浏览器页面。可以直接请求用户在该窗口协助认证，说明平台、原因与恢复方式。不得让用户在聊天中发送密码、验证码或 Cookie，不导入日常浏览器会话。用户完成后重新核对账号、商品和页面状态，无法确认则保持暂停。禁止自动绕过或反复刷新。

真实联调只在用户授权范围内进行，测试默认离线。记录环境、输入、预期、实际、构建号及未验证项。禁止将账号、原始页面、浏览器目录和真实业务库放入仓库。

## Windows 0.3.1 打包

使用 PowerShell 7、PyInstaller 6.22.3、独立 Chromium 缓存 chromium-1234 和 Inno Setup 7.1.1。先关闭正在运行的便携版。在仓库根执行以下命令，最后一行需要 ISCC.exe 在 PATH 中。

```powershell
uv pip install pyinstaller==6.22.3
./packaging/build.ps1
.venv/Scripts/python packaging/check.py dist/0.3.1/闲鱼宝/闲鱼宝.exe
ISCC.exe packaging/setup.iss
```

便携版保留整个 dist/0.3.1/闲鱼宝 目录。安装包在 dist 下。当前版本未签名，发布前需在独立环境补验全新安装和覆盖升级。不要把本机数据、浏览器 Profile 或二进制包提交到 Git。
