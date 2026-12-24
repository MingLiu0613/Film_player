"""features/seeking.feature: native keyboard and real decoder integration."""
import json
import subprocess
import sys
import unittest
import uuid
from pathlib import Path
from PySide6.QtCore import Qt, QEvent
from PySide6.QtGui import QInputMethodEvent
from PySide6.QtTest import QTest
from player.settings import Settings
from player.ui import Window, JumpDialog
from test_playback import APP, wait, SAMPLES


class SeekingTests(unittest.TestCase):
    def setUp(self):
        self.path = Path('.local/test-settings') / f'{uuid.uuid4().hex}.json'
        self.settings = Settings(self.path)
        self.window = Window(self.settings)
        self.window.show()
        self.window.activateWindow()
        self.window.video.setFocus()
        QTest.qWait(80)
        self.engine = self.window.engine
        if not (SAMPLES / 'h264-aac.mkv').exists():
            self.skipTest('Generate media fixtures first')
        self.engine.open(SAMPLES / 'h264-aac.mkv')
        wait(lambda: self.engine.ready)

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()
        APP.sendPostedEvents(None, QEvent.DeferredDelete)
        APP.processEvents()

    def at(self, seconds):
        self.engine.seek_absolute(seconds * 1000000)
        wait(lambda: abs(self.engine.presented_position_us - seconds * 1000000) < 100000)
        QTest.qWait(60)

    def test_exact_chords_and_rapid_accumulation(self):
        self.settings.update('3', '20')
        self.at(60)
        for key, modifier, seconds in ((Qt.Key_Right, Qt.NoModifier, 63),
                                       (Qt.Key_Right, Qt.ShiftModifier, 83),
                                       (Qt.Key_Left, Qt.NoModifier, 80),
                                       (Qt.Key_Left, Qt.ShiftModifier, 60)):
            QTest.keyClick(self.window.video, key, modifier)
            self.assertEqual(self.engine.position_us, seconds * 1000000)
            wait(lambda: abs(self.engine.presented_position_us - seconds * 1000000) < 100000)
            self.assertFalse(self.engine.playing)
        for _ in range(3):
            QTest.keyClick(self.window.video, Qt.Key_Right)
        self.assertEqual(self.engine.position_us, 69000000)
        wait(lambda: abs(self.engine.presented_position_us - 69000000) < 100000)
        # Additional modifiers must not be partially matched.
        QTest.keyClick(self.window.video, Qt.Key_Right, Qt.ControlModifier | Qt.ShiftModifier)
        self.assertEqual(self.engine.position_us, 69000000)

    def test_clamping_and_playing_state(self):
        self.at(1)
        QTest.keyClick(self.window.video, Qt.Key_Left, Qt.ShiftModifier)
        self.assertEqual(self.engine.position_us, 0)
        wait(lambda: self.engine.presented_position_us < 100000)
        self.assertFalse(self.engine.playing)
        self.at(129)
        QTest.keyClick(self.window.video, Qt.Key_Right, Qt.ShiftModifier)
        self.assertLessEqual(self.engine.position_us, self.engine.duration_us)
        self.assertFalse(self.engine.playing)
        self.at(60)
        self.engine.set_playing(True)
        QTest.keyClick(self.window.video, Qt.Key_Right)
        self.assertTrue(self.engine.playing)
        wait(lambda: self.engine.presented_position_us >= 65000000)

    def test_settings_defaults_restart_invalid_and_write_failure(self):
        self.assertEqual((self.settings.small_seconds, self.settings.large_seconds), (5, 30))
        self.assertEqual(self.settings.update('3', '20'), [])
        loaded = Settings(self.path)
        self.assertEqual((loaded.small_seconds, loaded.large_seconds), (3, 20))
        restarted = subprocess.check_output([
            sys.executable, '-c',
            'import sys; from player.settings import Settings; s=Settings(sys.argv[1]); print(s.small_seconds,s.large_seconds)',
            str(self.path)], text=True)
        self.assertEqual(restarted.strip(), '3 20')
        for invalid in ('0', '-2', '2.5', 'abc', ''):
            self.assertTrue(loaded.update(invalid, '20'))
            self.assertEqual(loaded.small_seconds, 3)
        self.assertTrue(loaded.update('7', '-1'))
        self.assertEqual((loaded.small_seconds, loaded.large_seconds), (7, 20))
        self.assertEqual(set(json.loads(self.path.read_text())), {'small_seconds', 'large_seconds'})
        # A file cannot serve as the settings parent directory; no permission mocks.
        failed = Settings(self.path / 'cannot-write.json')
        self.assertTrue(failed.update('3', '20'))
        self.assertEqual((failed.small_seconds, failed.large_seconds), (5, 30))
        self.path.write_text('{broken', encoding='utf-8')
        recovered = Settings(self.path)
        self.assertEqual((recovered.small_seconds, recovered.large_seconds), (5, 30))
        self.assertTrue(recovered.warning)

    def test_settings_dialog_and_ime_have_priority(self):
        self.at(60)
        dialog = JumpDialog(self.settings, self.window)
        dialog.setModal(True)
        dialog.show()
        dialog.small.setFocus()
        QTest.qWait(60)
        for key, modifier in ((Qt.Key_Right, Qt.NoModifier), (Qt.Key_Left, Qt.ShiftModifier),
                              (Qt.Key_Space, Qt.NoModifier)):
            QTest.keyClick(dialog.small, key, modifier)
        self.assertEqual(self.engine.position_us, 60000000)
        self.assertFalse(self.engine.playing)
        dialog.small.setText('0')
        dialog.save()
        self.assertTrue(dialog.isVisible())
        self.assertIn('正整数', dialog.feedback.text())
        dialog.reject()
        self.window.activateWindow()
        self.window.video.setFocus()
        QTest.qWait(50)
        APP.sendEvent(self.window.video, QInputMethodEvent('拼音', []))
        QTest.keyClick(self.window.video, Qt.Key_Right)
        self.assertEqual(self.engine.position_us, 60000000)
        APP.sendEvent(self.window.video, QInputMethodEvent('', []))

    def test_tail_and_same_position_seek_settle(self):
        self.at(60)
        self.engine.seek_absolute(60000000)
        wait(lambda: not self.engine.seeking, seconds=3)
        self.engine.seek_absolute(self.engine.duration_us)
        wait(lambda: not self.engine.seeking, seconds=3)
        self.assertFalse(self.engine.playing)
        self.engine.set_playing(True)
        wait(lambda: 0 < self.engine.presented_position_us < 1000000)
        self.assertTrue(self.engine.playing)

    def test_exact_paused_frame_needs_no_second_decode(self):
        self.at(60)
        self.assertEqual(self.engine.presented_position_us, 60000000)
        self.engine.seek_absolute(60000000, immediate=True)
        self.assertFalse(self.engine.seeking)
        self.window.loop.mark()
        self.assertEqual(self.window.loop.start, 60000000)


if __name__ == '__main__':
    unittest.main()
