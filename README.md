# 篮球录像

**新会话从这里开始**　先读 [项目 Bible](BIBLE.md) 了解目标、当前进度、验证与下一步。每次有实质进展，按 [AGENTS.md](AGENTS.md) 同步更新。

本地桌面播放器，已实现 P0 与 P1.1–P1.4。最新产品基线见 [PRD v2.3](docs/PRD-v2.3.md)，P1 实测与待实机项目见 [验证记录](docs/P1-VALIDATION.md)。已有下载工具及本地录像保留在 `filmroom/`，播放器不依赖 libtorrent。

## Codex 角色团队

项目提供产品经理、工程师、设计师、测试人员四个可复用角色。职责、共享工作树写入交接和验证边界见 [团队协作规则](docs/AGENT-TEAM.md)。在支持项目角色发现的 Codex 中，可复制以下提示，将方括号内容换成当前任务：

```text
请调用 product_manager subagent，针对 [目标] 阅读项目事实，明确本次范围、非目标、业务规则和可观察验收；只读交付方案。
请调用 designer subagent，针对 [已确认需求] 设计极简 Qt 原生界面，交付布局、控件、交互状态和验收标准；只读交付方案。
请调用 engineer subagent，按 [已确认需求与设计] 实现 [范围]；由主会话指定允许写入路径，完成开发验证并交接 tester。
请调用 tester subagent，独立验收 [范围]；先由主会话交接验证环境和授权测试资产写入路径，使用项目工具生成验证证据，生产修复交回 engineer。
```

只调用当前任务需要的角色；客户端未提供按角色名加载能力时，由主会话读取 `.codex/agents/` 下的对应定义后在子任务提示中绑定职责。角色继承父会话权限，不构成独立沙箱。

## Windows

