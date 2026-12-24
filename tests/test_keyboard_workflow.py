"""features/analysis.feature and loops.feature: real Qt keyboard workflow."""
import unittest
import uuid
from pathlib import Path

from PySide6.QtCore import Qt, QEvent
from PySide6.QtGui import QInputMethodEvent, QKeyEvent, QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QLineEdit, QVBoxLayout

from player.library import Store
from player.settings import Settings
from player.ui import Window
from test_playback import APP, SAMPLES, wait


class KeyboardWorkflowTests(unittest.TestCase):
    def setUp(self):
        directory = Path('.local/keyboard-tests') / uuid.uuid4().hex
        self.store = Store(directory / 'library.sqlite3')
        self.gid = self.store.create(name='快捷键验收')
        self.window = Window(store=self.store, settings=Settings(directory / 'settings.json'))
        self.window.show()
        self.window.activateWindow()
        self.window.video.setFocus()
        QTest.qWait(80)
        self.window.open_video(SAMPLES / 'h264-aac.mkv', self.gid)
        self.engine = self.window.engine
        wait(lambda: self.engine.ready and bool(self.window.source_id))

    def tearDown(self):
        self.window.annotation.setPlainText(self.window.saved_text)
        self.window.close()
        self.window.deleteLater()
        APP.sendPostedEvents(None, QEvent.DeferredDelete)
        APP.processEvents()

    def key(self, key, modifiers=Qt.NoModifier):
        QTest.keyClick(APP.focusWidget(), key, modifiers)

    def make_loop(self):
        for seconds in (10, 22):
            self.engine.seek_absolute(seconds * 1_000_000)
            wait(lambda: not self.engine.seeking)
            self.key(Qt.Key_M)
        wait(lambda: not self.engine.seeking)
        self.engine.set_playing(False)

    def test_mark_focus_typing_and_f6_round_trip_preserves_selection(self):
        # 确认区间后直接输入分析并用 F6 切换播放快捷键
        self.make_loop()
        w = self.window
        self.assertTrue(w.annotation.hasFocus())
        QTest.keyClicks(APP.focusWidget(), 'mM[] ')
        self.assertEqual(w.annotation.toPlainText(), 'mM[] ')
        self.assertEqual(self.engine.rate, 1)
        self.assertFalse(self.engine.playing)
        cursor = w.annotation.textCursor()
        cursor.setPosition(1)
        cursor.setPosition(3, QTextCursor.KeepAnchor)
        w.annotation.setTextCursor(cursor)
        self.key(Qt.Key_F6)
        self.assertTrue(w.video.hasFocus())
        self.assertIn('播放快捷键', w.keyboard_hint.text())
        self.assertIn('F6', w.keyboard_hint.text())
        self.assertIn('F8', w.keyboard_hint.text())
        self.key(Qt.Key_BracketRight)
        wait(lambda: self.engine.rate == 1.25)
        position = self.engine.position_us
        self.key(Qt.Key_Right)
        self.assertEqual(self.engine.position_us, position + 5_000_000)
        wait(lambda: not self.engine.seeking)
        self.key(Qt.Key_F6)
        self.assertTrue(w.annotation.hasFocus())
        self.assertIn('分析输入', w.keyboard_hint.text())
        self.assertEqual(w.annotation.textCursor().anchor(), 1)
        self.assertEqual(w.annotation.textCursor().position(), 3)
        QTest.keyClicks(APP.focusWidget(), 'X')
        self.assertEqual(w.annotation.toPlainText(), 'mX] ')
        # Supply translated text explicitly: QTest.keyClick uses lowercase
        # ASCII text for Key_M even when ShiftModifier is provided.
        APP.sendEvent(w.annotation, QKeyEvent(QEvent.KeyPress, Qt.Key_M, Qt.ShiftModifier, 'M'))
        APP.sendEvent(w.annotation, QKeyEvent(QEvent.KeyRelease, Qt.Key_M, Qt.ShiftModifier, 'M'))
        self.assertEqual(w.annotation.toPlainText(), 'mXM] ')
        self.assertIsNotNone(w.loop.interval)

    def test_drawer_reverses_without_obscuring_or_reloading_video(self):
        w = self.window
        source = w.engine.media
        width = w.video.width()
        self.make_loop()
        wait(lambda: w.drawer.width() >= 248)
        QTest.qWait(350)
        self.assertTrue(w.annotation.hasFocus())
        self.assertLess(w.drawer.width(), w.width() * .30)
        QTest.keyClicks(w.annotation, 'draft')
        frames = []
        w.drawer.slide.valueChanged.connect(lambda _: frames.append((w.video.width(), w.drawer.width())))
        self.key(Qt.Key_F6)
        self.assertTrue(w.video.hasFocus())
        wait(lambda: not w.drawer.isVisible())
        self.assertFalse(w.review_panel.isVisible())
        wait(lambda: w.video.width() == width)
        self.assertGreater(len(set(frames)), 3)
        self.assertEqual(frames, sorted(frames))
        self.assertTrue(all(abs(v + drawer - width) <= 2 for v, drawer in frames))
        self.key(Qt.Key_Space)
        self.assertTrue(w.engine.playing)
        self.key(Qt.Key_F6)
        QTest.qWait(115)
        self.key(Qt.Key_F6)
        QTest.qWait(45)
        self.key(Qt.Key_F6)
        QTest.qWait(360)
        self.assertTrue(w.annotation.hasFocus())
        self.assertEqual(w.annotation.toPlainText(), 'draft')
        self.assertIs(w.engine.media, source)
        self.assertTrue(w.engine.playing)
        QTest.mouseClick(w.video, Qt.LeftButton)
        wait(lambda: not w.drawer.isVisible())
        self.assertTrue(w.video.hasFocus())
        self.assertEqual(w.annotation.toPlainText(), 'draft')

    def test_f8_resumes_without_losing_draft_or_saved_round_target(self):
        # F8 退出循环继续播放并保留原回合的编辑目标
        self.make_loop()
        w = self.window
        w.annotation.setFocus()
        QTest.keyClicks(APP.focusWidget(), 'draft')
        cursor = w.annotation.textCursor()
        cursor.setPosition(1)
        cursor.setPosition(3, QTextCursor.KeepAnchor)
        w.annotation.setTextCursor(cursor)
        self.engine.set_rate(2)
        wait(lambda: self.engine.rate == 2)
        self.engine.seek_absolute(21_000_000)
        wait(lambda: not self.engine.seeking)
        draft = w.draft
        position = self.engine.position_us
        self.key(Qt.Key_F8)
        self.assertIsNone(w.loop.interval)
        self.assertTrue(self.engine.playing)
        self.assertEqual(self.engine.position_us, position)
        self.assertEqual(self.engine.rate, 2)
        self.assertIs(w.draft, draft)
        self.assertEqual(w.annotation.toPlainText(), 'draft')
        self.assertEqual(w.annotation.textCursor().anchor(), 1)
        self.assertEqual(w.annotation.textCursor().position(), 3)
        self.assertTrue(w.annotation.hasFocus())
        wait(lambda: self.engine.presented_position_us > 22_000_000)
        self.assertTrue(w.save_annotation())
        selected = w.selected_round
        self.assertTrue(w.open_round(*selected))
        wait(lambda: not self.engine.seeking)
        self.engine.set_playing(False)
        w.annotation.setFocus()
        cursor = w.annotation.textCursor()
        cursor.movePosition(QTextCursor.End)
        w.annotation.setTextCursor(cursor)
        QTest.keyClicks(APP.focusWidget(), ' updated')
        self.key(Qt.Key_F6)
        self.assertTrue(w.video.hasFocus())
        self.key(Qt.Key_F8)
        self.assertIsNone(w.loop.interval)
        self.assertTrue(self.engine.playing)
        self.assertTrue(w.video.hasFocus())
        self.assertEqual(w.selected_round, selected)
        self.assertEqual((w.draft.start_time, w.draft.end_time), (10_000_000, 22_000_000))
        self.assertTrue(w.save_annotation())
        self.assertEqual(w.selected_round, selected)
        self.assertTrue(w.open_round(*selected))
        self.assertEqual(w.annotation.toPlainText(), 'draft updated')
        self.assertEqual(w.round_list.count(), 2)  # Source header and the original round.

    def test_global_keys_ignore_modifiers_repeats_and_ime(self):
        # 全局功能键尊重输入法、弹窗与精确按键
        self.make_loop()
        w = self.window
        w.annotation.setFocus()
        for modifier in (Qt.ShiftModifier, Qt.ControlModifier, Qt.AltModifier, Qt.MetaModifier,
                         Qt.ControlModifier | Qt.ShiftModifier):
            for key in (Qt.Key_F6, Qt.Key_F8):
                self.key(key, modifier)
                self.assertTrue(w.annotation.hasFocus())
                self.assertIsNotNone(w.loop.interval)
                self.assertFalse(self.engine.playing)
        for key in (Qt.Key_F6, Qt.Key_F8):
            APP.sendEvent(w.annotation, QKeyEvent(QEvent.KeyPress, key, Qt.NoModifier, '', True, 1))
            self.assertTrue(w.annotation.hasFocus())
            self.assertIsNotNone(w.loop.interval)
        APP.sendEvent(w.annotation, QInputMethodEvent('拼音', []))
        try:
            self.key(Qt.Key_F6)
            self.key(Qt.Key_F8)
            self.assertTrue(w.annotation.hasFocus())
            self.assertIsNotNone(w.loop.interval)
        finally:
            APP.sendEvent(w.annotation, QInputMethodEvent('', []))
        self.key(Qt.Key_F6)
        self.assertTrue(w.video.hasFocus())

    def test_modal_popup_and_inactive_window_have_priority(self):
        # 全局功能键尊重输入法、弹窗与精确按键
        self.make_loop()
        w = self.window
        dialog = QDialog(w)
        dialog.setModal(True)
        edit = QLineEdit(dialog)
        QVBoxLayout(dialog).addWidget(edit)
        try:
            dialog.show()
            edit.setFocus()
            QTest.qWait(50)
            for key in (Qt.Key_F6, Qt.Key_F8):
                self.key(key)
                self.assertTrue(edit.hasFocus())
                self.assertIsNotNone(w.loop.interval)
                self.assertFalse(self.engine.playing)
        finally:
            dialog.reject()
        w.activateWindow()
        w.speed.setFocus()
        QTest.qWait(50)
        w.speed.showPopup()
        try:
            wait(lambda: APP.activePopupWidget() is not None)
            for key in (Qt.Key_F6, Qt.Key_F8):
                self.key(key)
                self.assertIsNotNone(w.loop.interval)
                self.assertFalse(self.engine.playing)
                self.assertIsNotNone(APP.activePopupWidget())
        finally:
            w.speed.hidePopup()
        other = QDialog()
        other_edit = QLineEdit(other)
        QVBoxLayout(other).addWidget(other_edit)
        try:
            other.show()
            other.activateWindow()
            other_edit.setFocus()
            wait(lambda: other.isActiveWindow())
            for key in (Qt.Key_F6, Qt.Key_F8):
                self.key(key)
                self.assertTrue(other_edit.hasFocus())
                self.assertIsNotNone(w.loop.interval)
        finally:
            other.close()
            other.deleteLater()
            w.activateWindow()

    def test_no_draft_or_loop_does_not_create_or_resume_anything(self):
        # 没有回合草稿时 F6 无副作用；没有活动循环时 F8 无副作用。
        w = self.window
        self.key(Qt.Key_F6)
        self.key(Qt.Key_F8)
        self.assertIsNone(w.draft)
        self.assertIsNone(w.loop.start)
        self.assertTrue(w.video.hasFocus())
        self.assertFalse(self.engine.playing)
        self.key(Qt.Key_M)
        start = w.loop.start
        position = self.engine.position_us
        self.key(Qt.Key_F8)
        self.assertEqual(w.loop.start, start)
        self.assertEqual(self.engine.position_us, position)
        self.assertFalse(self.engine.playing)


if __name__ == '__main__':
    unittest.main()
