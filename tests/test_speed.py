"""features/speed.feature, including the user's literal six-chord acceptance."""
import unittest
import uuid
from pathlib import Path
from PySide6.QtCore import Qt, QEvent, QMetaObject, Q_ARG
from PySide6.QtGui import QInputMethodEvent, QKeyEvent
from PySide6.QtTest import QTest
from player.ui import Window, JumpDialog
from player.settings import Settings
from test_playback import APP, wait, SAMPLES

RATES = (.25, .5, .75, 1, 1.25, 1.5, 2, 3)


class SpeedTests(unittest.TestCase):
    def setUp(self):
        self.settings = Settings(Path('.local/test-settings') / f'{uuid.uuid4().hex}.json')
        self.settings.update('3', '20')
        self.window = Window(self.settings)
        self.window.show()
        self.window.activateWindow()
        self.window.video.setFocus()
        QTest.qWait(80)
        self.engine = self.window.engine

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()
        APP.sendPostedEvents(None, QEvent.DeferredDelete)
        APP.processEvents()

    def open(self, name='h264-aac.mkv'):
        if not (SAMPLES / name).exists():
            self.skipTest('Generate media fixtures first')
        self.engine.open(SAMPLES / name)
        wait(lambda: self.engine.ready)

    def at(self, seconds):
        self.engine.seek_absolute(seconds * 1000000)
        wait(lambda: not self.engine.seeking)
        self.assertAlmostEqual(self.engine.position_us / 1000000, seconds, delta=.05)

    def choose_rate(self, index):
        # The public activation signal represents a user choice. Programmatic
        # state synchronization must not dispatch another playback action.
        before = self.engine.rate
        QMetaObject.invokeMethod(self.window.speed, 'setCurrentIndex', Qt.QueuedConnection, Q_ARG(int, index))
        wait(lambda: self.window.speed.currentIndex() == index)
        self.assertEqual(self.engine.rate, before)
        self.window.speed.activated.emit(index)
        wait(lambda: self.engine.rate == RATES[index])
        self.window.video.setFocus()

    def test_literal_six_chord_combination_in_all_four_samples(self):
        for name in ('h264-aac.mkv', 'h264-silent.mkv', 'h264-aac.mp4', 'h264-silent.mp4'):
            with self.subTest(sample=name):
                self.open(name)
                self.at(60)
                for key, modifier, seconds, rate in (
                    (Qt.Key_BracketRight, Qt.NoModifier, 60, 1.25),
                    (Qt.Key_Right, Qt.NoModifier, 63, 1.25),
                    (Qt.Key_Right, Qt.ShiftModifier, 83, 1.25),
                    (Qt.Key_BracketLeft, Qt.NoModifier, 83, 1),
                    (Qt.Key_Left, Qt.NoModifier, 80, 1),
                    (Qt.Key_Left, Qt.ShiftModifier, 60, 1)):
                    QTest.keyClick(self.window.video, key, modifier)
                    self.assertEqual(self.engine.position_us, seconds * 1000000)
                    self.assertEqual(self.engine.rate, rate)
                    self.assertFalse(self.engine.playing)
                    wait(lambda: not self.engine.seeking)
                    self.assertAlmostEqual(self.engine.presented_position_us / 1000000, seconds, delta=.1)

    def test_eight_ui_rates_keyboard_limits_and_new_file_reset(self):
        self.open()
        self.at(60)
        for i, rate in enumerate(RATES):
            self.choose_rate(i)
            self.assertEqual(self.engine.rate, rate)
            self.assertEqual(self.engine.position_us, 60000000)
            self.assertFalse(self.engine.playing)
        for _ in range(12):
            QTest.keyClick(self.window.video, Qt.Key_BracketLeft)
        self.assertEqual(self.engine.rate, .25)
        for rate in RATES[1:]:
            QTest.keyClick(self.window.video, Qt.Key_BracketRight)
            self.assertEqual(self.engine.rate, rate)
            wait(lambda: self.window.speed.currentData() == rate)
            self.assertEqual(self.window.speed.currentData(), rate)
        QTest.keyClick(self.window.video, Qt.Key_BracketRight)
        self.assertEqual(self.engine.rate, 3)
        self.open('h264-silent.mp4')
        self.assertEqual(self.engine.rate, 1)
        self.assertFalse(self.engine.playing)

    def test_two_x_source_jump_and_scrub_preserve_playing_and_rate(self):
        self.open()
        self.at(60)
        self.choose_rate(6)
        self.engine.set_playing(True)
        before = self.engine.position_us
        QTest.keyClick(self.window.video, Qt.Key_Right)
        self.assertEqual(self.engine.position_us - before, 3000000)
        wait(lambda: self.engine.presented_position_us >= 63000000)
        self.assertTrue(self.engine.playing)
        self.assertEqual(self.engine.rate, 2)
        QMetaObject.invokeMethod(self.window.timeline, 'setValue', Qt.QueuedConnection, Q_ARG(int, 500000))
        wait(lambda: self.window.timeline.value() == 500000)
        self.window.scrub()
        wait(lambda: 64000000 <= self.engine.presented_position_us <= 67000000)
        self.assertTrue(self.engine.playing)
        self.assertEqual(self.engine.rate, 2)
        QTest.keyClick(self.window.video, Qt.Key_BracketRight)
        self.assertTrue(self.engine.playing)
        self.assertEqual(self.engine.rate, 3)

    def test_bracket_modifiers_ime_settings_and_repeat(self):
        self.open()
        for modifier in (Qt.ShiftModifier, Qt.ControlModifier, Qt.AltModifier, Qt.MetaModifier):
            QTest.keyClick(self.window.video, Qt.Key_BracketRight, modifier)
            self.assertEqual(self.engine.rate, 1)
        APP.sendEvent(self.window.video, QKeyEvent(QEvent.KeyPress, Qt.Key_BracketRight,
                                                  Qt.NoModifier, ']', True, 1))
        self.assertEqual(self.engine.rate, 1)
        APP.sendEvent(self.window.video, QInputMethodEvent('拼音', []))
        QTest.keyClick(self.window.video, Qt.Key_BracketRight)
        self.assertEqual(self.engine.rate, 1)
        APP.sendEvent(self.window.video, QInputMethodEvent('', []))
        dialog = JumpDialog(self.settings, self.window)
        dialog.setModal(True)
        dialog.show()
        dialog.small.setFocus()
        QTest.qWait(50)
        QTest.keyClick(dialog.small, Qt.Key_BracketRight)
        self.assertEqual(self.engine.rate, 1)
        dialog.reject()


if __name__ == '__main__':
    unittest.main()
