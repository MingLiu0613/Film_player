from PySide6.QtCore import Qt, QEvent
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                               QHBoxLayout, QPushButton, QLabel, QSlider,
                               QFileDialog, QLineEdit, QTextEdit, QAbstractSpinBox)
from PySide6.QtMultimediaWidgets import QVideoWidget
from .engine import Engine
from .actions import Actions, Action, key_action


def clock(us):
    seconds = max(0, us // 1000000)
    return f'{seconds // 3600:02}:{seconds // 60 % 60:02}:{seconds % 60:02}'


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('篮球录像')
        self.resize(1100, 740)
        self.setMinimumSize(640, 420)
        self.composing = False
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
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
        layout.addLayout(header)
        self.video = QVideoWidget()
        self.video.setFocusPolicy(Qt.StrongFocus)
        layout.addWidget(self.video, 1)
        self.message = QLabel('选择本地 MP4 或 MKV，开始看球。')
        self.message.setTextFormat(Qt.PlainText)
        self.message.setWordWrap(True)
        self.message.setAccessibleName('播放状态')
        layout.addWidget(self.message)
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
        layout.addLayout(controls)
        self.engine = Engine(self.video.videoSink(), self)
        self.actions = Actions(self.engine)
        self.engine.changed.connect(self.refresh)
        QApplication.instance().installEventFilter(self)
        self.setStyleSheet('''
            QMainWindow, QDialog { background: #151719; color: #f0f1f2; }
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
            QLineEdit { background: #222629; color: #f0f1f2; padding: 8px;
                border: 1px solid #68737a; border-radius: 4px; }
        ''')
        self.refresh()

    def choose_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, '打开本地录像', '', '录像 (*.mp4 *.mkv);;所有文件 (*)')
        if path:
            self.engine.open(path)
            self.video.setFocus()

    def refresh(self):
        engine = self.engine
        self.play_button.setEnabled(engine.ready)
        self.timeline.setEnabled(engine.ready)
        self.play_button.setText('暂停' if engine.playing else '播放')
        name = engine.source.name if engine.source else '篮球录像'
        self.title.setText(self.fontMetrics().elidedText(name, Qt.ElideMiddle, self.title.width()))
        self.title.setToolTip(name)
        message = engine.error or ('正在打开本地录像…' if engine.loading else '')
        if not engine.source and not message:
            message = '选择本地 MP4 或 MKV，开始看球。'
        self.message.setText(message)
        self.message.setVisible(bool(message))
        if not self.timeline.isSliderDown():
            value = round(engine.position_us / engine.duration_us * 1000000) if engine.duration_us else 0
            self.timeline.setValue(value)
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
            if not self.isActiveWindow() or app.activeModalWidget() or self.composing:
                return False
            if isinstance(focus, (QLineEdit, QTextEdit, QAbstractSpinBox)):
                return False
            action = key_action(event.key(), event.modifiers())
            if action is not None:
                if not event.isAutoRepeat():
                    self.actions.dispatch(action)
                event.accept()
                return True
        return super().eventFilter(watched, event)

    def closeEvent(self, event):
        QApplication.instance().removeEventFilter(self)
        self.engine.close()
        event.accept()
