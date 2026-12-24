# 开发验证经验

## LESSON-20261126-audio-default-device：默认音频设备变化须显式跟随

- Date: 2026-11-26
- Tags: qt, audio, windows, validation
- Applicable scenarios: 播放器启动后连接耳机、切换系统默认输出设备。
- Severity: medium
- Source: 运行中 exe 的 Windows Core Audio 会话及 `tests/test_audio.py` 的失败回归。
- Problem: 视频正常播放且应用有音频峰值，但输出仍在已静音的旧扬声器，未跟随当前默认耳机。
- Root cause: Qt 6.12 的 QAudioOutput 构造时选定当时的默认设备；应用未监听 QMediaDevices.audioOutputsChanged 并更新输出。
- Fix: 引擎持有设备监视器，收到设备变化通知后仅在设备不同的情况下更新音频输出，保留媒体、速度、位置、音量和播放状态。
- Prevention: 解码缓冲不等于用户能听见声音；排查应同时检查实际应用会话的设备、静音、音量与峰值。回归覆盖 MP4 / MKV、播放 / 暂停和重复设备通知，物理热插拔与主观音画同步仍需实机确认。

## LESSON-20261112-native-value-sync：原生控件值同步与用户动作分开

- Date: 2026-11-12
- Tags: qt, windows, accessibility, validation
- Applicable scenarios: 进度条与速度框高频程序性刷新。
- Severity: medium
- Source: QTest 桌面验证的 Python 线程栈停在 QSlider.setValue / QComboBox.setCurrentIndex；无障碍处于激活状态。
- Problem: 部分原生值同步在 Python 回调中等待，累计测试无法结束；不是保存失败，具体系统组件未确认。
- Root cause: 已定位等待边界为原生控件值更新；更底层的阻塞来源不作无证据归因。
- Fix: 以 Qt queued native slot 传递值，速度只由 activated 派发命令；保留无障碍。定点与 34 项全量通过。
- Prevention: 先抓线程栈再定位，区分程序性同步与用户命令；原始日志运行中落盘，不让报告管道隐藏等待位置。

## LESSON-20261112-sqlite-context：连接上下文只管理事务

- Date: 2026-11-12
- Tags: sqlite, validation, backup
- Applicable scenarios: 临时连接、备份、测试辅助查询。
- Severity: low
- Source: 最终单元测试日志的 unclosed database ResourceWarning。
- Problem: with sqlite3.connect 会在退出时提交/回滚，但不关闭连接。
- Root cause: 把连接的事务上下文误认为资源关闭上下文。
- Fix: 用 contextlib.closing 管理连接寿命，保留内层事务上下文。
- Prevention: 检查通过测试的资源警告，备份目标和辅助连接也必须显式关闭。

## LESSON-20261112-association-mode：关联新比赛必须切换身份核验上下文

- Date: 2026-11-12
- Tags: qt, identity, drafts
- Applicable scenarios: 重开已保存回合后改变比赛关联。
- Severity: medium
- Source: P1 最终状态切换回归。
- Problem: 关联新比赛仍走旧回合的恢复回调，关联无法完成。
- Root cause: scanner 模式与旧的 opening_saved 上下文没有随关联一起重置。
- Fix: 明确改为 link 模式并清除旧恢复上下文；核验期间禁用比赛关联入口。
- Prevention: 不只覆盖首次打开路径，还测试恢复、重关联、失败和重试的交替状态；保留真实对话框回归。

## LESSON-20261112-versioned-build：构建不应清理用户正在运行的目录

