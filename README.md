# 篮球录像

本地桌面播放器，当前交付 P0.1–P0.2。产品基线见 [PRD v2.1](docs/PRD-v2.1.md)。已有下载工具及本地录像保留在 `filmroom/`，播放器不依赖 libtorrent。

## Windows

安装官方 Python **3.13（64 位）** 和 Git。以下命令在仓库根目录执行：

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m player
```

## macOS

安装 python.org Python **3.13**（universal2）及 Git。支持 macOS 13+、Apple Silicon / Intel，以 Qt wheel 的实际平台要求为准。

```bash
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m player
```

这是直接运行源码的原生桌面应用，无需 Node、Web 服务或系统播放器。创建环境、安装固定依赖即完成运行环境构建。两端使用同一分支，提交后在另一台电脑 `git pull --ff-only`；首次使用 `git clone <你的仓库地址>`，然后进入克隆目录执行以上命令。不要复制 `.venv`。

## 操作与验收

打开录像后默认暂停，空格或「播放」按钮切换播放状态；拖动底部进度条按源视频时间定位。错误提示下仍可重新打开录像。

← / → 默认后退 / 前进 5 秒；Shift + ← / → 默认后退 / 前进 30 秒。「跳转设置」可分别修改，接受正整数秒，保存后重启保留。无效字段保留旧值并提示；另一个有效字段仍可保存。设置只包含这两个秒数，保存在 Qt 标准用户配置目录的 `jump-settings.json`，不存入仓库。设置输入、输入法和系统文件窗口优先处理键盘。快速连续方向键按最近目标累加，跳转限制在头尾，保持播放 / 暂停状态。

1. 分别打开 MP4 / MKV 的 H.264 + AAC、H.264 无音轨四种样片，检查首帧、播放、暂停、声音、进度拖动和时间。
2. 用完整比赛拖到后半场，观察实际画面，记录从打开到首帧和从拖动到目标帧的耗时。
3. 选择空文件、损坏文件、不支持编码文件，确认错误可理解且可重新选择。取消文件选择应保留当前录像。

## 自动验证

安装 FFmpeg（仅测试样片生成需要，应用运行不需要）：Windows `winget install --id Gyan.FFmpeg -e`；macOS `brew install ffmpeg`。

```powershell
# macOS 将下列 .venv\Scripts\python.exe 换成 .venv/bin/python
.\.venv\Scripts\python.exe tools/make_samples.py
.\.venv\Scripts\python.exe tools/probe_backend.py .local/samples/h264-aac.mkv .local/samples/h264-silent.mkv .local/samples/h264-aac.mp4 .local/samples/h264-silent.mp4 --report .local/reports/backend.json
.\.venv\Scripts\python.exe tools/validate.py --suite p0.1
```

测试需要登录桌面会话，执行期间会短暂显示测试窗口。样片与报告留本地，报告生成中文同名汇总。完整比赛探测可以将 `probe_backend.py` 的文件参数替换成自己的录像路径；报告不记录录像路径。

## 引擎与扩展边界

Qt Multimedia **6.12.0** / PySide6 **6.12.0**，固定 `QT_MEDIA_BACKEND=ffmpeg`，Windows wheel 内 FFmpeg 实测 **9.0.1**（通过 `av_version_info()` 读取）。macOS 的捆绑库版本须随实机验收确认。依赖全部在 `requirements.txt` 精确锁定；仅安装 Essentials、Addons、shiboken，不安装无关的 WebEngine。上游：[qtmultimedia v6.12.0](https://github.com/qt/qtmultimedia/tree/v6.12.0)、[pyside-setup v6.12.0](https://github.com/pyside/pyside-setup/tree/v6.12.0)、[FFmpeg n9.0.1](https://github.com/FFmpeg/FFmpeg/tree/n9.0.1)。没有 fork 或修改上游代码；起始 tag / commit 不适用。上游许可随 wheel 分发（Qt LGPLv3 / 商业许可等）；重新打包分发时须保留许可及动态库替换能力。

`player/engine.py` 封装文件打开、播放状态、时长、位置、绝对跳转、速度与错误事件；UI 不直接操作 QMediaPlayer。`player/actions.py` 是键盘和控件共用的动作入口。时间接口使用整数微秒，来自源视频媒体时钟，与倍速无关；Qt 的 position / seek 精度为毫秒，实际帧呈现时间通过 `presented_position_us` 暴露。`seeking` 为真时 P1 应等待定位完成再标记。P1 区间采用 `[start_us, end_us)`，不可把文件路径当稳定源 ID；P0 不保存录像路径或比赛数据。

## 当前验证边界

macOS 尚待实机验收。合成音频的解码输出不等于人工音画同步验收。详细结果将记录在 `docs/VALIDATION.md`。媒体、机器路径、虚拟环境、构建产物、报告和下载状态均不提交。
