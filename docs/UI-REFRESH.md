# Qt 界面更新

本次仅调整展示，保持现有播放、源时间跳转、倍速、快捷键、输入法、循环、比赛关联、回合排序、显式保存、草稿保护及恢复行为。沿用原生 Qt 控件、系统字体和平台按钮排序，不增加功能、菜单、动画或依赖。纯呈现且语义不变，因此不新增 BDD 场景；既有 `features/` 与自动测试继续作为行为依据。

## 视觉与布局

使用深色背景 `#141719`、侧栏 `#1A1F22`、输入面 `#21272B`、控件面 `#252C30`、分隔线 `#353E44`、边框 `#657179`、正文 `#F0F3F4`、辅助文字 `#ACB5BB`、薄荷绿 `#A9D5C0`、选中底色 `#263E33`。正文 14px，标题 18px / 600，分区 15px / 600，辅助 13px；圆角 6px，按钮使用随字体伸缩的最小高度，焦点不改变边框宽度。

标题独立于操作行；四个顶部按钮使用 8px 水平内边距和 8px 间距，保持窄窗完整可达。视频承担主区域伸缩，进度条独立一行，下方为播放、完整时间和八档速度。默认 1100×740，最小 640×420；侧栏最小 260、初始分配 320，6px splitter 且两侧不可折叠。侧栏边距 16、列表高度 100–180，编辑器伸缩，毫秒区间允许换行。

跳转 / 比赛对话框分别最小 360 / 400px，打开比赛 400px；表单边距 20、间距 12，反馈换行。原生文件选择窗口保持不变。

`player/theme.py` 集中 QSS 与表单间距；`ComboBox` 仅覆写绘制，以抗锯齿折线绘制小箭头，继承原有 QComboBox 交互、信号和弹出列表。覆盖 hover、pressed、focus、disabled、readonly、列表与滚动条状态。

动态比赛按钮使用 `ElidedButton`：尺寸建议以系统字体的四汉字宽度计算，绘制时省略超长文字；保留原实际 text、信号、提示用途和刷新逻辑。QA 长比赛名、长录像名、已保存列表、草稿和循环同时显示的回归先报告最小宽度建议 814px，修复后为 618px；实际窗口保持 640×420，相关可见控件矩形均在窗口内。

按钮 tooltip 包含未绘制省略的实际 label 和原有“补填比赛信息或修改当前录像的比赛关联”用途；实际 label 仍遵循原刷新逻辑的 18 字限制，不声称恢复超过该限制的比赛名。打开比赛和关联比赛的选择框使用最小内容长度 12 与 `AdjustToMinimumContentsLengthWithIcon`，避免长选项将对话框撑宽；原选项文本、数据、选择和速度框保持不变。

标题省略宽度使用标题控件自身的字体度量，匹配 18px / 600 的真实绘制；保留中间省略、文件扩展名和完整 tooltip。回归同时检查 1100×740 与 640×420 的实际标题文字宽度不超过控件宽度，避免误用父窗口 14px 字体计算后被裁切。此处仅更正 `refresh` 中这一处纯展示度量，不改变来源或状态更新。

## 修改边界与验证

生产改动限制在 `player/ui.py` 构造和样式、`player/review.py` 侧栏构造及打开比赛对话框展示、`player/game_dialog.py` 构造、纯展示模块 `player/theme.py`。刷新仅按上文更正标题字体度量；事件过滤、业务槽、保存、引擎、动作、存储和设置读写不变。

已运行开发基线：`python tools/validate.py --suite ui-baseline`，34 项通过；更新后定点：`python tools/validate.py --suite ui-affected --pattern test_analysis.py`，7 项通过。原生命令生成的中文汇总和 raw report 均保留在忽略目录 `tests/unit/reports/`，文件 stem 含 suite、分支及时间戳；最终全量和独立 QA 以其最新命名报告为准。

开发截图使用真实 Qt `QWidget.grab()`，仅写入 `.local/ui-refresh/`，未使用 computer-use / CUA / sky。Windows 640×420 的空态和草稿侧栏实测窗口维持最小尺寸，四操作按钮各 74×34，完整可见。截图反映对应构造状态，不代替保存流程或用户验收。