安装官方 Python **3.13（64 位）** 和 Git。以下命令在仓库根目录执行：

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m player
```

## macOS

安装 python.org Python **3.13**（universal2）及 Git。固定 Qt 6.12 wheel 要求 **macOS 14+**，提供 Apple Silicon / Intel universal2；已核对 wheel 可解析，实际构建和播放待 Mac 验收。

第一次在 Mac 使用时，先从 GitHub 克隆当前开发分支：

```bash
git clone --branch feature/p1-analysis https://github.com/MingLiu0613/Film_player.git
cd Film_player
python3.13 --version
```

然后在项目目录创建 Mac 自己的虚拟环境并启动：

```bash
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m player
```

之后同步 Windows 上已推送的更新：

```bash
git pull --ff-only
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m player
```

不要将 Windows 的 `.venv` 或 `dist/` 拷到 Mac。首次验证可先打开 Mac 本地的一份有声 MP4 / MKV，确认播放、暂停、跳转及耳机声音；不需要安装 `filmroom/requirements.txt`，其中的下载依赖与播放器运行无关。FFmpeg 命令行仅在生成自动测试样片时需要。

这是直接运行源码的原生桌面应用，无需 Node、Web 服务或系统播放器。创建环境、安装固定依赖即完成运行环境构建。两端使用同一分支，提交并推送后在另一台电脑 `git pull --ff-only`；首次使用按上面的命令克隆并安装。不要复制 `.venv`。

GitHub 仓库为 [MingLiu0613/Film_player](https://github.com/MingLiu0613/Film_player)，当前开发分支为 `feature/p1-analysis`。日常在修改所在电脑提交后执行 `git push`，再在另一台电脑执行 `git pull --ff-only`。如果两端都修改了代码，先提交各自改动并处理分支分歧，避免强制覆盖。旧 P0 基线仍保留在本地 `feature/p0-player` 分支。

## 构建独立桌面应用

在对应平台本机构建，不能把 Windows 的产物拷到 Mac 运行。固定打包依赖位于 `requirements-build.txt`。

```powershell
# Windows
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe tools/build.py
& (Get-Content .\dist\latest-build.txt)
```

```bash
# macOS
.venv/bin/python -m pip install -r requirements-build.txt
.venv/bin/python tools/build.py
open "$(cat dist/latest-build.txt)"
```

每次构建写入独立的 `dist/p1-时间戳/`，具体启动位置写入本地 `dist/latest-build.txt`，避免清理正在使用的旧版本。Windows 分发时复制该次构建的整个 `BasketballFilm/`，其中 `_internal/` 包含 Qt 插件、FFmpeg 库及依赖，不能只复制 exe。Mac 复制整个 `.app`。

## 设置与快捷键

点右上角的设置图标，或按默认的 **Ctrl + ,** 打开设置。「跳转时间」调整小跳和大跳秒数，「快捷键」管理播放、标记、分析、比赛、倍速及窗口操作。同一用户在这台电脑上使用的键盘共用一套设置。

1. 按操作名称或现有键位搜索，点击右侧键位，再按一次单键或组合键。点击 × 解除绑定。可以先交换两个键，再保存。
2. 若两项占用相同按键，界面会标红并提示操作名。解除冲突后点「保存」，快捷键和界面提示立即更新。点「取消」放弃本次改键。「恢复默认快捷键」也需要保存，保留跳转秒数。
3. 编辑分析时文字和常用编辑键优先。建议为切换看球、退出循环和保存分析选择功能键或组合键。输入法组字、弹窗和下拉菜单优先处理按键。系统拦截的组合键无法由播放器接收。数字小键盘和主键盘数字键分别识别。

默认 **Ctrl + O** 打开录像，**Ctrl + S** 保存当前回合分析。下文按键均以默认设置为例。测试全流程或改键可查看 [快捷键场景](features/shortcuts.feature)。

## 操作与验收

首页支持拖入单个本地 MP4 或 MKV，也可以点击「打开录像」或「打开比赛」。打开录像后默认暂停，空格或「播放」按钮切换播放状态；拖动底部进度条按源视频时间定位。错误提示下仍可重新打开录像。

← / → 默认后退 / 前进 5 秒；Shift + ← / → 默认后退 / 前进 30 秒。「设置」里的「跳转时间」可分别修改，接受正整数秒，保存后重启保留。无效字段保留旧值并提示；另一个有效字段仍可保存。跳转秒数和自定义快捷键保存在 Qt 标准用户配置目录的 `jump-settings.json`，不存入仓库。设置输入、输入法和系统文件窗口优先处理键盘。快速连续方向键按最近目标累加，跳转限制在头尾，保持播放 / 暂停状态。

`[` 降一档、`]` 升一档；右下角直接选 **0.25×、0.5×、0.75×、1×、1.25×、1.5×、2×、3×**。到边界不再变动；长按方括号不连续变档。变速保持源位置与播放 / 暂停状态，跳转和拖动保持当前速度，新录像恢复 1×。Ctrl、Alt、Meta 或额外 Shift 组合不会被当作裸键动作。音量使用系统音量控制。

1. 分别打开 MP4 / MKV 的 H.264 + AAC、H.264 无音轨四种样片，检查首帧、播放、暂停、声音、进度拖动和时间。
2. 用完整比赛拖到后半场，观察实际画面，记录从打开到首帧和从拖动到目标帧的耗时。
3. 选择空文件、损坏文件、不支持编码文件，确认错误可理解且可重新选择。取消文件选择应保留当前录像。
4. 小跳改为 3、大跳改为 20，保存后退出并重启，确认设置保留。输入 `0`、`-1`、`2.5` 和文字，确认提示且保留旧值；取消不保存。
5. 暂停在 **00:01:00**，选择 **1×**，依次按 `]`、`→`、`Shift + →`、`[`、`←`、`Shift + ←`。位置依次应为 **60、63、83、83、80、60 秒**，速度先为 **1.25×**，按 `[` 后回 **1×**，全程保持暂停。可拖到 60 秒附近后用 1 秒小跳微调，再将小跳改回 3；自动测试使用引擎绝对定位精确设定 60 秒。
6. 选择 2×，按小跳仍前进源视频 3 秒。快速连续三次方向键累计 9 秒；Shift 组合不额外加小跳。靠近头尾验证范围限制、末尾画面及重新播放。
7. 有音轨、无音轨样片均用界面和键盘切遍八档；有音轨在每档人工检查声音和画面同步，交替变速、暂停、跳转，确认状态不变。编辑设置时输入方括号、空格、方向键和中文，录像不应响应。

## 回合分析（P1）

1. 打开录像时，选择已有比赛、新建比赛或「稍后填写」。名称必填，日期、赛事、主客队选填。顶部比赛按钮可补填信息或修改关联；关联只影响当前录像的后续保存，旧比赛的已保存回合仍保留。
2. 在播放或暂停时按 **M** 记起点，定位到更晚画面再按 **M**，立即从起点开始循环，并自动聚焦右侧分析框，可直接打字。第二次位置须晚于第一次；长按只记一次，画面正在定位时会提示等待。「取消起点」清除未确认标记，「关闭循环」从当前位置继续。
3. 循环中大小快进到达或越过终点直接回起点，不结转余量；快退到达或越过起点停在起点，继续后退也停在起点。循环、速度、原有播放 / 暂停状态保持。拖动到区间外退出循环，拖动到区间内保留。
4. 确认区间后分析区从右侧滑入，视频等比缩小。拖动分隔线可调整编辑区宽度。按 **F6**、**Esc** 或点击画面收起面板，再按 **F6** 恢复编辑，保留文字、光标和选区；回到播放后可用空格、方向键、方括号控制播放。**F8** 在编辑框或其他主窗口控件中都能退出循环，从当前位置继续播放，保持倍速和焦点，仍可补写并保存刚才的回合。没有循环时 F8 不改变播放状态或未确认起点。侧栏显示当前键盘模式与按键提示。

   点击 **保存分析** 才将回合写入当前比赛，也允许先保存空文字。无比赛时会提示关联，取消或失败保留输入。除已绑定的功能键和命令组合键外，编辑框优先处理按键，包括大小写 M、空格、方向键和方括号。两键只在播放器主窗口活动时有效，输入法组字、弹窗或下拉菜单优先；添加 Shift / Ctrl / Alt / Meta 不触发，长按不重复。部分笔记本需配合 Fn 使用功能键。
5. **打开比赛** 恢复已保存回合。点击标题栏的列表图标展开「本场回合」，按源录像分组、组内按起点排序；同起点按保存顺序显示。点击回合即定位并循环，分析同步切换；补写后保存更新原回合。区间显示到毫秒，内部保存整数微秒，取自实际呈现帧。
6. 开始新回合、切换回合 / 录像、正常关闭前，文字有修改会询问保存、放弃或返回编辑。保存失败保持原区间和文字，可重试。并发更新冲突时先复制草稿，再重新打开比赛、粘贴并保存，避免覆盖另一处更新。
7. 原录像缺失时，列表和分析仍可阅读、编辑和保存。用 **重新定位录像** 选择原文件的完整副本；核验大小与完整 SHA-256，错误副本不会改写原引用。

首次关联与重开录像时会后台核验完整身份，期间可继续播放和写分析。大型文件需要等待核验完成再保存新回合；本机约 8 GB 比赛核验约 63 秒。同一活动源内点击回合复用播放器，避免重复核验。修改比赛关联在核验完成后操作。

## 本地数据与备份

每场比赛在 SQLite 只有一行记录，内含按源 ID 分组的回合；每个 Round 只有 `start_time`、`end_time`、`annotate`。数据库名为 `library.sqlite3`，保存在 Qt 的标准用户应用数据目录（`AppLocalDataLocation`）。跳转设置仍存标准用户配置目录。开发测试可用 `BASKETBALLFILM_LIBRARY` 指向隔离数据库。

备份前正常关闭应用，将 `library.sqlite3` 复制到独立位置；录像原文件另行备份。代码克隆不包含比赛数据或录像；跨机器迁移这些本地文件后，在比赛中重新定位录像。SQLite 库版本为 1，损坏或未知版本会报错而不重建覆盖。回滚源码可 `git switch feature/p0-player` 后重新运行 / 构建；先备份 P1 数据库，不删除用户数据。

## 自动验证

本项目测试不使用 `computer-use`。使用 unittest / QTest 驱动真实 Qt、FFmpeg 和 SQLite，配合本地原生依赖检查、构建与隔离数据库 smoke；实际用户操作验收按下面的清单执行。

安装 FFmpeg（仅测试样片生成需要，应用运行不需要）：Windows `winget install --id Gyan.FFmpeg -e`；macOS `brew install ffmpeg`。

```powershell
# macOS 将下列 .venv\Scripts\python.exe 换成 .venv/bin/python
.\.venv\Scripts\python.exe tools/make_samples.py
.\.venv\Scripts\python.exe tools/probe_backend.py .local/samples/h264-aac.mkv .local/samples/h264-silent.mkv .local/samples/h264-aac.mp4 .local/samples/h264-silent.mp4 --report .local/reports/backend.json
.\.venv\Scripts\python.exe tools/validate.py --suite p1-final
.\.venv\Scripts\python.exe -m tools.smoke_p1 .local/samples/h264-aac.mkv --report .local/reports/p1-synthetic.json
```

测试需要登录桌面会话，执行期间会短暂显示测试窗口。样片与报告留本地，报告生成中文同名汇总。完整比赛探测可以将 `probe_backend.py` 的文件参数替换成自己的录像路径；报告不记录录像路径。

也可对实际应用适配层执行 `python -m tools.check_game <录像路径> --report .local/reports/full-game-adapter.json`。Windows 打包后执行 `python tools/check_windows_bundle.py` 检查 Qt 原生依赖和 FFmpeg 播放插件是否可加载。构建脚本只清理构建子进程 PATH，防止开发机的其他工具 DLL 混入，不修改系统代理或环境变量。

Windows 播放器和后端探测脚本启动时会为当前进程注册 PySide6 自带的 DLL 目录，避免 Qt 加载 FFmpeg 失败后自动改用 Windows Media。排查时运行 `python tools/validate.py --suite playback --pattern test_playback.py`，其中 `test_windows_uses_ffmpeg_plugin_for_video` 在打开样片后检查实际加载的插件。仅设置 `QT_MEDIA_BACKEND=ffmpeg` 无法证明插件加载成功。

完整 P1 桌面验收：`python -m tools.smoke_p1 <完整比赛路径> --report .local/reports/p1-full-game.json`。它使用隔离数据库，验证 10 分钟附近循环、四种边界跳转、2× 保持、两次保存、长文本、重开窗口 / 数据库与列表更新；原录像只读。Mac 将 `python` 替换为 `.venv/bin/python`，运行同一命令。

双平台人工验收：用 00:10:00–00:10:12 循环，暂停在 00:10:10 快进 5 秒、30 秒均回起点；从 00:10:02 快退 5 秒、30 秒停在起点，重复快退仍不越界。先保存 00:12:00 再保存 00:03:00 的回合，确认列表反序排列、点击即循环、编辑保存不新增数量。再保存同场另一源的回合，确认仍一条比赛记录且点击打开正确文件。验证重启、丢失原文件、错误重新定位、取消切换和长文本原文保留。P0 四种容器/音轨组合、八档与六键组合继续按上文步骤回归。

## 引擎与扩展边界

Qt Multimedia **6.12.0** / PySide6 **6.12.0**，固定 `QT_MEDIA_BACKEND=ffmpeg`，Windows wheel 内 FFmpeg 实测 **9.0.1**（通过 `av_version_info()` 读取）。macOS 的捆绑库版本须随实机验收确认。依赖全部在 `requirements.txt` 精确锁定，包括 Qt 6.12 官方元包要求的 WebEngine / Pdf；应用不导入这些模块，打包时排除。上游：[qtmultimedia v6.12.0](https://github.com/qt/qtmultimedia/tree/v6.12.0)、[pyside-setup v6.12.0](https://github.com/pyside/pyside-setup/tree/v6.12.0)、[FFmpeg n9.0.1](https://github.com/FFmpeg/FFmpeg/tree/n9.0.1)。没有 fork 或修改上游代码；起始 tag / commit 不适用。上游许可随 wheel 分发（Qt LGPLv3 / 商业许可等）；重新打包分发时须保留许可及动态库替换能力。

`player/engine.py` 封装文件打开、播放状态、时长、位置、绝对跳转、速度与错误事件；UI 不直接操作 QMediaPlayer。`player/actions.py` 是键盘和控件共用的动作入口。时间接口使用整数微秒，来自源视频媒体时钟，与倍速无关；Qt 的 position / seek 精度为毫秒，实际帧呈现时间通过 `presented_position_us` 暴露。`seeking` 为真时 P1 应等待定位完成再标记。P1 区间采用 `[start_us, end_us)`，不可把文件路径当稳定源 ID；P0 不保存录像路径或比赛数据。

优先使用主视频轨时长，避免尾部音频比画面更长而错误延长源视频区间。请求正好到尾部时定位到视频最后 1 毫秒内的可呈现帧；端点本身没有视频帧。该精度限制不改变按源秒计算的跳转步长。

视频轨晚于容器起点时，以首次呈现帧为源时间零点，跳过音频前导，并将绝对跳转转换回底层媒体时间；已用非零视频起点的 MP4 / MKV 验证。

## 当前验证边界

macOS 尚待实机验收。合成音频的解码输出不等于人工音画同步验收。P0 结果见 `docs/VALIDATION.md`，P1 结果见 `docs/P1-VALIDATION.md`。媒体、机器路径、虚拟环境、构建产物、报告和下载状态均不提交。
