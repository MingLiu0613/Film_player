"""Small vector controls shared by the title bar and transport."""
from functools import lru_cache

from PySide6.QtCore import Qt, QRectF, QSize, QEasingCurve, QVariantAnimation
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QPushButton, QSlider, QStyle

PATHS = {
    'ball': '<circle cx="12" cy="12" r="10"/><path d="M5 5l14 14M5 19L19 5M2 11Q12 11 13 2M11 22Q12 13 22 13"/>',
    'folder': '<path d="M3 18V6a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v1M3 18l2-7h17l-2 8a1 1 0 0 1-1 1H5a2 2 0 0 1-2-2Z"/>',
    'library': '<path d="M4 4v16M9 4v16M14 5l5-1 3 15-5 1z"/>',
    'link': '<path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7L12 5M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7L12 19"/>',
    'settings': '<path d="M3 7h3m5 0h10M3 17h10m5 0h3"/><circle cx="8.5" cy="7" r="2.5"/><circle cx="15.5" cy="17" r="2.5"/>',
    'minimize': '<path d="M5 12h14"/>',
    'maximize': '<rect x="5" y="5" width="14" height="14" rx="2"/>',
    'restore': '<rect x="4" y="8" width="12" height="12" rx="2"/><path d="M8 5a2 2 0 0 1 2-1h8a2 2 0 0 1 2 2v8a2 2 0 0 1-1 2"/>',
    'close': '<path d="m5 5 14 14M5 19 19 5"/>',
    'play': '<path fill="currentColor" d="M7 4Q7 3 8 3.6L21 12 8 20.4Q7 21 7 20Z"/>',
    'pause': '<path stroke-width="4" d="M8 5v14m8-14v14"/>',
    'back': '<path d="m12 6-8 6 8 6m8-12-8 6 8 6"/>',
    'forward': '<path d="m4 6 8 6-8 6m8-12 8 6-8 6"/>',
    'mark': '<path d="M6 21V5q0-2 2-2h8q2 0 2 2v16l-6-4z"/>',
    'list': '<path d="M9 6h12M9 12h12M9 18h12M3 6h1m-1 6h1m-1 6h1"/>',
    'edit': '<path d="M14 5H6a2 2 0 0 0-2 2v11a2 2 0 0 0 2 2h11a2 2 0 0 0 2-2v-7M10 14l1-4 8-8 3 3-8 8z"/>',
    'panel': '<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M15 4v16m-8-11 3 3-3 3"/>',
    'check': '<path d="m4 12 5 5L20 6"/>',
}


@lru_cache(maxsize=128)
def glyph(name, color, size, ratio):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
           f'fill="none" stroke="{color}" stroke-width="1.75" stroke-linecap="round" '
           f'stroke-linejoin="round">{PATHS[name]}</svg>').replace('currentColor', color)
    pixels = round(size * ratio)
    image = QPixmap(pixels, pixels)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    image.setDevicePixelRatio(ratio)
    return image


def app_icon():
    icon = QIcon()
    for size in (16, 32, 48, 64):
        icon.addPixmap(glyph('ball', '#242422', size, 1))
    return icon


def tween(parent, callback):
    animation = QVariantAnimation(parent)
    animation.setEasingCurve(QEasingCurve.OutCubic)
    animation.valueChanged.connect(callback)
    return animation


def animate(animation, target, ms):
    start = animation.currentValue() or 0.
    animation.stop()
    animation.setDuration(ms)
    animation.setStartValue(start)
    animation.setEndValue(float(target))
    animation.start()


