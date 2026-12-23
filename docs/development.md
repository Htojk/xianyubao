# 开发手册

在仓库根执行，Python 3.11–3.13，建议使用 uv。

```powershell
git config --local core.hooksPath .githooks
uv venv
uv pip install -e .
.venv/Scripts/python -m xianyubao
.venv/Scripts/python -m unittest discover -s tests -v
git diff --cached --check
git diff --cached --stat
```

按路径暂存。提交示例为「修复：恢复待核实任务时禁止再次提交」。超限先拆成可独立回滚、可验证的变更。移动、生成文件也计入 Git numstat，不提交二进制、缓存或本地数据。不要绕过钩子。新克隆需重新启用钩子，CI 复查推送中的每个提交。

真实联调只在用户授权范围内进行，测试默认离线。记录环境、输入、预期、实际、构建号及未验证项。禁止将账号、原始页面、浏览器目录和真实业务库放入仓库。
