"""Visual tokens for the native Qt interface."""
import sys
from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QComboBox, QDialog, QHBoxLayout, QLabel, QDialogButtonBox
from .controls import Button, tween


class Dialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        if sys.platform != 'darwin':
            self.setWindowFlag(Qt.FramelessWindowHint)
            self.setObjectName('sheet')
        self.fade = tween(self, self.setWindowOpacity)

    def add_header(self, layout):
        if sys.platform == 'darwin':
            return
        row = QHBoxLayout()
        heading = QLabel(self.windowTitle())
        heading.setProperty('section', True)
        row.addWidget(heading, 1)
        close = Button('关闭', 'close', icon_only=True, height=30)
        close.setAutoDefault(False)
        close.setFocusPolicy(Qt.NoFocus)
        close.clicked.connect(self.reject)
        row.addWidget(close)
        if hasattr(layout, 'addRow'):
            layout.addRow(row)
        else:
            layout.addLayout(row)

    def action_buttons(self, label, accept):
        buttons = QDialogButtonBox()
        confirm = Button(label, kind='primary', height=36)
        confirm.setDefault(True)
        cancel = Button('取消', kind='secondary', height=36)
        for button in (confirm, cancel):
            button.setMinimumWidth(78)
        buttons.addButton(confirm, QDialogButtonBox.AcceptRole)
        buttons.addButton(cancel, QDialogButtonBox.RejectRole)
        buttons.accepted.connect(accept)
        buttons.rejected.connect(self.reject)
        return buttons

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and event.position().y() < 54:
            self.windowHandle().startSystemMove()
        else:
            super().mousePressEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        self.setWindowOpacity(.35)
        self.fade.setDuration(160)
        self.fade.setStartValue(.35)
        self.fade.setEndValue(1.)
        self.fade.start()


class ComboBox(QComboBox):
    """Keep native combo behavior, drawing only its small disclosure chevron."""

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor('#595853' if self.isEnabled() else '#afaea9'),
                            1.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        x = 15 if self.layoutDirection() == Qt.RightToLeft else self.width() - 15
        y = self.height() / 2
        painter.drawPolyline(QPolygonF([QPointF(x - 4, y - 2), QPointF(x, y + 2),
                                         QPointF(x + 4, y - 2)]))
        painter.end()



STYLE = """
QWidget { font-family: "Segoe UI", "Microsoft YaHei UI", "PingFang SC", sans-serif; font-size: 14px; color: #272724; }
QMainWindow, QDialog, QWidget#workspace { background: #f8f8f5; }
QDialog#sheet, QWidget#workspace { border: 1px solid #d7d6d0; }
QLabel { background: transparent; }
QLabel#title { font-size: 15px; font-weight: 600; }
QLabel#heading { font-size: 30px; font-weight: 650; }
QLabel[section="true"] { font-size: 16px; font-weight: 600; }
QLabel[secondary="true"], QLabel#tip { color: #706f69; }
QLabel#key { background: #efefeb; border: 1px solid #dfdfda; border-radius: 5px; padding: 2px 7px; color: #53534e; font-size: 12px; }
QLabel#tip { font-size: 13px; }
SettingsTabs::tab { color: #66665f; padding: 10px 18px; background: transparent; border: none; }
SettingsTabs::tab:hover { color: #252523; }
SettingsTabs::tab:selected { color: #252523; font-weight: 600; }
QWidget#jumpCard, QScrollArea#keyList { background: #ffffff; border-radius: 10px; border: 1px solid #e0e0da; }
QScrollArea#keyList { padding: 6px 3px 9px 3px; }
QWidget#keyContent { background: white; }
QLabel#keyHeading { color: #77766e; font-size: 12px; font-weight: 600; padding: 10px 0 4px; }
QLabel#settingsFeedback { color: #ae3b30; font-size: 13px; }
QPushButton#shortcut { background: #f6f6f3; color: #373732; font-size: 13px; padding: 3px 5px; }
QPushButton#shortcut:hover, QPushButton#shortcut:focus { background: #eeeee9; border-color: #95948c; }
QPushButton#shortcut[conflict="true"] { background: #fff1ed; color: #9f392b; border-color: #ce7362; }
QPushButton#shortcut:checked { background: #282826; color: #ffffff; border-color: #282826; }
QWidget#divider { background: #deded8; }
QWidget#reviewPanel { background: #efefea; border-radius: 12px; }
QWidget#loopBar { background: #eeeee9; border-radius: 9px; }
QLabel#loopState { color: #51514d; font-size: 13px; }
QLabel#clock { color: #555550; font-size: 13px; }
QLabel#hint { color: #696960; font-size: 12px; }
QLabel#interval { font-size: 12px; color: #54544e; background: #e4e4dd; border-radius: 7px; padding: 7px 0; }
QLabel#draftStatus { color: #6a695f; font-size: 12px; }
QPlainTextEdit { font-size: 15px; padding: 12px; }
QPushButton, QComboBox { background: #ffffff; border: 1px solid #dfdfd9; border-radius: 8px; padding: 6px 12px; min-height: 18px; }
QPushButton:hover, QComboBox:hover { background: #edede9; }
QPushButton:pressed, QComboBox:on { background: #e4e4de; }
QPushButton:focus, QComboBox:focus { border-color: #807e76; }
QPushButton:default, QPushButton[primary="true"] { background: #242422; color: #ffffff; border-color: #242422; }
QPushButton:default:hover, QPushButton[primary="true"]:hover { background: #41413d; }
QPushButton:disabled, QComboBox:disabled { color: #989893; background: #efefeb; border-color: #e1e1db; }
QComboBox { padding-right: 28px; }
QComboBox::drop-down { width: 22px; border: none; }
QComboBox::down-arrow { image: none; width: 0px; height: 0px; }
QComboBox QAbstractItemView { color: #242422; background: #ffffff; border: 1px solid #deded8;
    selection-background-color: #e9e9e4; selection-color: #242422; padding: 4px; outline: 0; }
QLineEdit, QPlainTextEdit, QListWidget { background: #ffffff; border: 1px solid #deded8;
    border-radius: 9px; padding: 8px; selection-background-color: #d6dfef; selection-color: #242422; }
QLineEdit:focus, QPlainTextEdit:focus, QListWidget:focus { border-color: #87857e; }
QLineEdit:disabled, QPlainTextEdit:disabled { color: #84847f; background: #efefeb; border-color: #e6e6e1; }
QLineEdit:read-only, QPlainTextEdit:read-only { color: #61615a; background: #f6f6f3; }
QListWidget { padding: 4px; outline: 0; }
QSplitter::handle { background: transparent; }
QSplitter::handle:hover { background: #deded8; }
QScrollBar:vertical { width: 8px; background: transparent; margin: 2px; }
QScrollBar:horizontal { height: 8px; background: transparent; margin: 2px; }
QScrollBar::handle { background: #c3c3bd; border-radius: 3px; min-height: 24px; min-width: 24px; }
QScrollBar::handle:hover { background: #888881; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
QToolTip { color: white; background: #30302d; border: none; padding: 6px; }
"""


def form_spacing(layout):
    layout.setContentsMargins(20, 20, 20, 20)
    layout.setHorizontalSpacing(12)
    layout.setVerticalSpacing(12)