class Button(QPushButton):
    """Keep Qt's activation, focus and accessibility. Animate paint only."""

    def __init__(self, text, symbol='', kind='ghost', *, icon_only=False, height=34):
        super().__init__(text)
        self.symbol, self.kind, self.icon_only = symbol, kind, icon_only
        self.icon_size = 18
        self.setFixedHeight(height)
        self.setCursor(Qt.PointingHandCursor)
        self.hover = tween(self, lambda _: self.update())
        self.press = tween(self, lambda _: self.update())
        self.change = tween(self, lambda _: self.update())
        self.pressed.connect(lambda: animate(self.press, 1, 75))
        self.released.connect(lambda: animate(self.press, 0, 150))
        if icon_only:
            self.setFixedWidth(height)
            self.setToolTip(text)

    def setText(self, label):
        if label == self.text():
            return
        super().setText(label)
        if self.isVisible():
            self.change.stop()
            self.change.setDuration(160)
            self.change.setStartValue(.0)
            self.change.setEndValue(1.)
            self.change.start()

    def sizeHint(self):
        width = self.fontMetrics().horizontalAdvance(self.text()) + (26 if self.symbol else 0)
        return QSize(self.height() if self.icon_only else width + 26, self.height())

    def minimumSizeHint(self):
        return self.sizeHint()

    def focusInEvent(self, event):
        self._tab_focus = event.reason() in (Qt.TabFocusReason, Qt.BacktabFocusReason)
        super().focusInEvent(event)

    def enterEvent(self, event):
        animate(self.hover, 1, 140)
        super().enterEvent(event)

    def leaveEvent(self, event):
        animate(self.hover, 0, 170)
        super().leaveEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        hover = self.hover.currentValue() or 0.
        press = self.press.currentValue() or 0.
        primary = self.kind == 'primary'
        secondary = self.kind == 'secondary'
        close = self.symbol == 'close'
        if not self.isEnabled():
            p.setOpacity(.4)
            hover = press = 0
        w, h = self.width(), self.height()
        p.translate(w / 2, h / 2)
        scale = 1 - .045 * press
        p.scale(scale, scale)
        p.translate(-w / 2, -h / 2)
        rect = QRectF(.5, .5, w - 1, h - 1)
        radius = h / 2 if primary and self.icon_only else min(11, h / 4)
        p.setPen(QPen(QColor('#deddd8'), 1) if secondary else Qt.NoPen)
        p.setBrush(QColor('#242422' if primary else '#ffffff') if primary or secondary else Qt.NoBrush)
        p.drawRoundedRect(rect, radius, radius)
        tint = QColor('#dc3c42' if close else '#ffffff' if primary else '#302f28')
        tint.setAlphaF(min(1., hover * (1 if close else .15 if primary else .075) + press * .08))
        p.setPen(Qt.NoPen)
        p.setBrush(tint)
        p.drawRoundedRect(rect, radius, radius)
        if self.hasFocus() and self.focusPolicy() != Qt.NoFocus and getattr(self, '_tab_focus', False):
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor('#928772'), 2))
            p.drawRoundedRect(rect, radius, radius)
        ink = '#ffffff' if primary or (close and hover > .55) else '#343431'
        if self.change.state() == QVariantAnimation.Running:
            progress = self.change.currentValue()
            p.setOpacity(p.opacity() * (.25 + progress * .75))
            p.translate(0, (1 - progress) * 3)
        label = '' if self.icon_only else self.text()
        gap = 8 if label and self.symbol else 0
        space = self.icon_size + gap if self.symbol else 0
        label = self.fontMetrics().elidedText(label, Qt.ElideRight, max(0, w - space - 16))
        left = (w - space - self.fontMetrics().horizontalAdvance(label)) / 2
        if self.symbol:
            img = glyph(self.symbol, ink, self.icon_size, self.devicePixelRatioF())
            p.drawPixmap(round(left), round((h - self.icon_size) / 2), img)
        if label:
            p.setPen(QColor(ink))
            p.drawText(QRectF(space, 0, w - space, h), Qt.AlignCenter, label)
        p.end()


class Timeline(QSlider):
    """Absolute click and drag seeking, with a wider target than the track."""

    def __init__(self):
        super().__init__(Qt.Horizontal)
        self.setCursor(Qt.PointingHandCursor)
        self.hover = tween(self, lambda _: self.update())
        self.setFixedHeight(22)

    def enterEvent(self, event):
        animate(self.hover, 1, 160)
        super().enterEvent(event)

    def leaveEvent(self, event):
        animate(self.hover, 0, 180)
        super().leaveEvent(event)

    def move_to(self, event):
        pos = round(event.position().x()) - 7
        self.setSliderPosition(QStyle.sliderValueFromPosition(
            self.minimum(), self.maximum(), pos, self.width() - 14))

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.setSliderDown(True)
            self.move_to(event)

    def mouseMoveEvent(self, event):
        if self.isSliderDown():
            self.move_to(event)

    def mouseReleaseEvent(self, event):
        if self.isSliderDown() and event.button() == Qt.LeftButton:
            self.move_to(event)
            self.setSliderDown(False)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        hover = 1 if self.isSliderDown() or self.hasFocus() else self.hover.currentValue() or 0.
        y = self.height() / 2
        x = 7 + (self.width() - 14) * self.sliderPosition() / self.maximum()
        r = 1.8 + hover
        p.setBrush(QColor('#deded8'))
        p.drawRoundedRect(QRectF(0, y-r, self.width(), 2*r), r, r)
        p.setBrush(QColor('#292926' if self.isEnabled() else '#aeaea7'))
        p.drawRoundedRect(QRectF(0, y-r, x, 2*r), r, r)
        r = 4.5 + 2.5 * hover
        p.drawEllipse(QRectF(x-r, y-r, 2*r, 2*r))
        p.end()
