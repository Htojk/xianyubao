# 架构地图

入口 python -m xianyubao 启动导入窗口，通过 QProcess 调用 worker.ingest。批次图 workflow.ingest 运行 N01 后结束，待采集任务供后续逐来源调度。--demo 使用独立临时库。

| 路径 | 职责与依赖 |
|---|---|
| xianyubao/ui | PySide6 展示及 IPC 客户端，禁止直接操作图、数据库和浏览器 |
| xianyubao/worker | 装配依赖、管理进程、队列及资源。demo.py 只用于模拟 |
| xianyubao/workflow | graphs.py 定义 State、两张图和出口。后续按节点增加处理函数，通过注入调用业务能力 |
| xianyubao/domain | 纯业务数据与规则，禁止反向依赖框架、UI 或适配器 |
| xianyubao/adapters | imports.py 实现批次仓储，后续扩展、平台、模型和图片处理，页面选择器集中在平台实现内 |
| tests | 通过图入口测试行为，真实外部操作默认关闭 |

每个组合一个 thread_id。节点返回变更字段，条件节点每次显式赋 outcome。trace 仅供演示。生产使用异步检查点，提交许可必须由任务进程独立管理。当前没有真实提交处理器，禁止将模拟处理器混入真实工作流。缺少业务实现时显式拒绝，不能用空函数回报成功。
