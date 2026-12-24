"""The landing view and app-specific window chrome."""
import sys
from PySide6.QtCore import Qt, QRectF, QEvent
from PySide6.QtGui import QPainter
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QLabel, QGraphicsOpacityEffect
from .controls import Button, glyph, tween

# A small court diagram with a dotted shot path, drawn at device resolution.
COURT = b'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 280 132">
<g stroke-linecap="round" stroke-linejoin="round" fill="none">
 <g stroke="#dfdcd5" stroke-width="1.5">
  <path d="M14 110H266M39 117h57m120 0h23"/>
  <path d="M46 110V95a94 68 0 0 1 188 0v15"/>
  <path d="M108 110V86a32 17 0 1 1 64 0v24M108 86h64"/>
  <path d="M108 86a32 17 0 0 0 64 0" stroke-dasharray="4 5"/>
 </g>
 <path d="M36 75Q83 1 141 48T245 71" stroke="#8c887f" stroke-width="1.8" stroke-dasharray="2 6"/>
 <ellipse fill="#e6e2da" cx="140" cy="111" rx="25" ry="3"/>
 <g transform="rotate(-26 140 49)" stroke="#322c26" stroke-width="2.8">
  <circle cx="140" cy="49" r="31" fill="#f3a36f"/>
  <path d="M109 49h62M140 18v62M117 28C135 38 135 60 117 70M163 28C145 38 145 60 163 70"/>
 </g>
 <path d="M73 23v10m-5-5h10M202 41v12m-6-6h12" stroke="#49473f" stroke-width="2"/>
 <circle cx="36" cy="75" r="3.5" fill="#393833"/>
 <path d="m241 66 9 9m-9 0 9-9" stroke="#393833" stroke-width="2"/>
</g></svg>'''


class Court(QWidget):
    def __init__(self):
        super().__init__()
        self.svg = QSvgRenderer(COURT, self)
        self.setFixedHeight(132)

    def paintEvent(self, event):
        painter = QPainter(self)
        self.svg.render(painter, QRectF((self.width()-280)/2, 0, 280, 132))
        painter.end()


class Home(QWidget):
    def __init__(self, window):
        super().__init__()
        column = QVBoxLayout(self)
        column.setContentsMargins(8, 0, 8, 24)
        column.setSpacing(0)
        column.addStretch()
        self.court = Court()
        column.addWidget(self.court)
        column.addSpacing(16)
        self.heading = QLabel('开始复盘')
        self.heading.setObjectName('heading')
        column.addWidget(self.heading, 0, Qt.AlignCenter)
        column.addSpacing(10)
        self.hint = QLabel('将 MP4 或 MKV 录像拖到这里')
        self.hint.setProperty('secondary', True)
        column.addWidget(self.hint, 0, Qt.AlignCenter)
        column.addSpacing(26)
        buttons = QHBoxLayout()
        buttons.setSpacing(12)
        buttons.addStretch()
        self.open = Button('打开录像', 'folder', 'primary', height=44)
        self.games = Button('打开比赛', 'library', 'secondary', height=44)
        self.open.clicked.connect(window.choose_file)
        self.games.clicked.connect(window.choose_game)
        self.games.setEnabled(window.store is not None)
        for button in (self.open, self.games):
            button.setFixedWidth(136)
            buttons.addWidget(button)
        buttons.addStretch()
        column.addLayout(buttons)
        column.addStretch()
        self.tips = QWidget()
        keys = QHBoxLayout(self.tips)
        keys.setContentsMargins(0, 0, 0, 0)
        keys.setSpacing(7)
        self.caps = []
        for action in ('播放 / 暂停', '快退 / 快进', '标记回合'):
            cap = QLabel()
            cap.setTextFormat(Qt.PlainText)
            self.caps.append(cap)
            cap.setObjectName('key')
            keys.addWidget(cap)
            text = QLabel(action)
            text.setObjectName('tip')
            keys.addWidget(text)
            keys.addSpacing(16)
        column.addWidget(self.tips, 0, Qt.AlignCenter)

        self.effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.effect)
        self.fade = tween(self, self.effect.setOpacity)
        self.fade.setDuration(280)
        self.fade.setStartValue(0.)
        self.fade.setEndValue(1.)

    def refresh_keys(self, labels):
        jump = '  '.join(labels[code] or '—' for code in ('SMALL_BACK', 'SMALL_FORWARD'))
        for cap, key in zip(self.caps, (labels['TOGGLE'], jump, labels['MARK'])):
            cap.setText(key or '未设置')
        self.refresh_tips()

    def refresh_tips(self):
        self.tips.setVisible(self.height() > 405 and self.width() > self.tips.sizeHint().width() + 16)

    def showEvent(self, event):
        self.fade.start()
        super().showEvent(event)

    def resizeEvent(self, event):
        self.refresh_tips()
        self.court.setVisible(self.height() >= 320)
        super().resizeEvent(event)


class TitleBar(QWidget):
    def __init__(self, window):
        super().__init__()
        self.setFixedHeight(50)
        self.row = row = QHBoxLayout(self)
        row.setSpacing(4)
        row.setContentsMargins(14, 0, 6, 0)
        logo = QLabel()
        logo.setPixmap(glyph('ball', '#272725', 24, window.devicePixelRatioF()))
        row.addWidget(logo)
        row.addSpacing(4)
        row.addWidget(window.title, 1)
        for button in (window.open_button, window.game_button, window.open_game_button, window.settings_button):
            row.addWidget(button)
        if sys.platform == 'darwin':
            return
        line = QWidget()
        line.setObjectName('divider')
        line.setFixedSize(1, 16)
        row.addSpacing(6)
        row.addWidget(line)
        row.addSpacing(6)
        self.minimize = Button('最小化', 'minimize', icon_only=True)
        self.maximize = Button('最大化', 'maximize', icon_only=True)
        self.close_button = Button('关闭', 'close', icon_only=True)
        for button in (self.minimize, self.maximize, self.close_button):
            row.addWidget(button)
            button.setFocusPolicy(Qt.NoFocus)
        self.minimize.clicked.connect(window.showMinimized)
        self.maximize.clicked.connect(self.toggle_size)
        self.close_button.clicked.connect(window.close)
        window.installEventFilter(self)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.WindowStateChange:
            full = obj.isMaximized()
            self.maximize.symbol = 'restore' if full else 'maximize'
            self.maximize.setText('还原' if full else '最大化')
            self.maximize.setToolTip(obj.settings.hint('MAXIMIZE', self.maximize.text()))
            self.maximize.update()
        return False

    def toggle_size(self):
        w = self.window()
        w.showNormal() if w.isMaximized() else w.showMaximized()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.window().windowHandle().startSystemMove()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.toggle_size()
