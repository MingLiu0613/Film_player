# P1 验证记录

基线 PRD v2.3；平台 Windows 11 x64，Python 3.13.13，Qt/PySide6 6.12.0，FFmpeg 9.0.1。本地真实 Qt/SQLite/解码器，无数据库或媒体 mock。macOS 14+ 当前无实机，所有 P1 项目均待实机验收。

## P1.1

`python tools/validate.py --suite p1.1`：18 项通过（含 P0 14 项）。红测先证明 Window 缺少比赛存储入口，再实现。验证比赛名称必填、可选元数据、修改关联、稍后填写仍可播放、完整身份核验、同场两源及重复关联去重、重启读取、数据库损坏/未知版本不覆盖。标记与回合功能尚未进入该项界面。

DDIA confirmed；Refactoring proceed；P0 安全网覆盖当前修改，未更改已有播放器语义。原始输出及同 stem 中文汇总在 `tests/unit/reports/`，不入库。rtk: used（Git），skipped-for-report（原生测试）。

## P1.2

`python tools/validate.py --suite p1.2`：22 项通过。先验证缺少标记/循环的红测，随后定点 4 项及全量通过。真实呈现帧记录起点与终点，3× 短区间实际多轮回跳，标记未写入数据库；无效终点保留起点，定位中拒绝标记，长按 M 不重复，源切换清除状态。四种大小跳转在暂停/2× 下按区间边界处理，拖动区间内保留循环、区间外关闭。循环控制独立于引擎，仅新增打开/结束事件和即时绝对定位选项，P0 保持可用。Refactoring Review: proceed。

## 验证边界

原生 Qt 桌面应用，无 Web、Mobile、跨服务 API；Playwright、Chrome DevTools、Maestro、SEO/GEO、Knowledge Ingest、API Contract 均 not-needed。BDD traceable：`features/games.feature` 对应 `tests/test_games.py` 与 `tests/test_library.py`。GitNexus 无 MCP/索引，skipped；Trellis 未配置；未启动 Channel 或子 Agent。

数据只写本地用户目录数据库和测试忽略目录，未将真实录像、数据库、机器路径、构建/报告产物提交。源录像定位保存在用户数据库，重新定位须核验 SHA-256，不按同名文件猜测。
