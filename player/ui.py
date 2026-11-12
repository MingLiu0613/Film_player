from PySide6.QtCore import Qt, QEvent, QMetaObject, Q_ARG
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                               QHBoxLayout, QPushButton, QLabel, QSlider,
                               QFileDialog, QLineEdit, QTextEdit, QAbstractSpinBox,
                               QDialog, QFormLayout, QDialogButtonBox, QComboBox,
                               QSplitter, QPlainTextEdit)
from PySide6.QtMultimediaWidgets import QVideoWidget
from .engine import Engine
from .actions import Actions, Action, key_action, RATES
from .settings import Settings
from .library import Store, LibraryError
from .identity import Scanner
from .game_dialog import GameDialog
from .loop import Loop
from .review import ReviewMixin


def clock(us):
    seconds = max(0, us // 1000000)
    return f'{seconds // 3600:02}:{seconds // 60 % 60:02}:{seconds % 60:02}'


class JumpDialog(QDialog):
    def __init__(self, settings, parent):
        super().__init__(parent)
        self.settings = settings
        self.setWindowTitle('跳转设置')
        self.setMinimumWidth(360)
        layout = QFormLayout(self)
        self.small = QLineEdit(str(settings.small_seconds))
        self.large = QLineEdit(str(settings.large_seconds))
        self.small.setAccessibleName('小跳秒数')
        self.large.setAccessibleName('大跳秒数')
        layout.addRow('小跳（秒）', self.small)
        layout.addRow('大跳（秒）', self.large)
        help_text = QLabel('← / → 小跳　Shift + ← / → 大跳')
        layout.addRow(help_text)
        self.feedback = QLabel(settings.warning)
        self.feedback.setWordWrap(True)
        layout.addRow(self.feedback)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText('保存')
        buttons.button(QDialogButtonBox.Cancel).setText('取消')
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def save(self):
        errors = self.settings.update(self.small.text(), self.large.text())
        self.small.setText(str(self.settings.small_seconds))
        self.large.setText(str(self.settings.large_seconds))
        self.feedback.setText('\n'.join(errors))
        if not errors:
            self.accept()


class Window(ReviewMixin, QMainWindow):
    def __init__(self, settings=None, store=None):
        super().__init__()
        self.setWindowTitle('篮球录像')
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
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        self.splitter = QSplitter(Qt.Horizontal)
        outer.addWidget(self.splitter)
        content = QWidget()
        self.splitter.addWidget(content)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)
        header = QHBoxLayout()
        self.title = QLabel('篮球录像')
        self.title.setTextFormat(Qt.PlainText)
        self.title.setMinimumWidth(0)
        self.title.setSizePolicy(self.title.sizePolicy().Policy.Ignored,
                                 self.title.sizePolicy().Policy.Preferred)
        header.addWidget(self.title, 1)
        self.open_button = QPushButton('打开录像')
        self.open_button.clicked.connect(self.choose_file)
        header.addWidget(self.open_button)
        self.game_button = QPushButton('关联比赛')
        self.game_button.setToolTip('补填比赛信息或修改当前录像的比赛关联')
        self.game_button.clicked.connect(self.associate_game)
        self.game_button.setEnabled(self.store is not None)
        header.addWidget(self.game_button)
        self.open_game_button = QPushButton('打开比赛')
        self.open_game_button.clicked.connect(self.choose_game)
        self.open_game_button.setEnabled(self.store is not None)
        header.addWidget(self.open_game_button)
        self.settings_button = QPushButton('跳转设置')
        self.settings_button.clicked.connect(self.show_settings)
        header.addWidget(self.settings_button)
        layout.addLayout(header)
        self.video = QVideoWidget()
        self.video.setFocusPolicy(Qt.StrongFocus)
        self.video.setToolTip('M 标记起点 / 终点；空格播放 / 暂停')
        layout.addWidget(self.video, 1)
        self.message = QLabel('选择本地 MP4 或 MKV，开始看球。')
        self.message.setTextFormat(Qt.PlainText)
        self.message.setWordWrap(True)
        self.message.setAccessibleName('播放状态')
        layout.addWidget(self.message)
        self.loop_bar = QWidget()
        loop_row = QHBoxLayout(self.loop_bar)
        loop_row.setContentsMargins(0, 0, 0, 0)
        self.loop_status = QLabel()
        loop_row.addWidget(self.loop_status, 1)
        self.cancel_mark = QPushButton('取消起点')
        self.cancel_mark.clicked.connect(lambda: self.actions.dispatch(Action.CANCEL_START))
        self.exit_loop = QPushButton('关闭循环')
        self.exit_loop.clicked.connect(lambda: self.actions.dispatch(Action.EXIT_LOOP))
        loop_row.addWidget(self.cancel_mark)
        loop_row.addWidget(self.exit_loop)
        layout.addWidget(self.loop_bar)
        controls = QHBoxLayout()
        self.play_button = QPushButton('播放')
        self.play_button.setToolTip('空格：播放 / 暂停')
        self.play_button.clicked.connect(lambda: self.actions.dispatch(Action.TOGGLE))
        controls.addWidget(self.play_button)
        self.timeline = QSlider(Qt.Horizontal)
        self.timeline.setAccessibleName('录像进度')
        self.timeline.setRange(0, 1000000)
        self.timeline.sliderMoved.connect(self.preview)
        self.timeline.sliderReleased.connect(self.scrub)
        controls.addWidget(self.timeline, 1)
        self.time = QLabel('00:00:00 / 00:00:00')
        self.time.setAccessibleName('当前时间和总时长')
        controls.addWidget(self.time)
        self.speed = QComboBox()
        self.speed.setAccessibleName('播放速度')
        self.speed.setToolTip('[ 降一档　] 升一档')
        for rate in RATES:
            self.speed.addItem(f'{rate:g}×', rate)
        self.speed.setCurrentIndex(3)
        self.speed.activated.connect(
            lambda _: self.actions.dispatch(Action.SET_RATE, self.speed.currentData()))
        controls.addWidget(self.speed)
        layout.addLayout(controls)
        self.engine = Engine(self.video.videoSink(), self)
        self.loop = Loop(self.engine, self)
        self.loop.changed.connect(self.refresh)
        self.setup_review()
        self.actions = Actions(self.engine, self.settings, self.loop, self.before_action)
        self.engine.changed.connect(self.refresh)
        QApplication.instance().installEventFilter(self)
        self.setStyleSheet('''
            QMainWindow, QDialog, QSplitter > QWidget { background: #151719; color: #f0f1f2; }
            QWidget { font-size: 14px; }
            QLabel { color: #d9dddf; }
            QPushButton, QComboBox { background: #292d30; color: #f0f1f2;
                border: 1px solid #4a5055; border-radius: 5px; padding: 9px 14px; }
            QPushButton:hover { background: #383f43; }
            QPushButton:focus, QComboBox:focus { border: 2px solid #b1d6c3; }
            QPushButton:disabled { color: #8c9499; border-color: #33383c; }
            QSlider::groove:horizontal { height: 5px; background: #444b50; }
            QSlider::sub-page:horizontal { background: #b1d6c3; }
            QSlider::handle:horizontal { width: 16px; margin: -6px 0;
                border-radius: 8px; background: #e0f2e7; }
            QListWidget { background: #222629; color: #f0f1f2; border: 1px solid #68737a; }
            QListWidget::item { padding: 8px; }
            QListWidget::item:selected { background: #b1d6c3; color: #151719; }
            QLineEdit, QPlainTextEdit { background: #222629; color: #f0f1f2; padding: 8px;
                border: 1px solid #68737a; border-radius: 4px; }
        ''')
        self.refresh()

    def choose_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, '打开本地录像', '', '录像 (*.mp4 *.mkv);;所有文件 (*)')
        if path:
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
        JumpDialog(self.settings, self).exec()
        self.video.setFocus()

    def refresh(self):
        engine = self.engine
        self.update_review()
        self.loop_bar.setVisible(bool(self.loop.message or self.loop.interval or self.loop.start is not None))
        self.loop_status.setText(self.loop.message)
        self.cancel_mark.setVisible(self.loop.start is not None)
        self.exit_loop.setVisible(self.loop.interval is not None)
        if self._link_requested and not self._hashing and engine.ready:
            self._hashing = True
            self.scanner.start(engine.source.path)
        self.game_button.setText(self.record.data['name'][:18] if self.record else '关联比赛')
        self.game_button.setEnabled(self.store is not None and not self._hashing and not self._opening_saved)
        self.play_button.setEnabled(engine.ready)
        self.timeline.setEnabled(engine.ready)
        self.speed.setEnabled(engine.ready)
        rate_index = RATES.index(engine.rate)
        if self.speed.currentIndex() != rate_index:
            # Native queued slots deliver accessibility value notifications
            # outside this Python callback instead of blocking it in setValue.
            QMetaObject.invokeMethod(self.speed, 'setCurrentIndex', Qt.QueuedConnection, Q_ARG(int, rate_index))
        self.play_button.setText('暂停' if engine.playing else '播放')
        name = engine.source.name if engine.source else '篮球录像'
        self.title.setText(self.fontMetrics().elidedText(name, Qt.ElideMiddle, self.title.width()))
        self.title.setToolTip(name)
        message = engine.error or self.notice or ('正在打开本地录像…' if engine.loading else '')
        if not message and self._hashing:
            message = '正在核验录像身份，可继续播放…'
        if not engine.source and not message:
            message = '选择本地 MP4 或 MKV，开始看球。'
        self.message.setText(message)
        self.message.setVisible(bool(message))
        if not self.timeline.isSliderDown():
            value = round(engine.position_us / engine.duration_us * 1000000) if engine.duration_us else 0
            if self.timeline.value() != value:
                QMetaObject.invokeMethod(self.timeline, 'setValue', Qt.QueuedConnection, Q_ARG(int, value))
            self.time.setText(f'{clock(engine.position_us)} / {clock(engine.duration_us)}')

    def preview(self, value):
        self.time.setText(f'{clock(value * self.engine.duration_us // 1000000)} / {clock(self.engine.duration_us)}')

    def scrub(self):
        self.actions.dispatch(Action.SEEK, self.timeline.value() * self.engine.duration_us // 1000000)

    def eventFilter(self, watched, event):
        if event.type() == QEvent.InputMethod:
            self.composing = bool(event.preeditString())
        if event.type() == QEvent.KeyPress:
            app = QApplication.instance()
            focus = app.focusWidget()
            if not self.isActiveWindow() or app.activeModalWidget() or app.activePopupWidget() or self.composing:
                return False
            if isinstance(focus, (QLineEdit, QTextEdit, QPlainTextEdit, QAbstractSpinBox)):
                return False
            action = key_action(event.key(), event.modifiers())
            if action is not None:
                if not event.isAutoRepeat() or action in (Action.SMALL_BACK, Action.SMALL_FORWARD,
                                                          Action.LARGE_BACK, Action.LARGE_FORWARD):
                    self.actions.dispatch(action)
                event.accept()
                return True
        return super().eventFilter(watched, event)

    def closeEvent(self, event):
        if not self.guard_changes():
            event.ignore()
            return
        self.scanner.cancel()
        self.loop.reset()
        QApplication.instance().removeEventFilter(self)
        self.engine.close()
        event.accept()
