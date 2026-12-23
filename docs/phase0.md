# 阶段 0 快速验证

结论：可进入 N01 开发。以下是独立探针结果，未验收生产节点。Windows、Python 3.13.12、LangGraph 1.2.1、SQLite saver 3.2.0、Playwright 1.66.1、PySide6 Essentials 6.12.1。默认 Chromium 1260 缺失，本次指定缓存 1234（151.0.7922.34），打包前须验证匹配版本。

| 实验 | 实测结果 |
|---|---|
| SQLite 中断 | 子进程退出后父进程同线程恢复成功。探针拒绝旧版本和重复命令，既有两条回归测试通过 |
| 专用 Profile | 无头、可见、无头三次启动，模拟 localStorage 标记保留。可见页切前台后文本仍在，FileReader 图片预览成功。最初 blob 预览超时，原因未定位。新页面文件输入为空，应重新上传并核对 |
| 模拟采集 | 三行本地 HTML 的单规格、多规格、阶梯起批价格、运费、库存与预期相符；图片单独验证。插件测试有拆分价格及预览过滤案例，未移植选择器 |
| 提交故障 | 写意图后点击前退出、模拟点击完成后退出，重启只查意图，总点击分别为 0、1。尚未覆盖请求在途或真实远端核验 |
| 本地基础 | Qt 离屏任务列表记录子进程步骤，临时业务库建表并设 user_version=1。未实现正式窗口、异步调度和 Alembic 升级 |

真实账号登录、验证码、Profile 争用、三类真实商品逐字段对照、闲鱼必填项和成功证据仍待联调。N02、N03、N12、N16 分别补验，未经确认不得真实提交。

复现时在已安装项目的虚拟环境执行以下命令。可用 PHASE0_BROWSER 指定独立 Chromium，否则使用 Playwright 默认安装版本。

```powershell
uv pip install playwright==1.66.1 PySide6-Essentials==6.12.1
.venv/Scripts/python -u tools/phase0.py
.venv/Scripts/python -m unittest discover -s tests -v
```