- Date: 2026-11-12
- Tags: windows, pyinstaller, build
- Applicable scenarios: 用户运行旧版时交付新版桌面程序。
- Severity: high
- Source: P1 构建目录清理遇到旧进程 DLL 文件锁。
- Problem: 固定 dist 目录的 clean collect 会先删除部分未锁定文件，再在锁定 DLL 处失败。
- Root cause: 把运行中的分发目录当作可清理的构建临时目录。
- Fix: 每次写入独立版本目录，记录 latest-build.txt；补回缺失同版本依赖且保持旧 exe 哈希与进程。
- Prevention: 构建输出与活动分发目录隔离，不要求用户为正常构建关闭正在使用的旧版，不用终止进程绕过文件锁。

## LESSON-20261112-qt-time-signal：微秒时间不能经过 Qt 32 位 int 信号

- Date: 2026-11-12
- Tags: qt, source-time, loops
- Applicable scenarios: 长比赛的标记、区间循环与分析持久化。
- Severity: high
- Source: P1 一小时真实长样片的失败回归。
- Problem: Signal(int, int) 在约 35 分钟后无法传递微秒时间，编辑区不能收到回合。
- Root cause: Python int 被信号签名限制为 C++ 32 位 signed int。
- Fix: 区间信号传递 Python 整数对象，数据库保留整数微秒。
- Prevention: 同时覆盖短视频与大于 2^31 微秒的真实媒体标记，不能只测试较小时间。

## LESSON-20261112-local-fixtures：受限 Windows 会话的测试临时目录

- Date: 2026-11-12
- Tags: windows, sandbox, validation
- Applicable scenarios: 本地 Qt 集成验证、测试生成文件。
- Severity: low
- Source: P0.1 验证首次失败。
- Problem: 标准临时目录创建后，沙箱无法在其中写入测试文件或清理目录。
- Root cause: 当前执行环境的目录 ACL / 沙箱写入边界，非播放器媒体故障。
- Fix: 测试数据写入项目内已忽略的 `.local/`；环境安装使用受控授权。
- Prevention: 将本地生成样片、错误文件和报告放在可写且被 Git 忽略的目录；不把临时文件权限失败报告成解码失败。

## LESSON-20261112-qt-teardown：Qt 验证须检查原生进程退出码

- Date: 2026-11-12
- Tags: qt, validation, reports
- Applicable scenarios: 一个进程内重复创建原生视频窗口。
- Severity: medium
- Source: P0.2 集成测试显示 OK 但进程退出码为 Windows 原生异常。
- Problem: 只看断言结果会漏报退出时的崩溃；报告构建又因 `Path.with_suffix` 将阶段名中的点当扩展名而覆盖旧文件。
- Root cause: 测试窗口未显式销毁，Qt 对象留到 Python 退出；多点文件名不能用替换扩展名拼接新扩展名。
- Fix: teardown 显式 deleteLater 并派发 DeferredDelete；报告用完整文件名追加扩展名。
- Prevention: 同时检查断言与子进程退出码；每次报告检查带阶段、分支、时间戳的 raw / MD 成对存在。

## LESSON-20261112-video-endpoint：视频终点不等于容器终点

- Date: 2026-11-12
- Tags: qt, media, source-time, dependencies
- Applicable scenarios: 有音轨录像的尾部定位、跨平台依赖锁定。
- Severity: medium
- Source: P0.3 尾部真实帧回归及依赖干净安装检查。
- Problem: 音轨延续到视频之后，容器终点没有视频帧，等待目标帧会一直处于 seeking。精简绑定元包后又使 DLL 初始化失败。
- Root cause: 采用容器总时长而未区分主视频轨；未根据实际 wheel 内容确认初始化依赖。
- Fix: 主视频轨时长作为源视频范围，尾部物理定位到最后 1 毫秒的帧；恢复并固定官方元包全部依赖。
- Prevention: 使用真实视频帧验证尾部定位，不能只断言 positionChanged；锁定依赖后验证新环境和目标平台 wheel，不能从旧版拆包经验推断新版。

## LESSON-20261112-bundle-path：打包隔离工具宿主的 DLL 搜索路径

