# 架构地图

## 代码入口

下表路径相对 `xianyubao/`。源码启动和打包命令见[开发手册](development.md)。桌面使用 QProcess 调用两个工作进程。打包后由仓库根下的 `packaging/desktop.py` 按 `--ingest` 和 `--tasks` 分派，同一 EXE 也负责启动界面。工作进程标准输出传递协议数据，调试信息不要混入。

| 要改的功能 | 先看这些文件 |
|---|---|
| 窗口、工作台、样式 | `ui/shell.py`、`ui/board.py`、`ui/style.py` |
| 导入与去重 N01 | `ui/import_window.py` → `worker/ingest.py` → `workflow/ingest.py` → `adapters/imports.py` |
| 任务列表、进度和恢复 | `ui/tasks.py`、`ui/progress.py` → `worker/tasks.py`，任务持久化在 `adapters/jobs.py` |
| 自动执行与旧任务 | 新任务走 `workflow/agent.py` 的 Agent，旧版逐步操作走 `workflow/steps.py` 的 advance。先查任务的 auto、step 和 rev |
| 登录、采集和预览 N02–N03 | `adapters/browser.py`、`adapters/source.py`、`adapters/thumbnails.py`、`ui/capture.py` |
| 规格拆分与确认 N04–N05 | `domain/grouping.py`、`domain/classify.py`、`ui/review.py`、`domain/sale.py`，见[规格拆分策略](grouping.md) |
| 模型配置与调用 | `ui/model_settings.py`、`adapters/model.py` |
| 商品图片统一放大 | `ui/preview.py` 的 IconPreview 处理表格和树的图标点击，PhotoStrip 处理图片列表。仅使用本地图片，原始图缺失时回退到缓存缩略图。 |
| 图片、文案和发布适配 | `adapters/photos.py`、`domain/copy.py`、`adapters/publish.py` |

## 分层职责

| 路径 | 职责与依赖 |
|---|---|
| xianyubao/ui | PySide6 展示及 IPC 客户端，禁止直接操作图、数据库和浏览器 |
| xianyubao/worker | 装配依赖、管理进程、队列及资源。demo.py 只用于模拟 |
| xianyubao/workflow | graphs.py 定义 State、两张图和出口。后续按节点增加处理函数，通过注入调用业务能力 |
| xianyubao/domain | 纯业务数据与规则，禁止反向依赖框架、UI 或适配器 |
| xianyubao/adapters | imports.py 实现批次仓储，后续扩展、平台、模型和图片处理，页面选择器集中在平台实现内 |
| tests | 通过图入口测试行为，真实外部操作默认关闭 |

每个组合一个 thread_id。节点返回变更字段，条件节点每次显式赋 outcome。trace 仅供演示。生产目标是使用异步检查点，提交许可必须由任务进程独立管理。禁止将模拟处理器混入真实工作流。缺少业务实现时显式拒绝，不能用空函数回报成功。

## 0.9.1 三种文案风格

N09 每次生成或重写一组文案时，由 domain/listing_copy.py 的 choose_style 等概率抽取生活场景、痛点直说或细节体验。三者分别用生活片段、简短问答和具体动作切入。允许连续重复。模型只收到基础提示词与当前风格指令。模型未启用或结果未通过检查时，本地模板沿用同一次抽取。writer 保存来源及风格，切换与保存无需再次抽取。

首段三行依次使用 headline、need、solution，标题说明具体品名及特点，正文先解释买家的需求和商品如何满足需求。第二段合并 selling 和 guide，先讲本组卖点，多款再给选款建议，单款可补充用法。报价和提醒沿用原结构。旧稿不批量改写。新增品类时验证品名提取、组内事实和三种开场，未知品类的本地模板较通用，需人工复核。

## 0.9.0 分组卖点与文案复核

N09 每个子任务独立调用 domain/sale.py 的 draft。domain/listing_copy.py 保存系统提示词、输出检查和无模型模板。仅传货源标题、当前组名及本组规格。参考样本用于提炼写法，不打包、上传或在运行时读取。样本按想要人数筛选，不能据此推断转化率。

旧版开场直接说明品名和选款差异，第二段用组内事实解释具体用途，第三段由 domain/copy.py 逐项插入报价，末段提醒核对款式。未证实的清仓经历、成色和包邮等承诺不得从参考样本迁入。模型字段缺失、含价格、部分可识别的越组属性或夸张承诺时回退到本地模板。规则不能验证全部事实，需按本组图片及规格复核。

