# P1 实现边界（PRD v2.3）

按 P1.1、P1.2、P1.3、P1.4 分项实现、验证和提交；维持 P0 原生 Qt/FFmpeg、简洁布局和源时间契约。未完整调用 grill-with-docs：用户提供的 PRD 与代码事实已明确范围。DDD Boundary Review: confirmed。

## 数据

SQLite `games(game_id PRIMARY KEY, revision, document)` 每场仅一行，document 保存名称、可选日期/赛事/主客队和有序 sources。每组有稳定 source_id、可更换的 locator、SHA-256、大小、源时长和按保存顺序追加的 rounds。Round 严格为 start_time、end_time、annotate；无持久化 Round ID。编辑用 source_id + 原始保存下标定位，列表排序不改存储顺序。P2 稳定素材 ID 不提前实现。

SQLite 事务将区间与文本一起写入，revision 乐观并发校验防止旧编辑覆盖。全量 SHA-256 在后台核验，核验期间仍能操作播放器；旧任务结果按 token 丢弃，关闭可取消。文件核验前后 size/mtime 必须一致。重新定位必须完整散列与大小匹配。路径只存在用户本地数据库，不写入项目产物。数据库版本为 1；未知版本、坏库或写失败提示错误，不自动重建覆盖。备份用 SQLite backup API。

DDIA Data Design Review: confirmed。单机单库强一致事务，无跨服务同步；写失败回滚，草稿保留；新回合仅保存时持久化，循环和未完成起点不入库。比赛关联修改只影响当前录像后续保存，旧比赛已保存回合不会静默迁移。

## 会话与 UI

播放引擎继续只负责媒体。动作层共享标记、取消、退出循环和跳转边界。循环时大小快进 >= B 回 A、不结转，快退 <= A 停 A；拖动出区间退出循环。以呈现帧的源时间标记，定位未完成不可标记。

顶部仅增加比赛关联与打开比赛入口；分析与本场回合在右侧可调整宽度侧栏，未使用时隐藏编辑区。文本采用原生多行编辑，按原文保存。文本、IME、对话框优先，不吞播放器外的输入。无 P2 筛选与结构化字段。

切换录像/回合、开始新回合、关闭前，文字相对上次保存有变化则提示保存/放弃/返回；任何失败或取消不清草稿。无比赛时先关联且保留区间和文字。保存空文本合法。回合列表按源组保存顺序、组内 start_time 与保存下标排序；源缺失仍显示文本，可验证后重新定位。

## 验证

BDD 中文场景 + 英文关键字；unittest / QTest 真实 SQLite、Qt、FFmpeg，保留 P0 回归，逐项增加。真实媒体 130 秒合成与完整比赛均可用；macOS 当前无机器，逐项标待实机验收。无 Web/Hybrid/API，Playwright、Maestro、SEO 不适用。rtk 用于 Git；报告验证使用原生 Python。
