# P1 验证记录

基线 PRD v2.3；平台 Windows 11 x64，Python 3.13.13，Qt/PySide6 6.12.0，FFmpeg 9.0.1。本地真实 Qt/SQLite/解码器，无数据库或媒体 mock。macOS 14+ 当前无实机，所有 P1 项目均待实机验收。

## P1.1

`python tools/validate.py --suite p1.1`：18 项通过（含 P0 14 项）。红测先证明 Window 缺少比赛存储入口，再实现。验证比赛名称必填、可选元数据、修改关联、稍后填写仍可播放、完整身份核验、同场两源及重复关联去重、重启读取、数据库损坏/未知版本不覆盖。标记与回合功能尚未进入该项界面。

DDIA confirmed；Refactoring proceed；P0 安全网覆盖当前修改，未更改已有播放器语义。原始输出及同 stem 中文汇总在 `tests/unit/reports/`，不入库。rtk: used（Git），skipped-for-report（原生测试）。

## P1.2

`python tools/validate.py --suite p1.2`：22 项通过。先验证缺少标记/循环的红测，随后定点 4 项及全量通过。真实呈现帧记录起点与终点，3× 短区间实际多轮回跳，标记未写入数据库；无效终点保留起点，定位中拒绝标记，长按 M 不重复，源切换清除状态。四种大小跳转在暂停/2× 下按区间边界处理，拖动区间内保留循环、区间外关闭。循环控制独立于引擎，仅新增打开/结束事件和即时绝对定位选项，P0 保持可用。Refactoring Review: proceed。

## P1.3

`python tools/validate.py --suite p1.3-final`：29 项计划范围回归。新增 5 项真实分析流程及 1 项多源/备份用例。验证约十万字多行文本、原回合更新而非追加、空文字保存、取消无比赛关联保留草稿、新回合/文件/关闭取消保护、输入焦点不触发快捷键、实际不可写路径失败后重试、离线读取与编辑、全散列错文件拒绝、乐观并发冲突及 SQLite 触发器造成事务回滚。同一游戏两源的 Round 严格三字段，备份恢复后原文含 CRLF 完整保留。

长录像新增回归先复现 Qt 32 位信号溢出：3600000000 微秒无法传递；Loop 完成信号改传 Python 整数对象后，一小时起止标记、短循环、旧回归通过。Legacy Change Safety Review: characterized；Refactoring Review: proceed。当前源内切换已验证回合复用活动播放器，不重复读取全文件；跨源/重启重新打开仍核验完整身份。

## P1.4 与整体验收

`python tools/validate.py --suite p1-final`：34 项通过，包含全部 P0 和 P1 回归。列表红测先证明缺少入口，新增定点验证按起点排序、相同起点稳定保存顺序、源分组顺序、点击 3 分钟/12 分钟的回合循环、原回合更新、跨源打开正确 MP4、取消切换恢复原选中状态、源缺失仍有完整列表、错误副本拒绝及正确副本重新定位。

另补实际关联对话框验收：先写分析再选择比赛，后台核验后完成保存且文字不丢。恢复回合后重新关联比赛的回归先发现旧核验模式未重置；修复后定点 7 项、累计 34 项通过，旧比赛回合未迁移或覆盖。Legacy characterized；Refactoring proceed。

### 原生桌面 smoke

`python -m tools.smoke_p1 <文件> --report <本地报告>` 使用真实窗口、解码器、数据库及全文件散列；数据只写 `.local/` 隔离数据库，录像只读。

| 输入 | 本轮结果 |
|---|---|
| 130 秒 MKV / H.264 + AAC | passed；首次打开+身份核验 0.412 秒，60–72 秒循环，四种跳转、2× 保持、69004 字多行文本、两个回合、重开数据库和窗口、列表点击并更新原回合 |
| 7366.776 秒完整比赛 MKV / H.264 High + HE-AAC，1080p59.94 | passed；首次打开+完整 SHA-256 核验 62.732 秒；约 10 分钟处呈现帧区间 `[599999000, 611995000)` 微秒，四种循环边界、2×、69004 字文本、两个回合、一条比赛记录、重开恢复及原回合更新 |
| 3700 秒 H.264 无音轨 MKV | passed；一小时标记、3/12 分钟列表与相同起点排序，用于覆盖大于 Qt 32 位 int 的源时间 |
| MP4 / H.264 + AAC 与无音轨 | P0 播放/八档 UI/六键回归通过，P1 跨源点击与文件核验通过；主观音画同步仍待人工 |