- Date: 2026-11-12
- Tags: windows, pyinstaller, qt, dll
- Applicable scenarios: 在集成工具宿主或配置了额外原生工具 PATH 的环境中打包。
- Severity: high
- Source: 用户看到 Windows 可执行文件的 QtWidgets 导入失败。
- Problem: 构建成功且源码测试通过，但原生包导入失败。
- Root cause: PyInstaller 从宿主 PATH 收集了 Poppler 的 ICU，Qt 实际依赖 Windows 系统 ICU，同名库的导出符号不兼容。
- Fix: 构建子进程使用 Python 和 Windows 系统目录的 PATH，重新 clean build；包内 QtWidgets、QtMultimedia、QtMultimediaWidgets 的原生加载与 ICU 来源验证通过。
- Prevention: 不将构建成功当运行成功；新进程检查包内动态库，保留本机构建环境边界，不改系统 PATH。

## LESSON-20261119-qt-dynamic-label-size：最小窗口必须覆盖动态长文本

- Date: 2026-11-19
- Tags: qt, ui, geometry, validation
- Applicable scenarios: 固定最小窗口中的动态按钮、标题、侧栏与表单布局。
- Severity: medium
- Source: `tests/test_presentation.py` 长比赛名、已保存列表、循环与草稿组合的失败几何回归。
- Problem: 空态 640×420 截图正常，但长比赛名使布局的 minimumSizeHint 达到 814px；实际窗口仍可能保持 640px，使子控件被挤压。
- Root cause: 动态 QPushButton 文本参与最小尺寸计算；仅检查窗口实际尺寸或空态截图，不能证明布局支持声明的最小宽度。
- Fix: 以原有短操作名的系统字体度量约束纯展示按钮尺寸建议，仅在绘制时省略长文本，保留实际文字、信号与业务逻辑。
- Prevention: 同时断言 minimumSizeHint、实际窗口尺寸及可见子控件矩形；用长动态文本、列表、草稿和状态栏组合构造最小窗口，不能只依赖默认空态截图。
- 同类边界：QComboBox 默认内容宽度策略也会被长选项撑大；真实打开比赛模态框曾达 1282px。限定展示尺寸策略后，以真实模态入口验证对话框宽度，保留选项原文与数据；省略按钮同时用 tooltip 暴露实际 label，避免只剩不可辨识的省略片段。
- 字体度量边界：省略算法必须使用实际绘制控件的 fontMetrics。标题改为 18px / 600 后，父窗口 14px 度量生成的字符串在两种窗口尺寸都超宽；以标题自身度量计算，并断言真实文字宽度、扩展名和完整 tooltip，才能验证省略结果而不只是 QLabel 矩形。

## LESSON-20261219-qt-keyboard-focus：键盘模式切换须验证真实焦点与编辑目标

- Date: 2026-12-19
- Tags: qt, keyboard, focus, ime, validation
- Applicable scenarios: 播放控件与长文本编辑器共享快捷键的桌面工作流。
- Severity: medium
- Source: 分析输入与播放快捷键切换的真实 QTest 回归。
- Problem: 展示编辑框不代表已经能够直接打字；文本控件获得焦点后，原有播放键会被输入保护拦截。退出循环也不能顺带清除当前分析目标。
- Root cause: 编辑焦点、播放循环与回合草稿是独立状态；只验证控件可见或直接调用动作不能覆盖实际键盘路由。
- Fix: 确认区间后聚焦编辑框，使用无字符功能键切换焦点或退出循环；仅在主窗口活动、无弹窗且输入法未组字时处理，保留文字、光标、选区和原回合身份。
- Prevention: QTest 将按键发送到实际 focusWidget，覆盖大小写输入、来回切换、修饰键、长按、输入法、弹窗以及退出循环后更新原回合；媒体状态异步变化应等待可观察条件。真实桌面测试、截图与其他会抢焦点的窗口操作必须串行运行，竞争过焦点的运行不能作为最终证据。
