"""features/playback.feature: audio follows the system default output.

Real Engine, media and physical audio devices. Only the OS device-change
notification is emitted by the test, without changing the user's settings.
"""
import unittest
from unittest.mock import patch

from PySide6.QtCore import QEvent
from PySide6.QtMultimedia import QMediaDevices, QVideoSink
from PySide6.QtTest import QTest

from player.engine import Engine
from test_playback import APP, SAMPLES, wait


class AudioTests(unittest.TestCase):
    def test_default_output_change_preserves_playback(self):
        default = QMediaDevices.defaultAudioOutput()
        alternatives = [d for d in QMediaDevices.audioOutputs() if d.id() != default.id()]
        if default.isNull() or not alternatives:
            self.skipTest('Audio routing regression requires two output devices')
        devices = QMediaDevices()
        sink = QVideoSink()
        with patch('player.engine.QMediaDevices', return_value=devices, create=True):
            engine = Engine(sink)
        try:
            for container in ('mp4', 'mkv'):
                path = SAMPLES / f'h264-aac.{container}'
                self.assertTrue(path.is_file(), 'Generate media fixtures first')
                engine.open(path)
                wait(lambda: engine.ready or bool(engine.error))
                self.assertFalse(engine.error)
                self.assertTrue(engine.media.hasAudio())
                engine.seek_absolute(6000000)
                wait(lambda: not engine.seeking)
                engine.set_rate(2)
                for playing in (False, True):
                    with self.subTest(container=container, playing=playing):
                        engine.set_playing(playing)
                        if playing:
                            before = engine.presented_position_us
                            wait(lambda: engine.presented_position_us > before + 200000)
                        # Model an output captured before the default changed.
                        engine.audio.setDevice(alternatives[0])
                        engine.audio.setVolume(.4)
                        engine.audio.setMuted(True)
                        source, position = engine.source, engine.position_us
                        devices.audioOutputsChanged.emit()
                        APP.processEvents()
                        self.assertEqual(engine.audio.device().id(), default.id())
                        self.assertEqual(engine.source, source)
                        self.assertEqual(engine.playing, playing)
                        self.assertEqual(engine.rate, 2)
                        self.assertAlmostEqual(engine.audio.volume(), .4, places=5)
                        self.assertTrue(engine.audio.isMuted())
                        if playing:
                            wait(lambda: engine.presented_position_us > position + 200000)
                        else:
                            QTest.qWait(100)
                            self.assertAlmostEqual(engine.position_us, position, delta=1000)
                        engine.audio.setMuted(False)
                        engine.audio.setVolume(1)
                # An unrelated device event must leave the selected default alone.
                changes = []
                engine.audio.deviceChanged.connect(lambda: changes.append(True))
                devices.audioOutputsChanged.emit()
                self.assertFalse(changes)
        finally:
            engine.close()
            engine.deleteLater()
            APP.sendPostedEvents(None, QEvent.DeferredDelete)
            APP.processEvents()


if __name__ == '__main__':
    unittest.main()
