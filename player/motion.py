"""Transitions run on Qt's shared animation clock, independently of decoding."""
from PySide6.QtCore import Qt, QRectF, QEasingCurve, QAbstractAnimation, QSignalBlocker
from PySide6.QtGui import QPainter, QPainterPath, QColor
from PySide6.QtMultimedia import QVideoFrame, QVideoSink
from PySide6.QtWidgets import QWidget, QGraphicsOpacityEffect
from .controls import tween, animate


class VideoSurface(QWidget):
    """Composite into the same backing store as the drawer, with no child HWND."""

    def __init__(self):
        super().__init__()
        self.sink = QVideoSink(self)
        self.sink.videoFrameChanged.connect(self.update_frame)
        self.options = QVideoFrame.PaintOptions()
        self.options.aspectRatioMode = Qt.KeepAspectRatio
        self.options.backgroundColor = QColor('#090909')
        self.reveal = tween(self, lambda _: self.update())
        self.waiting = True

    def videoSink(self):
        return self.sink

    def reset(self):
        self.waiting = True
        self.update()

    def update_frame(self, frame):
        if self.waiting and frame.isValid():
            self.waiting = False
            self.reveal.stop()
            self.reveal.setStartValue(0.)
            self.reveal.setEndValue(1.)
            self.reveal.setDuration(240)
            self.reveal.start()
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        bounds = QRectF(self.rect())
        clip = QPainterPath()
        clip.addRoundedRect(bounds, 12, 12)
        painter.setClipPath(clip)
        painter.fillRect(bounds, self.options.backgroundColor)
        frame = self.sink.videoFrame()
        if not self.waiting and frame.isValid():
            painter.setOpacity(self.reveal.currentValue())
            frame.paint(painter, bounds, self.options)
        painter.end()


class Drawer(QWidget):
    """Clip a stable-width page during motion so text and selection stay put."""

    def __init__(self, panel, splitter):
        super().__init__()
        self.panel = panel
        self.panel.setParent(self)
        self.splitter = splitter
        self.preferred = None
        self.page_width = 248
        self.expanded = False
        self.slide = tween(self, self.move_panel)
        self.slide.setEasingCurve(QEasingCurve.InOutCubic)
        self.slide.finished.connect(self.settle)
        self.hide()
        splitter.addWidget(self)
        splitter.splitterMoved.connect(self.remember_width)

    def remember_width(self, *_):
        if self.expanded and self.slide.state() == QAbstractAnimation.Stopped:
            self.page_width = self.preferred = self.width()

    def reveal(self, visible):
        if visible == self.expanded:
            return
        self.expanded = visible
        start = 0 if self.isHidden() else self.width()
        available = self.splitter.width()
        preferred = self.preferred or min(328, round(available * .265))
        end = max(248, min(preferred, available - 324)) if visible else 0
        self.slide.stop()
        self.page_width = end if visible else max(start, self.page_width)
        self.setFixedWidth(start)
        self.show()
        # Setting new endpoints on a running animation can emit stale positions.
        with QSignalBlocker(self.slide):
            self.slide.setCurrentTime(0)
            self.slide.setDuration(max(100, round(290 * abs(end - start) / self.page_width)))
            self.slide.setStartValue(float(start))
            self.slide.setEndValue(float(end))
        self.slide.start()

    def move_panel(self, value):
        width = round(value)
        self.setFixedWidth(width)
        self.splitter.setSizes([self.splitter.width() - self.splitter.handleWidth() - width, width])
        self.panel.setGeometry(0, 0, self.page_width, self.height())

    def resizeEvent(self, event):
        width = self.page_width if self.slide.state() == QAbstractAnimation.Running else self.width()
        self.panel.setGeometry(0, 0, width, self.height())

    def settle(self):
        if not self.expanded:
            self.hide()
        else:
            self.setMinimumWidth(248)
            self.setMaximumWidth(16777215)
            self.splitter.setSizes([self.splitter.width() - self.width() - self.splitter.handleWidth(),
                                    self.width()])
            self.panel.setGeometry(self.rect())


class Notice(QWidget):
    """A compact animated row. Opening and closing reverse in place."""

    def __init__(self):
        super().__init__()
        self.setAttribute(Qt.WA_StyledBackground)
        self.effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.effect)
        self.motion = tween(self, self.step)
        self.motion.finished.connect(self.finish)
        self.expanded = False
        self.hide()

    def reveal(self, visible):
        if self.expanded == visible:
            return
        self.expanded = visible
        self.extent = max(1, self.layout().sizeHint().height())
        if visible:
            self.step(self.motion.currentValue() or 0.)
            self.show()
        animate(self.motion, visible, 200)

    def step(self, value):
        self.setMaximumHeight(round(self.extent * value))
        self.effect.setOpacity(value)

    def finish(self):
        self.setVisible(self.expanded)
        self.setMaximumHeight(16777215)
