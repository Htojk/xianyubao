# 开发手册

## 接手与定位

本机仓库根目录是 `F:\xianyu\xianyubao`，Python 源码在 `F:\xianyu\xianyubao\xianyubao`。从 `F:\xianyu` 进入时不要在同级的 `jk_exe`、`src` 或其他项目里改代码。换机器后以 Git 仓库根为准，下文相对路径均从根目录起算。

```powershell
Set-Location -LiteralPath 'F:\xianyu\xianyubao'
git rev-parse --show-toplevel
git remote get-url origin
git status --short --branch
git log -1 --oneline
git config --local core.hooksPath .githooks
```

核对远端为 [Htojk/xianyubao](https://github.com/Htojk/xianyubao)，当前主线为 `main`。保留已有改动。先读 [AGENTS.md](../AGENTS.md) 和[索引](index.md)，按用户指定节点查[架构地图](architecture.md)及[节点验收标准](LangGraph-plan.md)。区分已接入、离线通过和真实业务验收。

| 找什么 | 位置 |
|---|---|
| 桌面源码入口 | `xianyubao/__main__.py` → `xianyubao/ui/import_window.py` 的 `main()` → `xianyubao/ui/shell.py` 的 `Desktop` |
| 节点实现和界面 | [架构地图中的代码入口](architecture.md#代码入口)，表内路径相对 `xianyubao/` |
| 依赖、测试和离线演练 | `pyproject.toml`、`tests/`、`tools/` |
| EXE 入口、编译、检查和安装脚本 | `packaging/desktop.py`、`build.ps1`、`check.py`、`setup.iss` 均在 `packaging/` 下 |
| 本地构建目录 | `build/` 放中间文件，本机还放有 Inno Setup 工具。`dist/` 放多版输出，按版本号选取。两者均不进 Git |

## 源码启动

使用 PowerShell 7。已有 `.venv` 时直接复用。本机验证环境为 Windows x64、Python 3.13.12，项目支持 3.11–3.13。仅首次建立环境时运行以下命令。

```powershell
uv venv --python 3.13
uv pip install -e .
.venv/Scripts/python -m playwright install chromium --no-shell
```

日常调试使用仓库解释器，避免系统 Python 版本不同。`启动闲鱼宝.cmd` 同样运行源码，使用 pythonw 隐藏控制台。修改源码后重启进程即可查看变化，已生成的 EXE 需重新打包。

```powershell
.venv/Scripts/python -m xianyubao
```

默认源码、免安装版和安装版共用 `%LOCALAPPDATA%\XianhuoTai`。`data.sqlite` 保存导入记录，`work.sqlite` 保存任务和货源映射，`profile/` 保存专用浏览器登录状态，`model.json` 保存模型配置，`thumbs/` 保存规格预览，`gallery/` 保存轮播素材。避免同时运行多个版本争用浏览器。不要为复测清空用户数据。旧任务沿用快照，验证采集变更时使用独立测试任务。

## 离线回归

先复现当前节点的问题，修改后运行单元测试和相关专项检查。以下环境变量仅设置在当前 PowerShell 会话。浏览器检查显式指定完整 Chromium，适配上面的 `--no-shell` 安装方式。

```powershell
$env:LANGSMITH_TRACING = 'false'
$env:LANGCHAIN_TRACING_V2 = 'false'
$env:LANGCHAIN_TRACING = 'false'
$env:XIANYUBAO_CHROMIUM = "$env:LOCALAPPDATA\ms-playwright\chromium-1234\chrome-win64\chrome.exe"
.venv/Scripts/python -m unittest discover -s tests -v
```

| 改动范围 | 在仓库根运行 | 验证内容 |
|---|---|---|
| 采集和规格展示 | `.venv/Scripts/python -m tools.capture_check` | 逐行价格、库存、缩略图、链接及旧快照 |
| 草稿与素材 | `.venv/Scripts/python -m unittest tests.test_agent tests.test_materials tests.test_batches -v` | 分批、选图、保存及暂停发布 |
| 历史流程（仅离线） | `.venv/Scripts/python -m tools.agent_check` | 两次人工确认、模拟提交和货源绑定 |
| 旧任务兼容 | `.venv/Scripts/python -m tools.mvp_check` | 逐步人工流程和查询 |
| 模型设置 | `.venv/Scripts/python -m tools.model_check` | 本机回环接口、密钥保存和响应脱敏 |

界面改动还需在桌面检查真实窗口尺寸、切换任务、空数据和长文本。需要截图时保存在 `build/`，避免泄露账号和业务信息。

## 登录与人工认证

闲鱼专业工作台在设置和发布确认共用 open_seller。已记住账号且有唯一可用的「快速进入」按钮时，每次打开最多点击一次，等待商品发布页和描述框就绪，不以按钮点击作为登录成功凭据。

需要手动登录、扫码、验证码、账号风险或二次认证时，暂停对应平台任务，保留专用浏览器页面。可以直接请求用户在该窗口协助认证，说明平台、原因与恢复方式。不得让用户在聊天中发送密码、验证码或 Cookie，不导入日常浏览器会话。用户完成后重新核对账号、商品和页面状态，无法确认则保持暂停。禁止自动绕过或反复刷新。

真实联调只在用户授权范围内进行，测试默认离线。记录环境、输入、预期、实际、构建号及未验证项。禁止将账号、原始页面、浏览器目录和真实业务库放入仓库。

## Windows 打包

需要交付 EXE 时使用下列流程。纯文档变更无需重打包。当前示例为 0.14.1，换版时先检查 `pyproject.toml`、`packaging/build.ps1` 的输出与浏览器复制目标、`packaging/setup.iss` 的版本及输入输出、`xianyubao/ui/shell.py` 和 `xianyubao/ui/import_window.py` 的窗口标题，并同步 README 和本节示例。保留架构文档中的历史版本记录。

本机使用 PyInstaller 6.22.3 和 Inno Setup 7.1.1。新环境可用 `uv pip install pyinstaller==6.22.3` 安装前者，后者需包含 `Languages\ChineseSimplified.isl`。本机编译器位于 `build/innotool/ISCC.exe`，新克隆可使用 PATH 中的 ISCC.exe。先关闭占用目标目录的旧版应用。

```powershell
$version = .venv/Scripts/python -c "import tomllib; print(tomllib.load(open('pyproject.toml','rb'))['project']['version'])"
if (!$version) { throw '读取项目版本失败' }
$exe = "dist/$version/闲鱼宝/闲鱼宝.exe"
$setup = "dist/闲鱼宝-Setup-$version-x64.exe"
$compiler = if (Test-Path ./build/innotool/ISCC.exe) {
    (Resolve-Path ./build/innotool/ISCC.exe).Path
} else {
    (Get-Command ISCC.exe -ErrorAction Stop).Source
}
& ./packaging/build.ps1
if ($LASTEXITCODE) { throw '便携版构建失败' }
.venv/Scripts/python packaging/check.py $exe
if ($LASTEXITCODE) { throw 'EXE 检查失败' }
& $compiler /Q packaging/setup.iss
if ($LASTEXITCODE) { throw '安装包构建失败' }
Get-Item -LiteralPath $exe, $setup | Select-Object FullName, Length, LastWriteTime
```

- 免安装版入口为 `dist/0.14.1/闲鱼宝/闲鱼宝.exe`。分发时保留整个 `闲鱼宝` 文件夹，包括 `_internal/chromium/chrome.exe`。
- 安装包为 `dist/闲鱼宝-Setup-0.14.1-x64.exe`，默认安装在 `%LOCALAPPDATA%\Programs\Xianyubao`。交付前核对两个文件的时间及版本，避免误发旧包。
- 构建脚本固定从 `%LOCALAPPDATA%\ms-playwright\chromium-1234\chrome-win64` 复制浏览器。提示缺失时先检查 Playwright 依赖和安装位置。`XIANYUBAO_CHROMIUM` 只配置源码运行与演练，不能更改脚本的复制路径。
- `packaging/check.py` 在临时用户目录验证导入、去重、队列和内置浏览器。当前包未签名，全新安装和覆盖升级需另行在独立环境验证。

## 提交与交接

每次只提交一个独立功能及相关测试、文档。按具体文件执行 `git add -- 文件路径`，再检查暂存内容。

```powershell
git diff --cached --check
git diff --cached --stat
git diff --cached --numstat --no-renames
git diff --cached
```

提交标题用中文描述，新增与删除合计不超过 1000 行，移动和生成文件也计入。超限按功能拆分，禁止绕过钩子。提交后用 `git status --short --branch` 核对，按授权推送。交接时写明节点、提交号、运行过的检查、真实联调范围、遗留问题，以及本次生成的 EXE 和安装包路径。
