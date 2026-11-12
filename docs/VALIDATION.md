# P0 验证记录

日期：2026-11-12。证据来自 Windows 本地开发会话，不作为 macOS 或最终发布验收证明。

## P0.1

- Windows 11 10.0.26200 x64，Intel Core Ultra 5 235U，Python 3.13.13，PySide6 / Qt 6.12.0，FFmpeg 9.0.1 后端。GPU 型号读取被系统拒绝，未据此推断硬件加速能力。
- `python tools/make_samples.py` 生成 130 秒、320×180、30fps 的四种样片；`ffprobe` 确认 H.264 / AAC 或无音轨。
- `python tools/probe_backend.py … --report .local/reports/backend-early.json`：四种组合均有实际解码帧，打开首帧 0.089–0.179 秒，暂停跳至 75% 的目标帧 0.016–0.017 秒。
- 尽早验证八档推进：0.25、0.5、0.75、1、1.25、1.5、2、3× 均通过；测得速率约 0.25、0.50、0.75、0.99–1.00、1.24–1.25、1.47–1.50、1.98–2.00、2.97–2.98。AAC 样片各档均有音频缓冲输出。
- 完整比赛：MKV，H.264 High / HE-AAC，1920×1080，59.94fps，7366.827 秒，约 8.18 GB。实际打开首帧 0.374 秒，暂停定位至 75%（约 01:32:05）目标帧 0.347 秒；八档解码推进均通过，3× 实测约 3.01。文件名、机器路径不写入仓库。
- `python tools/validate.py --suite p0.1 --pattern test_playback.py`：4 项通过（含四种组合的子用例），按钮、空格、拖动、状态保持、坏文件提示、重新打开、取消选择与完整修饰键匹配。
- 首轮错误文件测试遇到沙箱系统临时目录写入权限失败；改用 `.local/test-files/` 后定点及当前计划全量通过，原失败报告保留本地。
- 已检查真实窗口截图：仅打开、播放、进度、时间和状态，无 P1 / P2 入口。

## P0.2

- `python tools/validate.py --suite p0.2`：P0.1 + P0.2 共 8 项通过，进程退出码 0。
- 四种完整键组合实测：60 → 63 → 83 → 80 → 60 秒，全程暂停；Shift 不叠加小跳。
- 三次快速右方向从最近目标累计为 69 秒；Ctrl + Shift + 方向未匹配播放器动作。
- 头尾限制、播放中跳转保持播放；设置输入和 IME preedit 优先，未触发播放或跳转。
- 默认 5 / 30、保存 3 / 20 后从独立新 Python 进程读取、无效值保留、单字段更新、损坏配置回退、实际不可写路径均通过。
- 首轮所有断言通过但 Qt 在进程退出时发生原生崩溃；定位为测试窗口对象延迟销毁，测试 teardown 显式销毁后定点及 8 项全量通过。未隐藏非零进程退出码。
- 报告阶段名中的点曾被 `with_suffix` 误当扩展名而覆盖早期快照；已改为追加扩展名，当前命名 raw / MD 成对保留。早期被覆盖的报告不作为最终证据。
- DDIA Data Design Review: confirmed，原子替换两个设置，无数据库迁移。Refactoring Review: proceed，无需生产代码重构。

## P0.3 与最终范围

- `python tools/validate.py --suite p0-final`：P0.1–P0.3 共 **14 项通过**，含多样片子用例，进程退出码 0。最终报告为本地 `tests/unit/reports/unit-report-p0-final-feature_p0-player-*.txt` 与同 stem `.md`，以最近一次时间戳为准；汇总包含用例、场景、保留轮次、失败修复和版本信息。
- P0.3 先跑红测：方括号未变速及缺少速度控件；实现后定点通过，再跑当前计划全量。八档 UI、键盘逐档、边界保持、长按不连变、新文件恢复 1×，播放 / 暂停状态保持均有真实 Qt 测试。
- 四种基准组合分别执行六键组合：`60, 63, 83, 83, 80, 60` 秒；速度由 `1 → 1.25 → 1`，全程保持暂停。2× 下小跳准确增加源视频 3 秒，拖动后仍为 2×，播放中继续变速仍播放。
- 额外回归：视频比音轨晚 2 秒开始、容器终点 8 秒的 MP4 / MKV，首帧归零，源时长 6 秒，源 2 秒正确定位到容器 4 秒。Qt 对 Matroska DURATION 标签与 MP4 stream duration 的行为不同，适配层做了转换，不按文件扩展名猜测容器。
- 尾部回归先失败：容器 AAC 尾部比视频长 21 毫秒，容器末尾无视频帧，定位一直 pending。改用视频轨范围并将末尾物理定位到最后 1 毫秒后，定点与全量通过；同位置重复定位、尾部重新播放也通过。
- 最终适配层完整比赛探测：`python -m tools.check_game <本地录像> --report .local/reports/full-game-adapter.json`，源视频时长 7366.776 秒，首帧 0.398 秒，75% 目标帧 0.342 秒，暂停定位后以 3× 恢复播放通过。
- Windows 独立目录构建：`python tools/build.py`，PyInstaller 6.22.3。首次包实际启动报 QtWidgets DLL 导入失败；定位到构建环境 PATH 中的 Poppler 同名 ICU 被错误收集。改用构建子进程专属 PATH 后，`python tools/check_windows_bundle.py` 在新进程加载包内 QtWidgets、QtMultimedia、QtMultimediaWidgets 均成功，ICU 来自 Windows 系统；后台启动存活检查通过。
- 用户按 Escape 停止 Computer Use 后未再操作桌面窗口；修复后打包程序的实际点击播放仍建议按 README 复核，不能将原生 DLL 加载探测写成手工播放通过。源码版窗口的实际播放由 QTest + 真实解码器覆盖。
- macOS 14+ universal2 固定 wheel 依赖解析通过，不能替代 macOS 构建 / 播放验收。

