"""Draft editing and recovery orchestration; playback remains in Engine/Loop."""
from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPlainTextEdit,
                               QMessageBox, QFileDialog, QDialog, QComboBox,
                               QListWidget, QListWidgetItem, QGraphicsOpacityEffect, QStyledItemDelegate, QStyle)
from PySide6.QtGui import QColor, QPainter
from .library import Round, Store, LibraryError
from .actions import Action
from .theme import Dialog, ComboBox
from .controls import Button, tween
from .motion import Drawer


def interval_text(round_value):
    def fmt(us):
        seconds = us // 1000000
        return f'{seconds // 3600:02}:{seconds // 60 % 60:02}:{seconds % 60:02}.{us // 1000 % 1000:03}'
    return f'{fmt(round_value.start_time)} — {fmt(round_value.end_time)}'


class RoundDelegate(QStyledItemDelegate):
    """Show the first line of the note above its precise time span."""

    def sizeHint(self, option, index):
        return QSize(160, 58 if index.data(Qt.UserRole) else 34)

    def paint(self, painter, option, index):
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        rect = option.rect.adjusted(1, 2, -1, -2)
        inner = rect.adjusted(9, 0, -9, 0)
        is_round = bool(index.data(Qt.UserRole))
        selected = option.state & QStyle.State_Selected
        if is_round and (selected or option.state & QStyle.State_MouseOver):
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor('#e8e8e2' if selected else '#f3f3ef'))
            painter.drawRoundedRect(rect, 8, 8)
        font = option.font
        if is_round:
            font.setPixelSize(14)
            font.setBold(bool(selected))
            painter.setFont(font)
            painter.setPen(QColor('#282825'))
            label = painter.fontMetrics().elidedText(index.data(Qt.UserRole + 1), Qt.ElideRight, inner.width())
            painter.drawText(inner.adjusted(0, 4, 0, -22), Qt.AlignVCenter, label)
            inner.adjust(0, 24, 0, -2)
        font.setPixelSize(12)
        font.setBold(False)
        painter.setFont(font)
        painter.setPen(QColor('#676761'))
        text = painter.fontMetrics().elidedText(index.data(), Qt.ElideMiddle, inner.width())
        painter.drawText(inner, Qt.AlignVCenter, text)
        painter.restore()


