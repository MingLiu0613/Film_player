"""Playback preferences. Changes are staged until Save."""
from collections import Counter

from PySide6.QtCore import Qt, QEvent, Signal, QRectF
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QScrollArea, QTabBar, QStackedWidget)
from .controls import Button, animate, tween
from .shortcuts import GROUPS, DEFAULTS, display, portable, validate, works_in_editor
from .theme import Dialog


class KeyButton(QPushButton):
    """Capture one chord exactly as the window receives it, including the keypad."""
    recorded = Signal(str)

    def __init__(self, label):
        super().__init__()
        self.setObjectName('shortcut')
        self.setAccessibleName(label + '快捷键')
        self.setCheckable(True)
        self.setAutoDefault(False)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(180, 32)
        self.setFocusPolicy(Qt.StrongFocus)
        self.clicked.connect(lambda: self.setFocus(Qt.MouseFocusReason))
        self.toggled.connect(self.render_key)
        self.key = ''

    def render_key(self):
        self.setText('请按下新键…' if self.isChecked() else (display(self.key) or '点击设置').replace('&', '&&'))
        self.setToolTip(display(self.key) or '点击后按下快捷键')

    def focusOutEvent(self, event):
        self.setChecked(False)
        super().focusOutEvent(event)

    def event(self, event):
        if event.type() == QEvent.ShortcutOverride and self.isChecked():
            event.accept()
            return True
        if event.type() == QEvent.KeyPress:
            if self.isChecked():
                key = portable(event)
                if key and not event.isAutoRepeat():
                    self.setChecked(False)
                    self.recorded.emit(key)
                return True
            if event.isAutoRepeat():
                return True
            if event.key() in (Qt.Key_Return, Qt.Key_Enter):
                self.setChecked(True)
                return True
        return super().event(event)


class SettingsTabs(QTabBar):
    """Slide the selection behind the labels, leaving both pages out of the animation."""

    def __init__(self):
        super().__init__()
        self.addTab('跳转时间')
        self.addTab('快捷键')
        self.setDrawBase(False)
        self.setExpanding(True)
        self.setCursor(Qt.PointingHandCursor)
        self.slide = tween(self, lambda _: self.update())
        self.currentChanged.connect(lambda index: animate(self.slide, index, 165))

    def paintEvent(self, event):
        progress = self.slide.currentValue() or 0.
        first, last = self.tabRect(0), self.tabRect(1)
        thumb = QRectF(first)
        thumb.translate((last.x() - first.x()) * progress, 0)
        thumb.setWidth(first.width() + (last.width() - first.width()) * progress)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor('#ebebe6'))
        painter.drawRoundedRect(QRectF(self.rect()), 10, 10)
        painter.setBrush(QColor('#ffffff'))
        painter.drawRoundedRect(thumb.adjusted(3, 3, -3, -3), 8, 8)
        painter.end()
        super().paintEvent(event)