合成与真实比赛 JSON + 同 stem 中文 MD 分别保存在 `.local/reports/p1-synthetic.*` 和 `p1-full-game.*`。Qt 窗口截图已检查侧栏、文字、列表高亮与控件布局；QVideoWidget 的 GPU 视频平面不能由 QWidget.grab 完整证明，画面解码与定位另由有效 QVideoFrame 验证，不把黑色截图区域判成播放成功证据。

### Windows 构建

`python tools/build.py`：独立版本目录构建成功，位置由 `dist/latest-build.txt` 记录。`python tools/check_windows_bundle.py` 检查包内 Qt 三个扩展、SQLite 原生库及系统 ICU。首次构建尝试复用旧目录时，正在运行的 P0 播放器持有 DLL 文件锁；清理未能完成。现已改成每次新目录构建，并补回旧目录缺失的 18 个同版本依赖文件；原 exe 哈希未改变，未终止用户运行的旧版进程。

用户明确要求以后不再使用 computer-use 做测试，已停止相关操作并写入 README；后续不使用该工具。打包程序的人工操作验收仍留给用户，不能把 DLL 加载探测写成手工通过。

## Book Gate 收尾

收尾检查发现备份目标和部分测试辅助连接的 ResourceWarning，已用显式 closing 保留事务并关闭连接。相关备份用例与串行全量 34 项通过，覆盖边循环边输入和关闭前保存。并行构建期间一次累计验证等待被中断，未定位到确定原因，不作为通过证据；此后串行全量重新完成。后续正式验证与构建串行执行，避免同时控制桌面验证环境。

进一步线程栈定位：原生桌面等待发生在 QSlider.setValue / QComboBox.setCurrentIndex 的值刷新；记录到无障碍接口激活，未发现后台线程直接更新 UI。具体系统组件未确认；将这两类控件的程序性同步交给 Qt 原生 queued slot，在 Python 回调之外执行，并将速度命令绑定到用户 activated 信号，保留无障碍能力。测试验证程序性同步不派发播放动作，键盘与用户选择仍正确。修改后定点 4 项、正式全量 34 项通过且无 ResourceWarning；中间失败及中断记录保留，不算最终通过。报告执行器直接写入 raw 文件，等待时也能读取诊断日志。

| 审核 | Gate state | 实际结论 |
|---|---|---|
| DDD | passed | confirmed；Game 是数据库聚合记录，Source ID 与路径分离，Round 三字段，会话循环不落库；P2 不进入 |
| DDIA | passed | confirmed；SQLite 事务、revision、防损坏覆盖、全身份核验、写失败保留草稿、备份恢复均有验证 |
| Legacy | passed | characterized；长时间信号溢出、关联核验模式及构建目录文件锁均由失败证据锁定，并完成对应修复 |
| Refactoring | passed | proceed；沿用引擎接口，分开 Loop / Store / Review / UI；未扩展下载工具或 P2 |
| Release | blocked | Windows 代码及本机构建已交付；macOS、双平台人工音画同步和打包版手工操作尚待实机验收，不宣称完整双平台发布通过 |

Release Readiness Review：`blocked`（双平台最终验收）。本机自动验证完成；无线上服务、队列、限流或部署迁移。单媒体与单库事务，背景散列可取消；身份失败禁止回放错误来源，数据失败保留输入，未知库版本不覆盖。回滚检出 P0 分支并重建，先备份用户数据库。运行中的旧构建用独立输出目录隔离，新构建不清理旧目录。

## 验证边界

原生 Qt 桌面应用，无 Web、Mobile、跨服务 API；Playwright、Chrome DevTools、Maestro、SEO/GEO、Knowledge Ingest、API Contract 均 not-needed。BDD traceable：`features/games.feature` 对应 `tests/test_games.py` 与 `tests/test_library.py`。GitNexus 无 MCP/索引，skipped；Trellis 未配置；未启动 Channel 或子 Agent。

数据只写本地用户目录数据库和测试忽略目录，未将真实录像、数据库、机器路径、构建/报告产物提交。源录像定位保存在用户数据库，重新定位须核验 SHA-256，不按同名文件猜测。
