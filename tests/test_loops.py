import unittest
import uuid
from pathlib import Path
from PySide6.QtCore import Qt, QEvent
from PySide6.QtGui import QKeyEvent
from PySide6.QtTest import QTest
from player.ui import Window
from player.library import Store
from player.actions import Action
from test_playback import APP, wait, SAMPLES


class LoopTests(unittest.TestCase):
    def setUp(self):
        self.store = Store(Path('.local/library-tests') / f'{uuid.uuid4().hex}.sqlite3')
        self.window = Window(store=self.store)
        self.window.show()
        self.window.activateWindow()
        self.window.video.setFocus()
        QTest.qWait(70)
        self.engine = self.window.engine
        self.window.open_video(SAMPLES / 'h264-aac.mkv')
        wait(lambda: self.engine.ready)

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()
        APP.sendPostedEvents(None, QEvent.DeferredDelete)

    def at(self, seconds):
        self.engine.seek_absolute(int(seconds * 1000000))
        wait(lambda: not self.engine.seeking)

    def mark(self):
        QTest.keyClick(self.window.video, Qt.Key_M)

    def make_loop(self, a=10, b=12):
        self.at(a)
        self.mark()
        self.at(b)
        self.mark()
        wait(lambda: not self.engine.seeking)

    def test_marks_loop_repeats_and_does_not_persist(self):
        self.make_loop(1, 1.5)
        self.assertTrue(self.engine.playing)
        self.engine.set_rate(3)
        seen = []
        self.engine.changed.connect(lambda: seen.append(self.engine.presented_position_us))
        QTest.qWait(1300)
        self.assertGreater(sum(b < a - 200000 for a, b in zip(seen, seen[1:])), 1)
        self.assertEqual(self.store.games(), [])

    def test_jump_boundaries_all_four_actions_and_speed(self):
        self.make_loop(60, 72)
        self.engine.set_playing(False)
        self.engine.set_rate(2)
        for action, position in ((Action.SMALL_FORWARD, 70), (Action.LARGE_FORWARD, 70),
                                 (Action.SMALL_BACK, 62), (Action.LARGE_BACK, 62)):
            self.at(position)
            self.window.actions.dispatch(action)
            self.assertEqual(self.engine.position_us, 60000000)
            wait(lambda: not self.engine.seeking)
            self.assertIsNotNone(self.window.loop.interval)
            self.assertFalse(self.engine.playing)
            self.assertEqual(self.engine.rate, 2)
        self.window.actions.dispatch(Action.SMALL_BACK)
        self.assertEqual(self.engine.position_us, 60000000)

    def test_invalid_pending_repeat_and_source_reset(self):
        self.at(10)
        self.mark()
        original = self.window.loop.start
        self.mark()
        self.assertEqual(self.window.loop.start, original)
        self.assertIsNone(self.window.loop.interval)
        self.at(5)
        self.mark()
        self.assertEqual(self.window.loop.start, original)
        self.engine.seek_absolute(20000000)
        self.mark()
        self.assertIn('定位', self.window.loop.message)
        wait(lambda: not self.engine.seeking)
        APP.sendEvent(self.window.video, QKeyEvent(QEvent.KeyPress, Qt.Key_M, Qt.NoModifier, 'm', True, 1))
        self.assertIsNone(self.window.loop.interval)
        self.window.open_video(SAMPLES / 'h264-silent.mp4')
        self.assertIsNone(self.window.loop.start)
        self.assertIsNone(self.window.loop.interval)

    def test_scrub_outside_exits_but_inside_keeps_loop(self):
        self.make_loop()
        self.engine.set_playing(False)
        self.window.actions.dispatch(Action.SEEK, 11000000)
        self.assertIsNotNone(self.window.loop.interval)
        self.window.actions.dispatch(Action.SEEK, 30000000)
        self.assertIsNone(self.window.loop.interval)
        self.assertFalse(self.engine.playing)

    def test_long_recording_marks_preserve_integer_microseconds(self):
        if not (SAMPLES / 'long-silent.mkv').exists():
            self.skipTest('Generate the long timestamp fixture')
        self.window.open_video(SAMPLES / 'long-silent.mkv')
        wait(lambda: self.engine.ready)
        self.make_loop(3600, 3602)
        self.assertEqual(self.window.draft.start_time, 3600000000)
        self.assertEqual(self.window.draft.end_time, 3602000000)


if __name__ == '__main__':
    unittest.main()