## 独立 QA 最终结果

测试人员接管独占验证环境后，新增 `tests/test_presentation.py` 四项呈现回归和 `tools/capture_ui.py` 截图工具。验收发现三项问题并串行交工程修复：长比赛名使最小布局建议宽 814px，修复后为 618px；打开比赛弹窗被长名称撑至 1282px，修复后保持紧凑宽度；标题字体从 14px 改为 18px 后省略度量不匹配，修正为标题实际字体度量，保留 `.mkv` 尾缀。前两项原红测、第三项截图及补充红测、修复和重跑证据均保留，最终不沿用工程的中间全量结论。

最终独立原生命令为 `python tools/validate.py --suite ui-qa-final`：**38/38 通过，23.923 秒，无跳过**。包含 34 项既有真实 Qt / FFmpeg / SQLite 与键盘 / IME 测试，以及 4 项布局和弹窗验收；未使用 offscreen。正式 raw report 和同 stem 中文汇总为 `tests/unit/reports/unit-report-ui-qa-final-feature_p1-analysis-2026_11_19-17_09_03.{txt,md}`，汇总补充本次三项问题、修复、重跑与证据边界。

最新 12 张 `QWidget.grab()` 截图及清单位于 `.local/ui-qa/2026_11_19-17_09_50/`。通过 `view_image` 审阅空态、1100×740 和 640×420 的长名称 / 列表 / 草稿 / 循环、毫秒区间、列表焦点及选中、滚动条、速度与比赛 popup、缺失源反馈、跳转无效输入、关联比赛长名称及必填反馈、打开比赛与未保存确认。两尺寸关键控件无重叠裁切、操作可达，标题正确省略并保留扩展名。截图使用构造展示状态，不代表媒体或保存流程实测；相关真实行为由全量测试提供证据。原生文件窗口未改，未宣称其用户操作验收完成。所有过程未使用 computer-use / CUA / sky。

计算对比度：正文 / 背景 16.15:1、辅助 / 输入面 7.25:1、选中正文 10.35:1、主按钮文字 11.12:1、焦点 / 输入面 9.33:1、滚动条 / 底面 3.32:1。普通边框 / 控件面为 2.83:1，是低优先级视觉残余；控件仍有文字、形状与高对比焦点，不因此扩大本次美术修改，也不声称所有非文本边界均达到 3:1。

已有 PyInstaller 可用，原生命令 `python tools/build.py` 已生成新 Windows 独立目录包，退出码 0，未安装依赖或删除旧包。构建日志已清理工作区与用户目录，保存为 `.local/reports/ui-refresh-build-2026_11_19-17_09_52.{txt,md}`。`dist/latest-build.txt` 指向 `dist/p1-20261119-170953-095625/BasketballFilm/BasketballFilm.exe`；分发须带整个 BasketballFilm 目录。随后 `python tools/check_windows_bundle.py` 退出码 0，三个 Qt 原生扩展及 SQLite 加载成功，ICU 来自 Windows 系统；证据为 `.local/reports/ui-refresh-dll-2026_11_19-17_11_35.{txt,md}`。这仅证明构建和原生依赖加载，不替代打包应用逐项播放验收。

`rtk git diff --check` 通过；报告型验证、截图与构建使用原生命令（`rtk: skipped-for-report`），只读 Git 检查使用 rtk。ruff 未安装，未额外安装；Python 已由真实测试和截图工具执行。Web / Mobile / API / SEO / Knowledge Ingest 不适用。证据为 Windows 本地 dirty 工作树，`Evidence Source: developer-local`、`Source Revision: dirty`、`Evidence Publication: local-only`，不能作为 clean PR head 证明。

macOS、其他系统缩放、原生文件窗口、主观音画同步和打包应用逐项手工播放仍须相应实机。回滚时仅恢复本次展示文件，保留已有团队配置和本地用户数据；旧独立包保持原目录，可从旧版本启动。