class ReviewMixin:
    def setup_review(self):
        self.draft = self.selected_round = self._opening_saved = None
        self.saved_text = ''
        self.draft_revision = None
        self._save_when_ready = False
        self._scan_mode = 'link'
        self.mode = 'watch'
        self._dirty = False
        self.edit_button = Button('写分析', 'edit', 'secondary')
        self.edit_button.clicked.connect(self.toggle_keyboard_focus)
        self.list_button = Button('本场回合', 'list', icon_only=True)
        self.list_button.clicked.connect(lambda: self.show_mode('watch' if self.mode == 'list' else 'list'))
        self.bar.row.insertWidget(3, self.edit_button)
        self.bar.row.insertWidget(4, self.list_button)
        self.review_panel = QWidget()
        self.review_panel.setObjectName('reviewPanel')
        column = QVBoxLayout(self.review_panel)
        column.setContentsMargins(12, 10, 12, 12)
        column.setSpacing(12)
        head = QHBoxLayout()
        self.analysis_title = QLabel('回合分析')
        self.list_title = QLabel('本场回合')
        for title in (self.analysis_title, self.list_title):
            title.setProperty('section', True)
            head.addWidget(title)
        head.addStretch()
        self.status = QLabel()
        self.status.setObjectName('draftStatus')
        head.addWidget(self.status)
        self.collapse = Button('收起面板', 'panel', icon_only=True, height=30)
        self.collapse.clicked.connect(lambda: self.show_mode('watch'))
        head.addWidget(self.collapse)
        column.addLayout(head)
        self.body = QWidget()
        body = QVBoxLayout(self.body)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(12)
        self.body_fade = QGraphicsOpacityEffect(self.body)
        self.body_fade.setOpacity(1.)
        self.body.setGraphicsEffect(self.body_fade)
        self.fade = tween(self, self.body_fade.setOpacity)
        column.addWidget(self.body, 1)
        self.round_list = QListWidget()
        self.round_list.setAccessibleName('本场回合列表')
        self.round_list.setItemDelegate(RoundDelegate(self.round_list))
        self.round_list.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.round_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.round_list.itemClicked.connect(self.choose_round_item)
        self.round_list.itemActivated.connect(self.choose_round_item)
        body.addWidget(self.round_list, 1)
        self._list_signature = self._list_selection = None
        self.interval_label = QLabel()
        self.interval_label.setObjectName('interval')
        self.interval_label.setAlignment(Qt.AlignCenter)
        body.addWidget(self.interval_label)
        self.annotation = QPlainTextEdit()
        self.annotation.setAccessibleName('回合分析文本')
        self.annotation.setPlaceholderText('写下这一回合的分析…')
        self.annotation.textChanged.connect(self.annotation_changed)
        body.addWidget(self.annotation, 1)
        self.keyboard_hint = QLabel()
        self.keyboard_hint.setWordWrap(True)
        self.keyboard_hint.setObjectName('hint')
        self.keyboard_hint.setAccessibleName('键盘模式与快捷键')
        body.addWidget(self.keyboard_hint)
        self.save_button = Button('保存分析', 'check', 'primary', height=40)
        self.save_button.clicked.connect(self.save_annotation)
        body.addWidget(self.save_button)
        self.relink_button = Button('重新定位录像', 'folder', 'secondary')
        self.relink_button.clicked.connect(lambda: self.relink_video())
        body.addWidget(self.relink_button)
        self.drawer = Drawer(self.review_panel, self.splitter)
        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 0)
        self.loop.began.connect(self.clear_draft)
        self.loop.completed.connect(self.begin_annotation)
        self.update_review()

    def begin_annotation(self, start, end):
        self.set_draft(Round(start, end))
        self.show_mode('edit')

    def show_mode(self, mode):
        if mode == 'edit' and not self.draft:
            return
        previous = self.mode
        self.mode = mode
        self.update_loop_label()
        if mode != 'watch':
            editing = mode == 'edit'
            for widget in (self.analysis_title, self.annotation, self.interval_label,
                           self.keyboard_hint, self.save_button):
                widget.setVisible(editing)
            for widget in (self.list_title, self.round_list):
                widget.setVisible(not editing)
            if previous != mode and previous != 'watch':
                self.fade.stop()
                self.fade.setDuration(180)
                self.fade.setStartValue(.1)
                self.fade.setEndValue(1.)
                self.fade.start()
        self.drawer.reveal(mode != 'watch')
        self.update_review()
        target = {'edit': self.annotation, 'list': self.round_list, 'watch': self.video}[mode]
        target.setFocus(Qt.ShortcutFocusReason)

    def update_keyboard_hint(self, *_):
        editing = self.mode == 'edit'
        mode = '分析输入' if editing else '播放快捷键'
        switch = self.settings.hint('EDIT', '返回看球' if editing else '写分析')
        resume = self.settings.hint('RESUME', '退出循环并继续播放')
        if editing and 'EDIT' not in self.editor_codes:
            switch = '点击画面返回看球'
        if editing and 'RESUME' not in self.editor_codes:
            resume = '返回看球后' + resume if self.settings.labels['RESUME'] else ''
        self.keyboard_hint.setText(f'{mode}   ·   {switch}\n{resume}'.rstrip())

    def annotation_changed(self):
        self._dirty = self.annotation.toPlainText() != self.saved_text
        self.update_review()

    @property
    def dirty(self):
        return self.draft is not None and self._dirty

    def update_review(self):
        active = self.draft is not None
        has_rounds = bool(self.record and any(s['rounds'] for s in self.record.data['sources']))
        self.update_round_list()
        self.edit_button.setVisible(active)
        self.list_button.setVisible(has_rounds)
        editing = self.mode == 'edit'
        self.edit_button.symbol = 'panel' if editing else 'edit'
        label = '返回看球' if editing else '继续写' if self.dirty else '写分析'
        key = self.settings.labels['EDIT'] if not editing or 'EDIT' in self.editor_codes else ''
        self.edit_button.setText(f'{label}   {key}' if key and len(key) <= 8 else label)
        self.update_keyboard_hint()
        self.edit_button.setToolTip(self.keyboard_hint.text())
        self.annotation.setEnabled(active)
        self.save_button.setEnabled(active and self.store is not None and not self._save_when_ready)
        self.interval_label.setText(interval_text(self.draft) if active else '')
        self.status.setText('未保存' if self.dirty else '' if self.selected_round else '新回合')
        self.save_button.setText('已保存' if self.selected_round and not self.dirty else '保存分析')
        self.status.setVisible(editing)
        self.relink_button.setVisible(bool(self.selected_round) and not self.engine.ready)

    def update_round_list(self):
        signature = (self.game_id, self.record.revision) if self.record else None
        if signature != self._list_signature:
            self.round_list.clear()
            if self.record:
                for source in self.record.data['sources']:
                    if not source['rounds']:
                        continue
                    header = QListWidgetItem(source['name'])
                    header.setFlags(Qt.NoItemFlags)
                    header.setToolTip(source['name'])
                    self.round_list.addItem(header)
                    for index, value in sorted(enumerate(source['rounds']), key=lambda pair: (pair[1]['start_time'], pair[0])):
                        item = QListWidgetItem(interval_text(Round(**value)))
                        item.setData(Qt.UserRole, (self.game_id, source['source_id'], index))
                        excerpt = value['annotate'][:180].strip().partition('\n')[0] or '未填写分析'
                        item.setData(Qt.UserRole + 1, excerpt)
                        item.setData(Qt.AccessibleTextRole, excerpt + ' ' + item.text())
                        item.setToolTip(source['name'] + '\n' + item.text() + '\n' + value['annotate'][:180])
                        self.round_list.addItem(item)
            self._list_signature = signature
            self._list_selection = object()
        if self._list_selection != self.selected_round:
            self.round_list.setCurrentRow(-1)
            for i in range(self.round_list.count()):
                item = self.round_list.item(i)
                if item.data(Qt.UserRole) == self.selected_round and self.selected_round is not None:
                    self.round_list.setCurrentItem(item)
                    break
            self._list_selection = self.selected_round

    def choose_round_item(self, item):
        selection = item.data(Qt.UserRole)
        if selection is not None:
            if self.open_round(*selection):
                self.show_mode('edit')
            self._list_selection = object()
            self.update_round_list()

    def clear_draft(self):
        if self.mode != 'watch':
            self.show_mode('watch')
        self.draft = self.selected_round = None
        self.draft_revision = None
        self.saved_text = ''
        self._dirty = False
        self._save_when_ready = False
        self.annotation.setReadOnly(False)
        self.annotation.clear()
        self.update_review()

    def set_draft(self, value, selection=None, revision=None):
        self.draft, self.selected_round, self.draft_revision = value, selection, revision
        self.annotation.setPlainText(value.annotate)
        self.saved_text = self.annotation.toPlainText()
        self._dirty = False
        self.update_review()

    def ask_unsaved(self):
        box = QMessageBox(self)
        box.setWindowTitle('分析尚未保存')
        box.setText('保存当前分析后再继续？')
        box.setStandardButtons(QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
        box.button(QMessageBox.Save).setText('保存')
        box.button(QMessageBox.Discard).setText('放弃')
        box.button(QMessageBox.Cancel).setText('返回编辑')
        box.setDefaultButton(QMessageBox.Cancel)
        return {QMessageBox.Save: 'save', QMessageBox.Discard: 'discard'}.get(box.exec(), 'cancel')

    def guard_changes(self):
        if not self.dirty:
            return True
        decision = self.ask_unsaved()
        if decision == 'save':
            return self.save_annotation()
        if decision == 'discard':
            self._save_when_ready = False
            self.annotation.setReadOnly(False)
            self.annotation.setPlainText(self.saved_text)
            return True
        return False

    def before_action(self, action, value=None):
        if action == Action.MARK and self.engine.ready and not self.engine.seeking:
            if self._opening_saved or self._save_when_ready:
                self.notice = '请等待录像身份核验和保存完成后再开始新回合。'
                self.refresh()
                return False
            if self.loop.start is None or self.loop.interval:
                return self.guard_changes()
        return True

    def save_annotation(self):
        if not self.draft or not self.store:
            return False
        if not self.game_id and not self.associate_game(required=True):
            return False
        if not self.source_id:
            if self._hashing or self._link_requested:
                self._save_when_ready = True
                self.annotation.setReadOnly(True)
                self.notice = '正在核验原录像，完成后保存分析…'
                self.refresh()
            else:
                self.notice = '请先关联并核验当前录像，再重试保存。区间和输入已保留。'
                self.refresh()
            return False
        text = self.annotation.toPlainText() if self.dirty else self.draft.annotate
        value = Round(self.draft.start_time, self.draft.end_time, text)
        index = self.selected_round[2] if self.selected_round else None
        try:
            index = self.store.save_round(self.game_id, self.source_id, value, index, self.draft_revision)
            self.record = self.store.load(self.game_id)
            # Keep the editor document (cursor, selection and undo stack) alive on save.
            self.draft = value
            self.selected_round = (self.game_id, self.source_id, index)
            self.draft_revision = self.record.revision
            self.saved_text = self.annotation.toPlainText()
            self._dirty = False
            self.notice = ''
            if self.mode == 'edit':
                self.annotation.setFocus(Qt.ShortcutFocusReason)
            self._save_when_ready = False
            self.annotation.setReadOnly(False)
            self.refresh()
            return True
        except LibraryError as error:
            self.notice = str(error)
            self._save_when_ready = False
            self.annotation.setReadOnly(False)
            self.refresh()
            return False

    def open_video(self, path, game_id=None):
        if not self.guard_changes():
            return False
        self.clear_draft()
        self._opening_saved = None
        try:
            self._load_video(path, game_id)
            return True
        except LibraryError as error:
            self.notice = str(error)
            self.refresh()
            return False

    def choose_game(self):
        try:
            records = self.store.games()
            if not records:
                self.notice = '尚无比赛，请先打开录像并关联比赛。'
                self.refresh()
                return
            dialog = Dialog(self)
            dialog.setWindowTitle('打开比赛')
            dialog.setMinimumWidth(400)
            layout = QVBoxLayout(dialog)
            layout.setContentsMargins(20, 20, 20, 20)
            layout.setSpacing(12)
            dialog.add_header(layout)
            choice = ComboBox()
            choice.setSizeAdjustPolicy(ComboBox.AdjustToMinimumContentsLengthWithIcon)
            choice.setMinimumContentsLength(12)
            for record in records:
                choice.addItem(record.data['name'], record.game_id)
            layout.addWidget(choice)
            layout.addWidget(dialog.action_buttons('打开', dialog.accept))
            if dialog.exec() == QDialog.Accepted:
                self.open_game(choice.currentData())
        except LibraryError as error:
            self.notice = str(error)
            self.refresh()

    def open_game(self, game_id):
        if not self.guard_changes():
            return False
        try:
            record = self.store.load(game_id)
            for source in record.data['sources']:
                if source['rounds']:
                    return self.open_round(game_id, source['source_id'], 0, protect=False)
            self.clear_draft()
            self.scanner.cancel()
            self._link_requested = self._hashing = False
            self.game_id, self.record, self.source_id = game_id, record, None
            self.loop.reset()
            self.engine.close()
            self.notice = '本场暂无已保存回合，请打开录像。'
            self.refresh()
            return True
        except LibraryError as error:
            self.notice = str(error)
            self.refresh()
            return False

    def open_round(self, game_id, source_id, index, protect=True):
        if protect and not self.guard_changes():
            return False
        try:
            record = self.store.load(game_id)
            source = Store.source(record.data, source_id)
            value = Round(**source['rounds'][index])
            signature = (source['sha256'], source['size'], source['locator'])
            if (game_id == self.game_id and source_id == self.source_id and self.engine.ready
                    and not self._opening_saved and signature == self._verified_signature):
                self.record = record
                self.set_draft(value, (game_id, source_id, index), record.revision)
                self.notice = ''
                self.loop.activate(value.start_time, value.end_time)
                self.refresh()
                return True
            self._opening_saved = (game_id, source_id, index)
            self._load_video(source['locator'], game_id, scan_mode='saved')
            self.source_id = source_id  # Offline editing uses the stored source identity.
            self.set_draft(value, self._opening_saved, record.revision)
            if self.engine.error:
                self.show_mode('edit')
            self.refresh()
            return True
        except (LibraryError, IndexError) as error:
            self.notice = str(error) if isinstance(error, LibraryError) else '回合不存在，请重新打开比赛。'
            self.refresh()
            return False

    def saved_identity_ready(self, identity, error):
        self._link_requested = self._hashing = False
        self.annotation.setReadOnly(False)
        try:
            if error:
                raise LibraryError(error)
            if self._scan_mode == 'relink':
                gid, sid, index = self.selected_round
                self.store.relink(gid, sid, identity)
                self.open_round(gid, sid, index, protect=False)
                return
            gid, sid, index = self._opening_saved
            source = Store.source(self.record.data, sid)
            if not identity or (source['sha256'], source['size']) != (identity['sha256'], identity['size']):
                self.engine.close()
                raise LibraryError('源录像身份已变化。分析已保留，请重新定位原录像的完整副本。')
            self._opening_saved = None
            self._verified_signature = (identity['sha256'], identity['size'], identity['locator'])
            self.notice = ''
            self.loop.activate(self.draft.start_time, self.draft.end_time)
        except LibraryError as problem:
            self.notice = str(problem)
        self.refresh()

    def relink_video(self, path=None):
        if not self.selected_round or not self.guard_changes():
            return False
        if path is None:
            path, _ = QFileDialog.getOpenFileName(self, '重新定位原录像', '', '录像 (*.mp4 *.mkv);;所有文件 (*)')
        if not path:
            return False
        self.scanner.cancel()
        self._scan_mode = 'relink'
        self._link_requested, self._hashing = False, True
        self.annotation.setReadOnly(True)
        self.notice = '正在核验原录像身份…'
        self.scanner.start(path)
        self.refresh()
        return True
