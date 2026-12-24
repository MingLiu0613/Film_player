import sys
from PySide6.QtCore import Qt, QEvent, QMetaObject, Q_ARG
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                               QHBoxLayout, QLabel,
                               QFileDialog, QLineEdit, QTextEdit, QAbstractSpinBox,
                               QDialog,
                               QSplitter, QPlainTextEdit)
from .motion import VideoSurface, Notice
from .engine import Engine
from .actions import Actions, Action, RATES
from .shortcuts import PLAYBACK, JUMPS, portable, editor_key, works_in_editor
from .settings import Settings
from .library import Store, LibraryError
from .identity import Scanner
from .game_dialog import GameDialog
from .loop import Loop
from .review import ReviewMixin
from .theme import STYLE, ComboBox
from .preferences import JumpDialog
from .controls import Button, Timeline, app_icon
from .home import TitleBar, Home


def clock(us):
    seconds = max(0, us // 1000000)
    return f'{seconds // 3600:02}:{seconds // 60 % 60:02}:{seconds % 60:02}'


class Window(ReviewMixin, QMainWindow):
    def __init__(self, settings=None, store=None):
        super().__init__()
        self.setWindowTitle('篮球录像')
        if sys.platform != 'darwin':
            self.setWindowFlag(Qt.FramelessWindowHint)
        self.setWindowIcon(app_icon())
        self.setAcceptDrops(True)
        self.resize(1100, 740)
        self.setMinimumSize(640, 420)
        self.composing = False
        self.settings = settings or Settings()
        self.notice = ''
        self.game_id = self.source_id = self.record = None
        self._link_requested = self._hashing = False
        self._verified_signature = None
        try:
            self.store = store or Store()
        except LibraryError as error:
            self.store = None
            self.notice = str(error)
        self.scanner = Scanner(self)
        self.scanner.finished.connect(self._identity_ready)
        root = QWidget()
        root.setObjectName('workspace')
        self.setCentralWidget(root)
        self.workspace = root
        outer = QVBoxLayout(root)
        outer.setContentsMargins(5, 5, 5, 5)
        outer.setSpacing(0)
        root.setMouseTracking(True)
        self.title = QLabel('篮球录像')
        self.title.setObjectName('title')
        self.title.setTextFormat(Qt.PlainText)
        self.title.setSizePolicy(self.title.sizePolicy().Policy.Ignored,
                                 self.title.sizePolicy().Policy.Preferred)
        self.open_button = Button('打开录像', 'folder', icon_only=True)
        self.open_button.clicked.connect(self.choose_file)
        self.game_button = Button('关联比赛', 'link', icon_only=True)
        self.game_button.clicked.connect(self.associate_game)
        self.open_game_button = Button('打开比赛', 'library', icon_only=True)
        self.open_game_button.clicked.connect(self.choose_game)
        self.open_game_button.setEnabled(self.store is not None)
        self.settings_button = Button('设置', 'settings', icon_only=True)
        self.settings_button.clicked.connect(self.show_settings)
        self.bar = TitleBar(self)
        outer.addWidget(self.bar)
        self.splitter = QSplitter(Qt.Horizontal)
        self.splitter.setHandleWidth(1)
        self.splitter.setChildrenCollapsible(False)
        outer.addWidget(self.splitter, 1)
        content = QWidget()
        self.splitter.addWidget(content)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(10, 2, 10, 9)
        layout.setSpacing(6)
        self.home = Home(self)
        layout.addWidget(self.home, 1)
        self.video = VideoSurface()
        self.video.setFocusPolicy(Qt.StrongFocus)
        layout.addWidget(self.video, 1)
        self.message = QLabel()
        self.message.setTextFormat(Qt.PlainText)
        self.message.setWordWrap(True)
        self.message.setAccessibleName('播放状态')
        self.feedback_bar = Notice()
        feedback = QHBoxLayout(self.feedback_bar)
        feedback.setContentsMargins(4, 2, 4, 2)
        feedback.addWidget(self.message)
        layout.addWidget(self.feedback_bar)
        self.loop_bar = Notice()
        loop_row = QHBoxLayout(self.loop_bar)
        self.loop_status = QLabel()
        self.loop_status.setWordWrap(True)
        self.loop_bar.setObjectName('loopBar')
        self.loop_status.setObjectName('loopState')
        loop_row.setContentsMargins(12, 3, 4, 3)
        loop_row.addWidget(self.loop_status, 1)
        self.cancel_mark = Button('取消起点', kind='secondary', height=30)
        self.cancel_mark.clicked.connect(lambda: self.actions.dispatch(Action.CANCEL_START))
        self.exit_loop = Button('关闭循环', kind='secondary', height=30)
        self.exit_loop.clicked.connect(lambda: self.actions.dispatch(Action.EXIT_LOOP))
        loop_row.addWidget(self.cancel_mark)
        loop_row.addWidget(self.exit_loop)
        layout.addWidget(self.loop_bar)
        self.transport = QWidget()
        controls = QHBoxLayout(self.transport)
        controls.setContentsMargins(0, 0, 0, 0)
        self.play_button = Button('播放', 'play', 'primary', icon_only=True, height=42)
        self.play_button.clicked.connect(lambda: self.actions.dispatch(Action.TOGGLE))
        controls.setSpacing(4)
        self.back = Button('快退', 'back', icon_only=True)
        self.forward = Button('快进', 'forward', icon_only=True)
        self.back.clicked.connect(lambda: self.actions.dispatch(Action.SMALL_BACK))
        self.forward.clicked.connect(lambda: self.actions.dispatch(Action.SMALL_FORWARD))
        controls.addWidget(self.back)
        controls.addWidget(self.play_button)
        controls.addWidget(self.forward)
        controls.addSpacing(6)
        self.timeline = Timeline()
        self.timeline.setAccessibleName('录像进度')
        self.timeline.setRange(0, 1000000)
        self.timeline.sliderMoved.connect(self.preview)
        self.timeline.sliderReleased.connect(self.scrub)
        layout.addWidget(self.timeline)
        self.time = QLabel('00:00:00 / 00:00:00')
        self.time.setAccessibleName('当前时间和总时长')
        self.time.setObjectName('clock')
        controls.addWidget(self.time)
        controls.addStretch()
        self.mark_button = Button('标记回合', 'mark')
        self.mark_button.clicked.connect(lambda: self.actions.dispatch(Action.MARK))
        controls.addWidget(self.mark_button)
        self.speed = ComboBox()
        self.speed.setAccessibleName('播放速度')
        for rate in RATES:
            self.speed.addItem(f'{rate:g}×', rate)
        self.speed.setCurrentIndex(3)
        self.speed.activated.connect(
            lambda _: self.actions.dispatch(Action.SET_RATE, self.speed.currentData()))
        controls.addWidget(self.speed)
        layout.addWidget(self.transport)
        self.engine = Engine(self.video.videoSink(), self)
        self.engine.open_started.connect(self.video.reset)
        self.loop = Loop(self.engine, self)
        self.loop.changed.connect(self.refresh)
        self.editor_codes = set()
        self.setup_review()
        self.actions = Actions(self.engine, self.settings, self.loop, self.before_action)
        self.engine.changed.connect(self.refresh)
        QApplication.instance().installEventFilter(self)
        self.setStyleSheet(STYLE)
        self.refresh_shortcuts()
        self.refresh()

    def choose_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, '打开本地录像', '', '录像 (*.mp4 *.mkv);;所有文件 (*)')
        if path:
            self.open_local(path)

    def dragEnterEvent(self, event):
        urls = event.mimeData().urls()
        if len(urls) == 1 and urls[0].isLocalFile() and urls[0].toLocalFile().lower().endswith(('.mp4', '.mkv')):
            event.acceptProposedAction()
            self.home.hint.setText('松开以打开录像')

    def dragLeaveEvent(self, event):
        self.home.hint.setText('将 MP4 或 MKV 录像拖到这里')

    def dropEvent(self, event):
        self.dragLeaveEvent(event)
        event.acceptProposedAction()
        self.open_local(event.mimeData().urls()[0].toLocalFile())

    def open_local(self, path):
        if not self.guard_changes():
            return
        gid = None
        if self.store:
            try:
                dialog = GameDialog(self.store, self.game_id, self)
                if dialog.exec() != QDialog.Accepted:
                    return
                gid = dialog.game_id
            except LibraryError as error:
                self.notice = str(error)
        self.open_video(path, gid)
    def _load_video(self, path, game_id=None, scan_mode='link'):
        self.scanner.cancel()
        self._verified_signature = None
        self.game_id, self.source_id = game_id, None
        self.record = self.store.load(game_id) if game_id and self.store else None
        self._link_requested = False
        self._hashing = False
        self._scan_mode = scan_mode
        self.notice = ''
        self.engine.open(path)
        self._link_requested = bool(game_id)
        self.refresh()
        if self.mode == 'edit':
            self.annotation.setFocus()
        else:
            self.video.setFocus()

    def associate_game(self, required=False):
        if not self.store:
            return False
        if not required and not self.guard_changes():
            return False
        try:
            dialog = GameDialog(self.store, self.game_id, self, required)
            if dialog.exec() != QDialog.Accepted:
                return False
            old_gid, old_sid = self.game_id, self.source_id
            self.scanner.cancel()
            self._scan_mode = 'link'
            self._opening_saved = None
            self.game_id, self.source_id = dialog.game_id, None
            self.record = self.store.load(self.game_id) if self.game_id else None
            self._link_requested, self._hashing = bool(self.game_id), False
            if self.game_id == old_gid and old_sid:
                self.source_id, self._link_requested = old_sid, False
                if self.selected_round:
                    self.draft_revision = self.record.revision
            elif self.selected_round:
                self.selected_round, self.draft_revision = None, None
                self.saved_text = ''
                self._dirty = bool(self.annotation.toPlainText())
            self.notice = ''
            self.refresh()
            return bool(self.game_id)
        except LibraryError as error:
            self.notice = str(error)
            self.refresh()
            return False

    def _identity_ready(self, identity, error):
        if self._scan_mode != 'link':
            self.saved_identity_ready(identity, error)
            return
        self._hashing = False
        self._link_requested = False
        if error:
            self.notice = error
        elif identity and self.game_id and self.engine.source:
            try:
                self.source_id = self.store.link(self.game_id, identity, self.engine.duration_us)
                self.record = self.store.load(self.game_id)
                self._verified_signature = (identity['sha256'], identity['size'], identity['locator'])
                self.notice = ''
            except LibraryError as problem:
                self.notice = str(problem)
        if self._save_when_ready:
            self._save_when_ready = False
            self.annotation.setReadOnly(False)
            if self.source_id:
                self.save_annotation()
        self.refresh()

    def show_settings(self):
        dialog = JumpDialog(self.settings, self)
        dialog.exec()
        dialog.deleteLater()
        self.refresh_shortcuts()
        self.refresh()
        target = {'edit': self.annotation, 'list': self.round_list, 'watch': self.video}[self.mode]
        target.setFocus()

    def refresh_shortcuts(self):
        hint = self.settings.hint
        self.editor_codes = {code for code, key in self.settings.shortcuts.items() if works_in_editor(key)}
        self.home.refresh_keys(self.settings.labels)
        if sys.platform != 'darwin':
            self.bar.minimize.setToolTip(hint('MINIMIZE', '最小化'))
            self.bar.maximize.setToolTip(hint('MAXIMIZE', self.bar.maximize.text()))
            self.bar.close_button.setToolTip(hint('CLOSE', '关闭播放器'))
        self.video.setToolTip('   ·   '.join((hint('MARK', '标记回合'), hint('TOGGLE', '播放 / 暂停'),
                                               hint('EDIT', '切换分析输入'), hint('RESUME', '退出循环并继续播放'))))
        for button, code, label in (
                (self.play_button, 'TOGGLE', '播放 / 暂停'), (self.open_button, 'OPEN', '打开录像'),
                (self.home.open, 'OPEN', '打开录像'), (self.home.games, 'GAMES', '打开比赛'),
                (self.open_game_button, 'GAMES', '打开比赛'), (self.settings_button, 'SETTINGS', '设置'),
                (self.list_button, 'LIST', '本场回合'), (self.save_button, 'SAVE', '保存分析'),
                (self.relink_button, 'RELINK', '重新定位录像'), (self.cancel_mark, 'CANCEL_START', '取消起点'),
                (self.collapse, 'COLLAPSE', '收起面板'),
                (self.mark_button, 'MARK', '标记起点 / 终点')):
            button.setToolTip(hint(code, label))
        self.annotation.setToolTip(hint('EDIT', '返回看球') if 'EDIT' in self.editor_codes else '点击画面返回看球')
        self.exit_loop.setToolTip(hint('EXIT_LOOP', '关闭循环') + '\n' + hint('RESUME', '退出循环并继续播放'))
        for button, direction, label in ((self.back, 'BACK', '快退'), (self.forward, 'FORWARD', '快进')):
            button.setToolTip(hint('SMALL_' + direction, f'{label} {self.settings.small_seconds} 秒') +
                              '\n' + hint('LARGE_' + direction, f'{label} {self.settings.large_seconds} 秒'))
        self.speed.setToolTip(hint('RATE_DOWN', '降一档') + '    ' + hint('RATE_UP', '升一档'))
        for index, rate in enumerate(RATES):
            self.speed.setItemData(index, hint(f'RATE_{index}', f'{rate:g}×'), Qt.ToolTipRole)

    def update_loop_label(self):
        if self.loop.interval:
            start, end = self.loop.interval
            seconds = (end - start) / 1_000_000
            mark = self.settings.labels['MARK']
            suffix = f'   ·   {mark} 新回合' if mark and self.mode == 'watch' and self.width() > 700 else ''
            self.loop_status.setText(f'循环中   {seconds:g} 秒{suffix}')
        else:
            message = self.loop.message
            if message == self.loop.START_HINT:
                message = '已记录起点，' + self.settings.hint('MARK', '确认终点。')
            self.loop_status.setText(message)

    def refresh(self):
        engine = self.engine
        self.update_review()
        loop_active = bool(self.loop.message or self.loop.interval or self.loop.start is not None)
        if loop_active:
            self.update_loop_label()
            self.cancel_mark.setVisible(self.loop.start is not None)
            self.exit_loop.setVisible(self.loop.interval is not None)
        self.loop_bar.reveal(loop_active)
        if self._link_requested and not self._hashing and engine.ready:
            self._hashing = True
            self.scanner.start(engine.source.path)
        self.game_button.setToolTip(self.settings.hint('LINK', self.record.data['name'] if self.record else '关联比赛'))
        viewing = bool(engine.source or self.draft or engine.loading)
        self.home.setVisible(not viewing)
        for widget in (self.video, self.transport, self.timeline, self.open_button,
                       self.open_game_button, self.game_button):
            widget.setVisible(viewing)
        self.play_button.symbol = 'pause' if engine.playing else 'play'
        self.game_button.setEnabled(self.store is not None and not self._hashing and not self._opening_saved)
        for button in (self.play_button, self.back, self.forward, self.mark_button):
            button.setEnabled(engine.ready)
        self.mark_button.setText('标记终点' if self.loop.start is not None else '标记回合')
        self.timeline.setEnabled(engine.ready)
        self.speed.setEnabled(engine.ready)
        rate_index = RATES.index(engine.rate)
        if self.speed.currentIndex() != rate_index:
            # Native queued slots deliver accessibility value notifications
            # outside this Python callback instead of blocking it in setValue.
            QMetaObject.invokeMethod(self.speed, 'setCurrentIndex', Qt.QueuedConnection, Q_ARG(int, rate_index))
        self.play_button.setText('暂停' if engine.playing else '播放')
        name = engine.source.name if engine.source else '篮球录像'
        self.title.setText(self.title.fontMetrics().elidedText(name, Qt.ElideMiddle, self.title.width()))
        self.title.setToolTip(name)
        message = engine.error or self.notice or ('正在打开本地录像…' if engine.loading else '')
        if not message and self._hashing:
            message = '正在核验录像身份，可继续播放…'
        if message:
            self.message.setText(message)
        self.feedback_bar.reveal(bool(message))
        if not self.timeline.isSliderDown():
            value = round(engine.position_us / engine.duration_us * 1000000) if engine.duration_us else 0
            if self.timeline.value() != value:
                QMetaObject.invokeMethod(self.timeline, 'setValue', Qt.QueuedConnection, Q_ARG(int, value))
            self.time.setText(f'{clock(engine.position_us)} / {clock(engine.duration_us)}')

    def preview(self, value):
        self.time.setText(f'{clock(value * self.engine.duration_us // 1000000)} / {clock(self.engine.duration_us)}')

    def scrub(self):
        self.actions.dispatch(Action.SEEK, self.timeline.value() * self.engine.duration_us // 1000000)

    def toggle_keyboard_focus(self):
        if self.draft is None:
            return
        self.show_mode('watch' if self.mode == 'edit' else 'edit')

    def eventFilter(self, watched, event):
        if watched is self.splitter and event.type() == QEvent.Resize:
            if self.drawer.expanded and self.drawer.preferred is None and self.drawer.minimumWidth() != self.drawer.maximumWidth():
                target = min(328, max(248, round(event.size().width() * .265)))
                self.splitter.setSizes([event.size().width() - target - self.splitter.handleWidth(), target])
        if watched is self.title and event.type() == QEvent.Resize:
            name = self.engine.source.name if self.engine.source else '篮球录像'
            self.title.setText(self.title.fontMetrics().elidedText(name, Qt.ElideMiddle, event.size().width()))
        if watched is self.video and event.type() == QEvent.MouseButtonPress and self.mode != 'watch':
            self.show_mode('watch')
        if watched is self.transport and event.type() == QEvent.Resize:
            compact = event.size().width() < 475
            self.back.setVisible(not compact)
            self.forward.setVisible(not compact)
            self.mark_button.icon_only = compact
            self.mark_button.updateGeometry()
        if watched is self.workspace and sys.platform != 'darwin' and not self.isMaximized():
            if event.type() in (QEvent.MouseMove, QEvent.MouseButtonPress):
                x, y = event.position().toPoint().toTuple()
                side = Qt.LeftEdge if x < 5 else Qt.RightEdge if x >= self.width()-5 else Qt.Edge(0)
                end = Qt.TopEdge if y < 5 else Qt.BottomEdge if y >= self.height()-5 else Qt.Edge(0)
                if side and end:
                    cursor = Qt.SizeFDiagCursor if (x < 5) == (y < 5) else Qt.SizeBDiagCursor
                else:
                    cursor = Qt.SizeHorCursor if side else Qt.SizeVerCursor if end else Qt.ArrowCursor
                self.workspace.setCursor(cursor)
                if event.type() == QEvent.MouseButtonPress and event.button() == Qt.LeftButton and (side or end):
                    return self.windowHandle().startSystemResize(side | end)
            elif event.type() == QEvent.Leave:
                self.workspace.unsetCursor()
        if event.type() == QEvent.InputMethod:
            self.composing = bool(event.preeditString())
        if event.type() == QEvent.KeyPress:
            app = QApplication.instance()
            focus = app.focusWidget()
            if not self.isActiveWindow() or app.activeModalWidget() or app.activePopupWidget() or self.composing:
                return False
            code = self.settings.commands.get(portable(event))
            if not code:
                return False
            typing = isinstance(focus, (QLineEdit, QTextEdit, QPlainTextEdit, QAbstractSpinBox))
            if (typing or self.mode == 'edit') and not editor_key(event):
                return False
            if self.mode == 'list' and event.key() in (Qt.Key_Up, Qt.Key_Down, Qt.Key_Enter, Qt.Key_Return):
                return False
            if self.mode == 'list' and code in PLAYBACK and not editor_key(event):
                return False
            if not event.isAutoRepeat() or code in JUMPS:
                self.run_shortcut(code)
            event.accept()
            return True
        return super().eventFilter(watched, event)

    def run_shortcut(self, code):
        if code in PLAYBACK:
            if code == 'MARK' and not self.engine.ready:
                return
            if code == 'CANCEL_START' and self.loop.start is None:
                return
            if code == 'EXIT_LOOP' and self.loop.interval is None:
                return
            self.actions.dispatch(PLAYBACK[code])
        elif code.startswith('RATE_'):
            self.actions.dispatch(Action.SET_RATE, RATES[int(code[5:])])
        elif code == 'RESUME':
            if self.loop.interval is not None:
                self.actions.dispatch(Action.EXIT_LOOP)
                self.engine.set_playing(True)
        elif code == 'EDIT':
            self.toggle_keyboard_focus()
        elif code == 'COLLAPSE':
            if self.mode != 'watch':
                self.show_mode('watch')
        elif code == 'SAVE':
            if self.draft and self.save_button.isEnabled():
                self.save_annotation()
        elif code == 'LIST':
            if self.list_button.isVisible():
                self.list_button.click()
        elif code == 'OPEN':
            self.choose_file()
        elif code == 'GAMES' and self.store:
            self.choose_game()
        elif code == 'LINK' and self.game_button.isVisible() and self.game_button.isEnabled():
            self.associate_game()
        elif code == 'RELINK' and self.selected_round and not self.engine.ready:
            self.relink_video()
        elif code == 'SETTINGS':
            self.show_settings()
        elif code == 'MINIMIZE':
            self.showMinimized()
        elif code == 'MAXIMIZE':
            self.bar.toggle_size()
        elif code == 'CLOSE':
            self.close()

    def closeEvent(self, event):
        if not self.guard_changes():
            event.ignore()
            return
        self.scanner.cancel()
        self.loop.reset()
        QApplication.instance().removeEventFilter(self)
        self.engine.close()
        event.accept()