| Windows 实际输入 | 打开 / 暂停 / 跳转 | 八档实际解码推进 | 六键组合 | 主观音画同步 |
|---|---|---|---|---|
| MP4 / H.264 + AAC，130 秒合成 | passed | passed | passed | 待实机验收 |
| MP4 / H.264 无音轨，130 秒合成 | passed | passed | passed | 不适用 |
| MKV / H.264 + AAC，130 秒合成 | passed | passed | passed | 待实机验收 |
| MKV / H.264 无音轨，130 秒合成 | passed | passed | passed | 不适用 |
| MKV / H.264 High + HE-AAC，完整比赛 | passed，75% 后恢复 | passed | 未在该场文件单独复做 | 待实机验收 |

## 尚待实机验收

| 平台 / 项目 | 状态 | 原因 / 执行方法 |
|---|---|---|
| macOS 全部容器、编码、快捷键、八档 | 待实机验收 | 当前无 Mac；按 README 建环境，生成四样片，运行探测和测试，再手工操作 |
| 用户日常 MP4 | 待实机验收 | 本机真实比赛只有 MKV；合成 MP4 通过不能替代日常文件补验 |
| 各档主观音画同步、音质 | 待实机验收 | 音频缓冲存在与时钟推进通过，不能证明人耳感知同步 |
| 不支持编码的实际样片 | 待实机验收 | 当前无该样片；错误路径通过损坏文件及空文件验证 |
| 修复后 Windows 打包版逐项操作 | 待实机验收 | 原生依赖加载和后台启动已验证；用户停止了界面自动化 |

## Book Gate 结果与发布边界

| Skill | 选择 | Gate state | 审核结论 |
|---|---|---|---|
| DDD | on-demand | not-required | 用户已明确 P0 与源时间边界，无新领域模型；未完整调用 grill-with-docs |
| DDIA | required | passed | confirmed；两个设置归当前用户所有，JSON 原子替换、读取坏值回退、写失败保留旧值，无异步队列和迁移 |
| Legacy | required（验证发现边界缺陷后升级） | passed | characterized；真实红测固化尾部与非零视频起点，修复后定点和全量通过 |
| Refactoring | required | passed | proceed；维持引擎 / 动作 / 设置 / UI 分离，无任务外重构 |
| Release | required | blocked | Windows 可执行代码可交付；macOS、日常 MP4、主观音画同步及修复后包的手工复核尚未完成，不能宣称双平台正式验收完毕 |

Release Readiness Review：`blocked`（完整双平台验收）。失败防护包含读取 / 解码错误、30 秒打开超时、设置原子写入失败恢复；本地仅加载一个媒体源，无服务容量、队列或线上发布负载。回滚可新建分支检出 P0.1 或 P0.2 提交，设置只有两个兼容字段，删除 / 恢复配置前先自行备份。当前交付代码与本机产物，不对未执行的平台作通过承诺。

## 工具与证据范围

- BDD: traceable；`features/playback.feature` → `tests/test_playback.py`；完整比赛场景用真实后端探测补充，人工画面确认仍按 README 执行。
- rtk: used（Git 检查）；skipped-for-report（原生 Python 测试、媒体探测及报告写入）。
- Chrome DevTools / Playwright MCP / Playwright CLI / Playwright Web Tests：not-needed / skipped；这是 Qt 原生桌面应用，没有 Web 页面。
- Java / Maestro CLI / Maestro MCP / Maestro Mobile / Maestro Web Smoke / Maestro Flow Assets：not-needed / skipped；无移动或 Hybrid 应用。
- Web UI 测试资产、Knowledge Ingest、Cross-repo context、API Contract、SEO/GEO：not-needed。
- E2E Mode: not-needed（测试类别为原生桌面真实解码集成）；Mock Strategy: none。未用生产 mock。
- Final Test Report / Run Summary MD: generated，原始输出和同 stem 中文汇总留 `tests/unit/reports/`；媒体探测 JSON + 同 stem MD 留 `.local/reports/`，均被忽略。
- Evidence Source: developer-local；Source Revision: dirty（开发验证）；Environment Alignment: verified（本机）/ unverified（macOS）；Evidence Publication: local-only。
- GitNexus: skipped，无可调用 MCP 或已有索引。Channel: 未启动。Trellis: 本项目未配置，不创建初始化文件。
