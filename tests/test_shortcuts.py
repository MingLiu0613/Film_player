"""Preferences, live keyboard routing and text isolation with a private player."""
import json
import unittest
import uuid
from pathlib import Path

from PySide6.QtCore import Qt, QEvent, QTimer, QAbstractAnimation
from PySide6.QtGui import QInputMethodEvent, QKeyEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QDialogButtonBox
from player.settings import Settings
from player.library import Store
from player.shortcuts import DEFAULTS, portable
from player.ui import Window, JumpDialog
from test_playback import APP, SAMPLES, wait


class ShortcutTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path('.local/keyboard-tests') / uuid.uuid4().hex
        self.folder.mkdir(parents=True)
        self.path = self.folder / 'settings.json'
        self.settings = Settings(self.path)
        self.w = Window(self.settings, Store(self.folder / 'library.sqlite3'))
        self.w.show()
        self.w.activateWindow()
        QTest.qWait(80)

    def tearDown(self):
        self.w.annotation.setPlainText(self.w.saved_text)
        self.w.close()
        self.w.deleteLater()
        APP.sendPostedEvents(None, QEvent.DeferredDelete)
        APP.processEvents()

    def dialog(self):
        d = JumpDialog(self.settings, self.w)
        d.setModal(True)
        d.show()
        d.tabs.setCurrentIndex(1)
        QTest.qWait(180)
        self.assertEqual(set(d.fields), set(DEFAULTS))
        return d

    def record(self, dialog, code, key, modifiers=Qt.NoModifier):
        field = dialog.fields[code]
        dialog.scroll.ensureWidgetVisible(field)
        QTest.mouseClick(field, Qt.LeftButton)
        self.assertTrue(field.isChecked())
        QTest.keyClick(field, key, modifiers)
        self.assertFalse(field.isChecked())

    def test_tab_round_trip_keeps_frame_and_field_geometry(self):
        d = JumpDialog(self.settings, self.w)
        d.setModal(True)
        d.show()
        QTest.qWait(210)
        buttons = d.findChild(QDialogButtonBox)

        def switch(index):
            QTest.mouseClick(d.tabs, Qt.LeftButton, pos=d.tabs.tabRect(index).center())
            APP.processEvents()
            self.assertEqual(d.tabs.currentIndex(), index)

        def frame():
            return d.geometry(), d.tabs.geometry(), buttons.geometry()

        def fields():
            return [(field.mapTo(d, field.rect().topLeft()), field.size())
                    for field in (d.small, d.large)]

        initial, controls = frame(), fields()
        d.small.setText('12')
        first_view = d.grab(d.pages.geometry()).toImage()
        switch(1)
        QTest.qWait(200)
        keys_frame = frame()
        switch(0)
        QTest.qWait(200)
        self.assertEqual(frame(), initial)
        self.assertEqual(fields(), controls)
        self.assertEqual(keys_frame, initial)
        self.assertTrue(d.grab(d.pages.geometry()).toImage() == first_view)
        for _ in range(5):
            switch(1)
            self.assertEqual(frame(), initial)
            switch(0)
            self.assertEqual(frame(), initial)
            self.assertEqual(fields(), controls)
        QTest.qWait(200)
        self.assertIsNone(d.pages.graphicsEffect())
        self.assertTrue(d.grab(d.pages.geometry()).toImage() == first_view)
        self.assertEqual(d.small.text(), '12')
        self.assertTrue(d.jump.isVisible())
        self.assertFalse(d.editor.isVisible())
        self.assertFalse(d.reset.isVisible())
        d.reject()

    def test_tab_animation_never_changes_page_pixels(self):
        d = JumpDialog(self.settings, self.w)
        d.setModal(True)
        d.show()
        QTest.qWait(210)
        for index in (1, 0, 1):
            QTest.mouseClick(d.tabs, Qt.LeftButton, pos=d.tabs.tabRect(index).center())
            # Step the actual animation clock. A settled screenshot alone misses
            # the dark scroll viewport produced by an effect on the page stack.
            animation = d.tabs.slide
            self.assertEqual(animation.state(), QAbstractAnimation.Running)
            animation.pause()
            APP.processEvents()
            self.assertEqual(d.pages.currentIndex(), index)
            self.assertEqual(d.windowOpacity(), 1.)
            start = d.tabs.grab().toImage()
            frames = []
            for ms in range(0, animation.duration(), 16):
                animation.setCurrentTime(ms)
                frames.append(d.grab(d.pages.geometry()).toImage())
            animation.setCurrentTime(animation.duration())
            settled = d.grab(d.pages.geometry()).toImage()
            for n, frame in enumerate(frames):
                self.assertTrue(frame == settled, f'page {index} changed at {n * 16} ms')
            self.assertFalse(start == d.tabs.grab().toImage())
        d.reject()

    def test_switch_while_opening_then_reverse_with_scrolled_keys(self):
        d = JumpDialog(self.settings, self.w)
        d.setModal(True)
        d.show()
        d.tabs.setCurrentIndex(1)
        self.assertEqual(d.windowOpacity(), 1.)
        QTest.qWait(200)
        bar = d.scroll.verticalScrollBar()
        position = bar.maximum() // 2
        self.assertGreater(position, 0)
        bar.setValue(position)
        APP.processEvents()
        scrolled = d.grab(d.pages.geometry()).toImage()
        for elapsed in (16, 48, 96):
            d.tabs.setCurrentIndex(0)
            d.tabs.slide.setCurrentTime(elapsed)
            midway = d.tabs.slide.currentValue()
            self.assertTrue(0 < midway < 1)
            d.tabs.setCurrentIndex(1)
            self.assertAlmostEqual(d.tabs.slide.currentValue(), midway)
            d.tabs.slide.setCurrentTime(16)
            APP.processEvents()
            self.assertEqual(bar.value(), position)
            self.assertTrue(d.grab(d.pages.geometry()).toImage() == scrolled)
        QTest.qWait(210)
        self.assertEqual(d.tabs.slide.currentValue(), 1.)
        self.assertTrue(d.grab(d.pages.geometry()).toImage() == scrolled)
        d.reject()

    def test_feedback_and_drafts_stay_on_their_own_page(self):
        d = self.dialog()
        initial = d.geometry()
        d.search.setText('播放')
        self.record(d, 'TOGGLE', Qt.Key_M)
        self.assertTrue(d.feedback.isVisible())
        d.tabs.setCurrentIndex(0)
        APP.processEvents()
        self.assertFalse(d.feedback.isVisible())
        self.assertEqual(d.geometry(), initial)
        d.large.setText('45')
        d.tabs.setCurrentIndex(1)
        self.assertEqual(d.search.text(), '播放')
        self.assertTrue(d.feedback.isVisible())
        self.assertEqual(d.fields['TOGGLE'].key, 'M')
        d.tabs.setCurrentIndex(0)
        d.save()
        self.assertEqual(d.tabs.currentIndex(), 1)
        self.assertTrue(d.feedback.isVisible())
        self.assertFalse(self.path.exists())
        d.assign('TOGGLE', 'K')
        d.tabs.setCurrentIndex(0)
        d.small.setText('0')
        d.save()
        self.assertIn('正整数', d.feedback.text())
        d.tabs.setCurrentIndex(1)
        self.assertFalse(d.feedback.isVisible())
        d.tabs.setCurrentIndex(0)
        self.assertTrue(d.feedback.isVisible())
        self.assertEqual(d.large.text(), '45')
        self.assertEqual(d.geometry(), initial)
        d.reject()

    def test_record_search_swap_conflicts_and_reset(self):
        d = self.dialog()
        d.search.setText('播放 / 暂停')
        self.assertFalse(d.fields['MARK'].isVisible())
        self.record(d, 'TOGGLE', Qt.Key_M)
        self.assertIn('标记起点', d.feedback.text())
        d.save()
        self.assertTrue(d.isVisible())
        self.assertTrue(d.fields['MARK'].property('conflict'))
        self.assertFalse(self.path.exists())
        self.record(d, 'MARK', Qt.Key_Space)
        self.record(d, 'SMALL_FORWARD', Qt.Key_J, Qt.ControlModifier | Qt.ShiftModifier)
        self.assertFalse(d.feedback.text())
        d.tabs.setCurrentIndex(0)
        self.assertIn('Ctrl+Shift+J', d.jump_hints['SMALL_FORWARD'].text())
        d.small.setText('9')
        d.save()
        self.assertEqual(d.result(), QDialog.Accepted)
        loaded = Settings(self.path)
        self.assertEqual(loaded.shortcuts['MARK'], 'Space')
        self.assertEqual(loaded.shortcuts['TOGGLE'], 'M')
        self.assertEqual(loaded.small_seconds, 9)
        self.assertFalse(loaded.update('8', '25'))
        self.assertEqual(Settings(self.path).shortcuts['SMALL_FORWARD'], 'Ctrl+Shift+J')
        d = self.dialog()
        d.reset.click()
        d.reject()
        self.assertEqual(self.settings.shortcuts['TOGGLE'], 'M')
        d = self.dialog()
        d.reset.click()
        d.save()
        self.assertEqual(Settings(self.path).shortcuts, DEFAULTS)

    def test_clear_cancel_invalid_file_and_atomic_write_failure(self):
        self.path.write_text('{"small_seconds":7,"large_seconds":33}')
        self.assertEqual(Settings(self.path).shortcuts, DEFAULTS)
        d = self.dialog()
        d.assign('MARK', '')
        d.save()
        self.assertEqual(Settings(self.path).shortcuts['MARK'], '')
        self.assertNotIn('M', self.settings.commands)
        original = self.path.read_bytes()
        d = self.dialog()
        self.record(d, 'MARK', Qt.Key_Q)
        d.reject()
        self.assertEqual(self.path.read_bytes(), original)
        bad = Settings(self.path / 'not-writable')
        self.assertTrue(bad.update('8', '10', shortcuts={'MARK': 'K'}))
        self.assertEqual(bad.shortcuts, DEFAULTS)
        for corrupt in [None, [], {'MARK': 'F6'}, {'EDIT': '???'}, {'EDIT': 'A, B'}]:
            self.path.write_text(json.dumps(dict(small_seconds=4, large_seconds=8, shortcuts=corrupt)))
            loaded = Settings(self.path)
            self.assertEqual(loaded.shortcuts, DEFAULTS)
            self.assertEqual(loaded.small_seconds, 4)
            self.assertTrue(loaded.warning)

    def test_live_apply_hints_text_and_real_playback(self):
        w = self.w
        gid = w.store.create(name='快捷键')
        w.open_video(SAMPLES / 'h264-silent.mp4', gid)
        wait(lambda: w.engine.ready and w.source_id)
        changes = dict(TOGGLE='P', MARK='B', EDIT='Ctrl+E', RESUME='F9', SMALL_FORWARD='L',
                       SAVE='Ctrl+Return', CANCEL_START='C', RATE_6='2', LIST='Ctrl+L')
        def change():
            d = APP.activeModalWidget()
            d.tabs.setCurrentIndex(1)
            for code, key in changes.items():
                d.assign(code, key)
            d.save()
        QTimer.singleShot(60, change)
        w.show_settings()
        w.activateWindow()
        wait(lambda: w.isActiveWindow() and w.video.hasFocus())
        self.assertIn('P', w.play_button.toolTip())
        self.assertEqual(w.home.caps[2].text(), 'B')
        self.assertIn('Ctrl+E', w.video.toolTip())
        def key(k, mods=Qt.NoModifier):
            QTest.keyClick(APP.focusWidget(), k, mods)
        key(Qt.Key_Space)
        key(Qt.Key_M)
        self.assertFalse(w.engine.playing)
        self.assertIsNone(w.loop.start)
        key(Qt.Key_P)
        self.assertTrue(w.engine.playing)
        key(Qt.Key_P)
        key(Qt.Key_2)
        wait(lambda: w.engine.rate == 2)
        key(Qt.Key_B)
        self.assertIn('B', w.loop_status.text())
        key(Qt.Key_C)
        self.assertIsNone(w.loop.start)
        key(Qt.Key_B)
        key(Qt.Key_L)
        wait(lambda: not w.engine.seeking)
        key(Qt.Key_B)
        wait(lambda: w.annotation.hasFocus() and not w.engine.seeking)
        w.engine.set_playing(False)
        QTest.keyClicks(w.annotation, 'pb2l ')
        self.assertEqual(w.annotation.toPlainText(), 'pb2l ')
        self.assertFalse(w.engine.playing)
        self.assertIn('Ctrl+E', w.keyboard_hint.text())
        key(Qt.Key_F6)
        self.assertTrue(w.annotation.hasFocus())
        APP.sendEvent(w.annotation, QInputMethodEvent('拼音', []))
        key(Qt.Key_F9)
        self.assertIsNotNone(w.loop.interval)
        APP.sendEvent(w.annotation, QInputMethodEvent('', []))
        key(Qt.Key_Return, Qt.ControlModifier)
        self.assertIsNotNone(w.selected_round)
        self.assertFalse(w.dirty)
        key(Qt.Key_E, Qt.ControlModifier)
        self.assertTrue(w.video.hasFocus())
        key(Qt.Key_F9)
        self.assertTrue(w.engine.playing)
        self.assertIsNone(w.loop.interval)
        key(Qt.Key_L, Qt.ControlModifier)
        self.assertEqual(w.mode, 'list')
        key(Qt.Key_Escape)
        self.assertEqual(w.mode, 'watch')

    def test_record_escape_keypad_and_modifiers(self):
        d = self.dialog()
        self.record(d, 'COLLAPSE', Qt.Key_F3)
        self.record(d, 'CANCEL_START', Qt.Key_Escape)
        self.assertTrue(d.isVisible())
        self.assertEqual(d.keys['CANCEL_START'], 'Esc')
        self.record(d, 'EDIT', Qt.Key_F4)
        self.record(d, 'RATE_3', Qt.Key_1, Qt.KeypadModifier)
        self.assertEqual(d.keys['RATE_3'], 'Num+1')
        self.assertNotEqual(d.keys['RATE_3'], portable(QKeyEvent(QEvent.KeyPress, Qt.Key_1, Qt.NoModifier)))
        d.save()
        self.assertEqual(Settings(self.path).shortcuts['EDIT'], 'F4')
