"""Real Qt/FFmpeg integration tests, traceable to features/playback.feature."""
import os
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ['QT_MEDIA_BACKEND'] = 'ffmpeg'
os.environ['BASKETBALLFILM_LIBRARY'] = str(Path('.local/test-default-library.sqlite3').resolve())
from PySide6.QtCore import Qt, QEvent, QMetaObject, Q_ARG
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog
from player.ui import Window
from player.actions import Action

APP = QApplication.instance() or QApplication([])
SAMPLES = Path('.local/samples')


def wait(predicate, seconds=10):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        APP.processEvents()
        if predicate():
            return
        QTest.qWait(10)
    raise AssertionError('media condition timed out')


class PlaybackTests(unittest.TestCase):
    def setUp(self):
        self.window = Window()
        self.window.show()
        self.window.activateWindow()
        self.window.video.setFocus()
        QTest.qWait(100)
        self.engine = self.window.engine

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()
        APP.sendPostedEvents(None, QEvent.DeferredDelete)
        APP.processEvents()

    def open(self, name='h264-aac.mkv'):
        path = SAMPLES / name
        if not path.exists():
            self.skipTest('Generate fixtures with tools/make_samples.py')
        self.engine.open(path)
        wait(lambda: self.engine.ready or bool(self.engine.error))
        self.assertFalse(self.engine.error)

    @unittest.skipUnless(sys.platform == 'win32', 'Windows Qt plugin selection')
    def test_windows_uses_ffmpeg_plugin_for_video(self):
        import ctypes
        self.open('h264-silent.mp4')
        get_module = ctypes.windll.kernel32.GetModuleHandleW
        get_module.argtypes = [ctypes.c_wchar_p]
        get_module.restype = ctypes.c_void_p
        self.assertTrue(get_module('ffmpegmediaplugin.dll'), 'Qt did not load its FFmpeg backend')
        self.assertFalse(get_module('windowsmediaplugin.dll'), 'Qt fell back to Windows Media')

    def test_four_baseline_container_codec_combinations(self):
        for name in ('h264-aac.mp4', 'h264-silent.mp4', 'h264-aac.mkv', 'h264-silent.mkv'):
            with self.subTest(sample=name):
                self.open(name)
                self.assertFalse(self.engine.playing)
                self.assertGreater(self.engine.duration_us, 129000000)
                self.window.actions.dispatch(Action.TOGGLE)
                wait(lambda: self.engine.presented_position_us > 300000)
                self.assertTrue(self.engine.playing)
                self.window.actions.dispatch(Action.TOGGLE)
                self.assertFalse(self.engine.playing)

    def test_button_space_and_scrub_preserve_state(self):
        self.open()
        QTest.mouseClick(self.window.play_button, Qt.LeftButton)
        wait(lambda: self.engine.playing)
        self.window.video.setFocus()
        QTest.keyClick(self.window.video, Qt.Key_Space)
        self.assertFalse(self.engine.playing)
        QMetaObject.invokeMethod(self.window.timeline, 'setValue', Qt.QueuedConnection, Q_ARG(int, 750000))
        wait(lambda: self.window.timeline.value() == 750000)
        self.window.scrub()
        target = self.engine.duration_us * 3 // 4
        wait(lambda: abs(self.engine.presented_position_us - target) < 100000)
        self.assertFalse(self.engine.playing)
        self.assertIn('00:02:10', self.window.time.text())
        self.window.actions.dispatch(Action.TOGGLE)
        self.window.actions.dispatch(Action.SEEK, 10000000)
        wait(lambda: 9900000 <= self.engine.presented_position_us < 11500000)
        self.assertTrue(self.engine.playing)

    def test_bad_files_then_recover_and_cancel_dialog(self):
        folder = Path('.local/test-files')
        folder.mkdir(parents=True, exist_ok=True)
        for name, content in (('empty.mkv', b''), ('broken.mkv', b'not a video')):
            file = folder / name
            file.write_bytes(content)
            self.engine.open(file)
            wait(lambda: bool(self.engine.error))
            self.assertFalse(self.engine.ready)
            self.assertTrue(self.window.open_button.isEnabled())
        self.engine.open(folder / 'missing.mkv')
        self.assertIn('无法读取', self.engine.error)
        self.open()
        source = self.engine.source
        # Native dialog is a system boundary; only cancellation is substituted.
        with patch.object(QFileDialog, 'getOpenFileName', return_value=('', '')):
            self.window.choose_file()
        self.assertEqual(source, self.engine.source)

    def test_modified_space_is_not_playback(self):
        self.open()
        for modifier in (Qt.ShiftModifier, Qt.ControlModifier, Qt.AltModifier, Qt.MetaModifier):
            QTest.keyClick(self.window.video, Qt.Key_Space, modifier)
            self.assertFalse(self.engine.playing)

    def test_nonzero_video_start_uses_first_frame_as_origin(self):
        for name in ('offset.mkv', 'offset.mp4'):
            with self.subTest(sample=name):
                self.open(name)
                self.assertEqual(self.engine.presented_position_us, 0)
                self.assertEqual(self.engine.position_us, 0)
                self.assertEqual(self.engine.duration_us, 6000000)
                self.engine.seek_absolute(2000000)
                wait(lambda: not self.engine.seeking)
                self.assertAlmostEqual(self.engine.presented_position_us, 2000000, delta=40000)
                self.assertFalse(self.engine.playing)


if __name__ == '__main__':
    unittest.main()
