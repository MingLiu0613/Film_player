"""Presentation-only tokens for the native Qt interface."""
from PySide6.QtCore import Qt, QPointF, QSize
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QComboBox, QPushButton, QStyle, QStyleOptionButton, QStylePainter


class ElidedButton(QPushButton):
    """Present a changing label within the four-character operation footprint."""

    def setToolTip(self, text):
        self._purpose_tip = text
        super().setToolTip(f'{self.text()}\n{text}')

    def setText(self, text):
        super().setText(text)
        if hasattr(self, '_purpose_tip'):
            super().setToolTip(f'{text}\n{self._purpose_tip}')

    def sizeHint(self):
        return QSize(self.fontMetrics().horizontalAdvance('关联比赛') + 18,
                     super().sizeHint().height())

    def minimumSizeHint(self):
        return self.sizeHint()

    def paintEvent(self, event):
        option = QStyleOptionButton()
        self.initStyleOption(option)
        option.text = self.fontMetrics().elidedText(self.text(), Qt.ElideRight, self.width() - 18)
        painter = QStylePainter(self)
        painter.drawControl(QStyle.CE_PushButton, option)


class ComboBox(QComboBox):
    """Keep native combo behavior, drawing only its small disclosure chevron."""

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor('#ACB5BB' if self.isEnabled() else '#657179'),
                            1.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        x = 15 if self.layoutDirection() == Qt.RightToLeft else self.width() - 15
        y = self.height() / 2
        painter.drawPolyline(QPolygonF([QPointF(x - 4, y - 2), QPointF(x, y + 2),
                                         QPointF(x + 4, y - 2)]))
        painter.end()


STYLE = '''
QMainWindow, QDialog, QWidget#workspace { background: #141719; color: #F0F3F4; }
QWidget { font-size: 14px; }
QLabel { color: #F0F3F4; background: transparent; }
QLabel#title { font-size: 18px; font-weight: 600; }
QLabel[section="true"] { font-size: 15px; font-weight: 600; }
QLabel[secondary="true"] { color: #ACB5BB; font-size: 13px; }
QWidget#reviewPanel { background: #1A1F22; }
QPushButton, QComboBox { color: #F0F3F4; background: #252C30;
    border: 1px solid #657179; border-radius: 6px; padding: 7px 12px; min-height: 18px; }
QPushButton[compact="true"] { padding-left: 8px; padding-right: 8px; }
QPushButton:hover, QComboBox:hover { background: #30393E; }
QPushButton:pressed, QComboBox:on { background: #38454B; }
QPushButton:focus, QComboBox:focus { border-color: #A9D5C0; }
QPushButton[primary="true"] { background: #A9D5C0; color: #141719; border-color: #A9D5C0; }
QPushButton[primary="true"]:hover { background: #BCE2D0; }
QPushButton[primary="true"]:pressed { background: #8CBCA5; }
QPushButton[primary="true"]:focus { border-color: #F0F3F4; }
QPushButton:disabled, QComboBox:disabled { color: #8E999F; background: #1A1F22; border-color: #353E44; }
QComboBox { padding-right: 28px; }
QComboBox::drop-down { width: 22px; border: none; }
QComboBox::down-arrow { image: none; width: 0px; height: 0px; }
QComboBox QAbstractItemView { color: #F0F3F4; background: #21272B;
    border: 1px solid #657179; selection-background-color: #263E33;
    selection-color: #F0F3F4; padding: 4px; outline: 0; }
QLineEdit, QPlainTextEdit, QListWidget { color: #F0F3F4; background: #21272B;
    border: 1px solid #657179; border-radius: 6px; padding: 8px;
    selection-background-color: #263E33; selection-color: #F0F3F4; }
QLineEdit:focus, QPlainTextEdit:focus, QListWidget:focus { border-color: #A9D5C0; }
QLineEdit:disabled, QPlainTextEdit:disabled { color: #8E999F; background: #1A1F22; border-color: #353E44; }
QLineEdit:read-only, QPlainTextEdit:read-only { color: #ACB5BB; background: #1A1F22; }
QListWidget::item { padding: 7px 4px; border-radius: 4px; }
QListWidget::item:hover { background: #30393E; }
QListWidget::item:selected { background: #263E33; color: #F0F3F4; }
QListWidget::item:focus { border: 1px solid #A9D5C0; }
QSlider { min-height: 22px; }
QSlider::groove:horizontal { height: 4px; background: #353E44; border-radius: 2px; }
QSlider::sub-page:horizontal { background: #A9D5C0; border-radius: 2px; }
QSlider::handle:horizontal { width: 14px; margin: -5px 0; border-radius: 7px; background: #A9D5C0; }
QSlider::handle:horizontal:hover { background: #F0F3F4; }
QSlider::handle:horizontal:focus { border: 1px solid #F0F3F4; }
QSlider::sub-page:horizontal:disabled, QSlider::handle:horizontal:disabled { background: #657179; }
QSplitter::handle { background: #353E44; }
QSplitter::handle:hover { background: #657179; }
QScrollBar:vertical { width: 10px; background: #1A1F22; margin: 2px; }
QScrollBar:horizontal { height: 10px; background: #1A1F22; margin: 2px; }
QScrollBar::handle { background: #657179; border-radius: 3px; min-height: 24px; min-width: 24px; }
QScrollBar::handle:hover { background: #ACB5BB; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
QToolTip { color: #F0F3F4; background: #252C30; border: 1px solid #657179; padding: 6px; }
'''


def form_spacing(layout):
    layout.setContentsMargins(20, 20, 20, 20)
    layout.setHorizontalSpacing(12)
    layout.setVerticalSpacing(12)
