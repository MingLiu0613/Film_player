# P0 验证记录

日期：2026-11-12。证据来自 Windows 本地开发会话，不作为 macOS 或最终发布验收证明。

## P0.1

- Windows 11 10.0.26200 x64，Python 3.13.13，PySide6 / Qt 6.12.0，FFmpeg 后端。
- `python tools/make_samples.py` 生成 130 秒、320×180、30fps 的四种样片；`ffprobe` 确认 H.264 / AAC 或无音轨。
- `python tools/probe_backend.py … --report .local/reports/backend-early.json`：四种组合均有实际解码帧，打开首帧 0.089–0.179 秒，暂停跳至 75% 的目标帧 0.016–0.017 秒。
- 尽早验证八档推进：0.25、0.5、0.75、1、1.25、1.5、2、3× 均通过；测得速率约 0.25、0.50、0.75、0.99–1.00、1.24–1.25、1.47–1.50、1.98–2.00、2.97–2.98。AAC 样片各档均有音频缓冲输出。
- 完整比赛：MKV，H.264 High / HE-AAC，1920×1080，59.94fps，7366.827 秒，约 8.18 GB。实际打开首帧 0.374 秒，暂停定位至 75%（约 01:32:05）目标帧 0.347 秒；八档解码推进均通过，3× 实测约 3.01。文件名、机器路径不写入仓库。
- `python tools/validate.py --suite p0.1 --pattern test_playback.py`：4 项通过（含四种组合的子用例），按钮、空格、拖动、状态保持、坏文件提示、重新打开、取消选择与完整修饰键匹配。
- 首轮错误文件测试遇到沙箱系统临时目录写入权限失败；改用 `.local/test-files/` 后定点及当前计划全量通过，原失败报告保留本地。
- 已检查真实窗口截图：仅打开、播放、进度、时间和状态，无 P1 / P2 入口。

## 尚待实机验收

| 平台 / 项目 | 状态 | 原因 / 执行方法 |
|---|---|---|
| macOS 全部容器、编码、快捷键、八档 | 待实机验收 | 当前无 Mac；按 README 建环境，生成四样片，运行探测和测试，再手工操作 |
| 用户日常 MP4 | 待实机验收 | 本机真实比赛只有 MKV；合成 MP4 通过不能替代日常文件补验 |
| 各档主观音画同步、音质 | 待实机验收 | 音频缓冲存在与时钟推进通过，不能证明人耳感知同步 |
| 不支持编码的实际样片 | 待实机验收 | 当前无该样片；错误路径通过损坏文件及空文件验证 |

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
