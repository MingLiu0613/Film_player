# 篮球录像

本地桌面播放器，交付范围为 P0.1–P0.3。产品基线见 [PRD v2.1](docs/PRD-v2.1.md)。已有下载工具及本地录像保留在 `filmroom/`，播放器不依赖 libtorrent。

## Windows

安装官方 Python **3.13（64 位）** 和 Git。以下命令在仓库根目录执行：

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m player
```

## macOS

安装 python.org Python **3.13**（universal2）及 Git。固定 Qt 6.12 wheel 要求 **macOS 14+**，提供 Apple Silicon / Intel universal2；已核对 wheel 可解析，实际构建和播放待 Mac 验收。

```bash
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m player
```

这是直接运行源码的原生桌面应用，无需 Node、Web 服务或系统播放器。创建环境、安装固定依赖即完成运行环境构建。两端使用同一分支，提交后在另一台电脑 `git pull --ff-only`；首次使用 `git clone <你的仓库地址>`，然后进入克隆目录执行以上命令。不要复制 `.venv`。

本地分支为 `feature/p0-player`。本目录起初没有 Git 仓库，现已初始化；尚未提供 GitHub 地址，因此没有配置 origin 或推送。拿到空 GitHub 仓库后执行 `git remote add origin <仓库地址>` 和 `git push -u origin feature/p0-player`。另一台电脑执行 `git clone -b feature/p0-player <仓库地址>`。如果远端已有历史，先 fetch 并检查历史，避免强制覆盖。

## 构建独立桌面应用

在对应平台本机构建，不能把 Windows 的产物拷到 Mac 运行。固定打包依赖位于 `requirements-build.txt`。

```powershell
# Windows
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe tools/build.py
.\dist\BasketballFilm\BasketballFilm.exe
```

```bash
# macOS
.venv/bin/python -m pip install -r requirements-build.txt
.venv/bin/python tools/build.py
open dist/BasketballFilm.app
```

Windows 分发时复制整个 `dist/BasketballFilm/`，其中 `_internal/` 包含 Qt 插件、FFmpeg 库及依赖，不能只复制 exe。Mac 复制整个 `.app`。源码和构建产物都只读取用户自己选择的录像；未集成云端服务。

## 操作与验收

打开录像后默认暂停，空格或「播放」按钮切换播放状态；拖动底部进度条按源视频时间定位。错误提示下仍可重新打开录像。

← / → 默认后退 / 前进 5 秒；Shift + ← / → 默认后退 / 前进 30 秒。「跳转设置」可分别修改，接受正整数秒，保存后重启保留。无效字段保留旧值并提示；另一个有效字段仍可保存。设置只包含这两个秒数，保存在 Qt 标准用户配置目录的 `jump-settings.json`，不存入仓库。设置输入、输入法和系统文件窗口优先处理键盘。快速连续方向键按最近目标累加，跳转限制在头尾，保持播放 / 暂停状态。

`[` 降一档、`]` 升一档；右下角直接选 **0.25×、0.5×、0.75×、1×、1.25×、1.5×、2×、3×**。到边界不再变动；长按方括号不连续变档。变速保持源位置与播放 / 暂停状态，跳转和拖动保持当前速度，新录像恢复 1×。Ctrl、Alt、Meta 或额外 Shift 组合不会被当作裸键动作。音量使用系统音量控制。

1. 分别打开 MP4 / MKV 的 H.264 + AAC、H.264 无音轨四种样片，检查首帧、播放、暂停、声音、进度拖动和时间。
2. 用完整比赛拖到后半场，观察实际画面，记录从打开到首帧和从拖动到目标帧的耗时。
3. 选择空文件、损坏文件、不支持编码文件，确认错误可理解且可重新选择。取消文件选择应保留当前录像。
4. 小跳改为 3、大跳改为 20，保存后退出并重启，确认设置保留。输入 `0`、`-1`、`2.5` 和文字，确认提示且保留旧值；取消不保存。
5. 暂停在 **00:01:00**，选择 **1×**，依次按 `]`、`→`、`Shift + →`、`[`、`←`、`Shift + ←`。位置依次应为 **60、63、83、83、80、60 秒**，速度先为 **1.25×**，按 `[` 后回 **1×**，全程保持暂停。可拖到 60 秒附近后用 1 秒小跳微调，再将小跳改回 3；自动测试使用引擎绝对定位精确设定 60 秒。
6. 选择 2×，按小跳仍前进源视频 3 秒。快速连续三次方向键累计 9 秒；Shift 组合不额外加小跳。靠近头尾验证范围限制、末尾画面及重新播放。
7. 有音轨、无音轨样片均用界面和键盘切遍八档；有音轨在每档人工检查声音和画面同步，交替变速、暂停、跳转，确认状态不变。编辑设置时输入方括号、空格、方向键和中文，录像不应响应。

## 自动验证

安装 FFmpeg（仅测试样片生成需要，应用运行不需要）：Windows `winget install --id Gyan.FFmpeg -e`；macOS `brew install ffmpeg`。

```powershell
# macOS 将下列 .venv\Scripts\python.exe 换成 .venv/bin/python
.\.venv\Scripts\python.exe tools/make_samples.py
.\.venv\Scripts\python.exe tools/probe_backend.py .local/samples/h264-aac.mkv .local/samples/h264-silent.mkv .local/samples/h264-aac.mp4 .local/samples/h264-silent.mp4 --report .local/reports/backend.json
.\.venv\Scripts\python.exe tools/validate.py --suite p0
```

测试需要登录桌面会话，执行期间会短暂显示测试窗口。样片与报告留本地，报告生成中文同名汇总。完整比赛探测可以将 `probe_backend.py` 的文件参数替换成自己的录像路径；报告不记录录像路径。

也可对实际应用适配层执行 `python -m tools.check_game <录像路径> --report .local/reports/full-game-adapter.json`。Windows 打包后执行 `python tools/check_windows_bundle.py` 检查 Qt 原生依赖是否可加载。构建脚本只清理构建子进程 PATH，防止开发机的其他工具 DLL 混入，不修改系统代理或环境变量。

## 引擎与扩展边界

Qt Multimedia **6.12.0** / PySide6 **6.12.0**，固定 `QT_MEDIA_BACKEND=ffmpeg`，Windows wheel 内 FFmpeg 实测 **9.0.1**（通过 `av_version_info()` 读取）。macOS 的捆绑库版本须随实机验收确认。依赖全部在 `requirements.txt` 精确锁定，包括 Qt 6.12 官方元包要求的 WebEngine / Pdf；应用不导入这些模块，打包时排除。上游：[qtmultimedia v6.12.0](https://github.com/qt/qtmultimedia/tree/v6.12.0)、[pyside-setup v6.12.0](https://github.com/pyside/pyside-setup/tree/v6.12.0)、[FFmpeg n9.0.1](https://github.com/FFmpeg/FFmpeg/tree/n9.0.1)。没有 fork 或修改上游代码；起始 tag / commit 不适用。上游许可随 wheel 分发（Qt LGPLv3 / 商业许可等）；重新打包分发时须保留许可及动态库替换能力。

`player/engine.py` 封装文件打开、播放状态、时长、位置、绝对跳转、速度与错误事件；UI 不直接操作 QMediaPlayer。`player/actions.py` 是键盘和控件共用的动作入口。时间接口使用整数微秒，来自源视频媒体时钟，与倍速无关；Qt 的 position / seek 精度为毫秒，实际帧呈现时间通过 `presented_position_us` 暴露。`seeking` 为真时 P1 应等待定位完成再标记。P1 区间采用 `[start_us, end_us)`，不可把文件路径当稳定源 ID；P0 不保存录像路径或比赛数据。

优先使用主视频轨时长，避免尾部音频比画面更长而错误延长源视频区间。请求正好到尾部时定位到视频最后 1 毫秒内的可呈现帧；端点本身没有视频帧。该精度限制不改变按源秒计算的跳转步长。

视频轨晚于容器起点时，以首次呈现帧为源时间零点，跳过音频前导，并将绝对跳转转换回底层媒体时间；已用非零视频起点的 MP4 / MKV 验证。

## 当前验证边界

macOS 尚待实机验收。合成音频的解码输出不等于人工音画同步验收。详细结果将记录在 `docs/VALIDATION.md`。媒体、机器路径、虚拟环境、构建产物、报告和下载状态均不提交。