N10 的 ui/copy_review.py 分区编辑并实时预览。ui/tasks.py 按子任务 ID 和版本暂存未保存修改。历史自由格式草稿继续使用原编辑器，避免丢失原文。运行 `.venv/Scripts/python -m unittest tests.test_listing_copy -v` 检查组间隔离、异常回退、界面切换与报价保护。

## 0.8.0 本地草稿

当前版本以本节为准。自动流程 N05 确认后，每组由 N06 选图，N09 生成文案，N10 停止。worker 和 Agent 限制进入发布步骤。保存和重写文案均返回本地 N10。严禁在生产运行中取消暂停。历史提交逻辑只在测试中用拦截网络的页面或模拟对象验证。

- 商品页轮播由 adapters/source.py 单独采集。adapters/thumbnails.py 复用已加载的图片，gallery 存放最长边 1600 像素的本地预览。domain/materials.py 通过同源图片路径识别规格图的不同尺寸，优先使用对应轮播图，再退回规格缩略图。旧快照缺少 gallery 时不把无关网页图片当成附图。
- 多款按成员顺序各放一张规格图，再取轮播中首张非规格图作宣传图。单款以规格图为首图，取最多五张非规格图作附图。附图不足三张或缺图时给出提示。超过九张的明确分组保留完整草稿，未来发布前需另行处理张数上限。宣传图按位置选取，图中内容及授权需人工核对。
- 核价失败时保留缺项和原因，不推断运费或售价。文案使用当前组成员，模型输出不含报价，报价由本地插入。每个子任务独立保存，店铺和价格不传给模型。

## 0.6.1 商品采集

N03 在适配器按可见规格行提取报价和库存。display_price 保存商品页报价，spec_images 按规格名保存图片 URL，thumbnails 按 URL 指向本地 thumbs 目录中的图片内容摘要。缩略图只复用页面已加载的响应，独立于发布素材和报价复核。ui.capture 只读快照与本地预览。运行 python -m tools.capture_check 验证离线规格表、隐藏单价、复制链接和旧快照。

## 0.6.0 任务视图

导入按 source_id 去重。ui.progress 以导入任务 ID 聚合其产品执行记录，左侧一行对应一个来源任务，右侧按产品展示步骤快照。自动执行期间只允许切换查看，产品写操作和移除在处理完成后开放。已绑定的商品仍按闲鱼 ID 单独计数。

移除操作校验整组版本，写入 work.sqlite 的 removed 表并更新 data.sqlite 的导入状态。活动任务排除已移除行，货源查询保留 mappings 快照，防重记录不清除。旧库首次运行时按需建表。

## 0.5.0 自动流程

新导入任务由 worker.tasks 调用 workflow.agent.Agent。LangGraph 以步骤和业务版本恢复，采集后停在 N05，拆分事务创建多个产品，每个产品保留原始规格和独立报价。N13 只接受当前版本的显式发布命令。N14 先登记意图，N15 的许可只存在于该次调用内。提交后结果未知则停在核验，不再点击。模型只接收商品名和规格，禁止模型提供价格、页面动作和授权。

运行 python -m tools.agent_check 验证本地页面闭环，python -m tools.model_check 验证本地模型协议和密钥保存。禁止将演练指向真实平台。

## 0.3.0 旧任务兼容路径

N01 独立接收批次。任务页通过 QProcess 与 worker.tasks 交换逐行 JSON，worker 独占专用浏览器。workflow.steps 根据 jobs 中的步骤编号在来源图 N02–N05 或组合图 N06–N18 路由。每个用户命令只授权一个步骤，persist_step 以业务版本号提交变更。MVP 使用业务快照恢复，尚未切到生产 AsyncSqliteSaver。模拟处理器不参与真实业务。详见 [MVP 记录](MVP.md)。

## 平台操作节奏（N02 起验收）

任务进程统一调度程序主动发起的页面导航、表单操作与上传。同一平台跨任务串行，上一动作结束后默认至少等待 3 秒再开始下一动作，并等待页面就绪。平台要求更长时遵守更长间隔。用可取消的异步等待，不阻塞桌面交互。遇到限流、验证码或风险提示停止该平台队列，保留现场并提示人工处理，禁止循环重试或规避验证。提交结果未知只核验，不重发。N02 用模拟时钟验证跨任务间隔与暂停。本地解析、数据库操作和用户手动输入无需等待。