class JumpDialog(Dialog):
    INSTRUCTIONS = '点击键位后按下新键或组合键，点击 × 清除。写分析时文字输入优先。'

    def __init__(self, settings, parent):
        super().__init__(parent)
        self.settings = settings
        self.keys = settings.shortcuts.copy()
        self.fields = {}
        self.setWindowTitle('设置')
        # Only the contents switch. Neither page participates in sizing the window.
        screen = self.screen().availableGeometry()
        self.setFixedSize(526, min(510, screen.height() - 40))
        self.messages = [settings.warning, '']
        outer = QVBoxLayout(self)
        outer.setContentsMargins(22, 14, 22, 18)
        outer.setSpacing(13)
        self.add_header(outer)
        self.tabs = SettingsTabs()
        outer.addWidget(self.tabs)
        self.pages = QStackedWidget()
        self.jump = QWidget()
        form = QVBoxLayout(self.jump)
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(12)
        self.jump_hints = {}
        for prefix, name in [('SMALL', '小跳'), ('LARGE', '大跳')]:
            card = QWidget()
            card.setObjectName('jumpCard')
            block = QVBoxLayout(card)
            block.setContentsMargins(18, 12, 18, 12)
            block.setSpacing(8)
            row = QHBoxLayout()
            label = QLabel(name)
            label.setProperty('section', True)
            row.addWidget(label, 1)
            field = QLineEdit(str(getattr(settings, prefix.lower() + '_seconds')))
            field.setAccessibleName(name + '秒数')
            field.setFixedWidth(88)
            field.setAlignment(Qt.AlignCenter)
            row.addWidget(field)
            row.addWidget(QLabel('秒'))
            setattr(self, prefix.lower(), field)
            block.addLayout(row, 1)
            line = QWidget()
            line.setObjectName('divider')
            line.setFixedHeight(1)
            block.addWidget(line)
            keys = QHBoxLayout()
            keys.setSpacing(24)
            for suffix, direction in [('_BACK', '快退'), ('_FORWARD', '快进')]:
                pair = QHBoxLayout()
                pair.setSpacing(8)
                caption = QLabel(direction)
                caption.setProperty('secondary', True)
                pair.addWidget(caption)
                hint = QLabel()
                hint.setTextFormat(Qt.PlainText)
                hint.setObjectName('key')
                hint.setAlignment(Qt.AlignCenter)
                hint.setMinimumWidth(40)
                hint.setFixedHeight(28)
                self.jump_hints[prefix + suffix] = hint
                pair.addWidget(hint, 0, Qt.AlignVCenter)
                pair.addStretch(1)
                keys.addLayout(pair, 1)
            block.addLayout(keys, 1)
            form.addWidget(card, 1)
        self.show_jumps()
        self.pages.addWidget(self.jump)
        # QScrollArea needs direct painting. Opacity effects on an ancestor
        # can leave its viewport dark or striped during a page change.
        outer.addWidget(self.pages, 1)
        self.feedback = QLabel()
        self.feedback.setTextFormat(Qt.PlainText)
        self.feedback.setWordWrap(True)
        self.feedback.setObjectName('settingsFeedback')
        outer.addWidget(self.feedback)
        self.report(settings.warning)
        self.footer = QHBoxLayout()
        self.footer.addStretch(1)
        self.footer.addWidget(self.action_buttons('保存', self.save))
        outer.addLayout(self.footer)
        self.tabs.currentChanged.connect(self.select_page)

    def report(self, text, page=None):
        if page is None:
            page = self.tabs.currentIndex()
        self.messages[page] = text
        if self.tabs.currentIndex() == page:
            self.feedback.setText(text)
            self.feedback.setVisible(bool(text))

    def show_jumps(self):
        for code, label in self.jump_hints.items():
            key = display(self.keys[code]) or '未设置'
            label.setText(label.fontMetrics().elidedText(key, Qt.ElideMiddle, 142))
            label.setToolTip(key)

    def select_page(self, index):
        # A click during the dialog's opening fade must also show a fully opaque page.
        self.fade.setCurrentTime(self.fade.duration())
        if not self.fields:
            self.build_editor()
        if index == 0:
            self.show_jumps()
        self.pages.setCurrentIndex(index)
        self.reset.setVisible(index == 1)
        self.report(self.messages[index])

    def build_editor(self):
        self.reset = Button('恢复默认快捷键')
        self.reset.setAutoDefault(False)
        self.reset.clicked.connect(self.restore)
        self.footer.insertWidget(0, self.reset)
        self.editor = QWidget()
        self.pages.addWidget(self.editor)
        layout = QVBoxLayout(self.editor)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        self.search = QLineEdit()
        self.search.setPlaceholderText('搜索操作或按键')
        self.search.setClearButtonEnabled(True)
        self.search.setAccessibleName('搜索操作或按键')
        layout.addWidget(self.search)
        self.help_text = help_text = QLabel(self.INSTRUCTIONS)
        help_text.setWordWrap(True)
        help_text.setObjectName('tip')
        layout.addWidget(help_text)
        self.scroll = QScrollArea()
        self.scroll.setObjectName('keyList')
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setMinimumHeight(60)
        layout.addWidget(self.scroll, 1)
        content = QWidget()
        content.setObjectName('keyContent')
        rows = QVBoxLayout(content)
        rows.setContentsMargins(12, 4, 8, 12)
        rows.setSpacing(2)
        self.sections = {}
        for group, actions in GROUPS.items():
            heading = QLabel(group)
            heading.setObjectName('keyHeading')
            self.sections[group] = heading
            rows.addWidget(heading)
            for code, label, _ in actions:
                line = QWidget()
                row = QHBoxLayout(line)
                row.setContentsMargins(0, 3, 0, 3)
                row.addWidget(QLabel(label), 1)
                field = KeyButton(label)
                field.recorded.connect(lambda key, c=code: self.assign(c, key))
                self.fields[code] = field
                row.addWidget(field)
                clear = Button('清除' + label, 'close', icon_only=True, height=30)
                clear.icon_size = 14
                clear.setAutoDefault(False)
                clear.setToolTip('清除快捷键')
                field.clear_button = clear
                clear.clicked.connect(lambda _, c=code: self.assign(c, ''))
                row.addWidget(clear)
                rows.addWidget(line)
        self.empty = QLabel('没有匹配的操作')
        self.empty.setAlignment(Qt.AlignCenter)
        rows.addWidget(self.empty)
        rows.addStretch()
        self.scroll.setWidget(content)
        self.search.textChanged.connect(self.filter_rows)
        self.render_fields()
        self.filter_rows('')

    def filter_rows(self, text):
        query = text.strip().casefold()
        found = False
        for group, actions in GROUPS.items():
            visible = False
            for code, label, _ in actions:
                key = self.keys[code]
                match = query in f'{group} {label} {display(key)} {key}'.casefold()
                self.fields[code].parentWidget().setVisible(match)
                visible |= match
            self.sections[group].setVisible(visible)
            found |= visible
        self.empty.setVisible(not found)
        self.scroll.verticalScrollBar().setValue(0)

    def assign(self, code, key):
        self.keys[code] = key
        if key and code in ('EDIT', 'SAVE', 'COLLAPSE', 'RESUME') and not works_in_editor(key):
            self.help_text.setText('这个键在写分析时留给文字编辑。想在输入时使用，请改用功能键或组合键。')
        else:
            self.help_text.setText(self.INSTRUCTIONS)
        self.render_fields()

    def restore(self):
        self.keys = DEFAULTS.copy()
        self.search.clear()
        self.help_text.setText(self.INSTRUCTIONS)
        self.render_fields()

    def render_fields(self):
        counts = Counter(self.keys.values())
        for code, field in self.fields.items():
            field.key = self.keys[code]
            field.render_key()
            field.clear_button.setEnabled(bool(field.key))
            conflict = bool(field.key and counts[field.key] > 1)
            if field.property('conflict') != conflict:
                field.setProperty('conflict', conflict)
                field.style().unpolish(field)
                field.style().polish(field)
        try:
            validate(self.keys)
        except ValueError as error:
            self.report(str(error), 1)
            return False
        self.report('', 1)
        return True

    def save(self):
        if self.fields and not self.render_fields():
            self.tabs.setCurrentIndex(1)
            self.search.clear()
            conflict = next((f for f in self.fields.values() if f.property('conflict')), None)
            if conflict:
                self.scroll.ensureWidgetVisible(conflict)
            return
        errors = self.settings.update(self.small.text(), self.large.text(), shortcuts=self.keys)
        self.small.setText(str(self.settings.small_seconds))
        self.large.setText(str(self.settings.large_seconds))
        if not errors:
            self.accept()
        elif any('正整数' in error for error in errors):
            self.tabs.setCurrentIndex(0)
        self.report('\n'.join(errors))
