import uuid
import unittest
from pathlib import Path
from PySide6.QtCore import QEvent
from player.ui import Window
from player.game_dialog import GameDialog
from player.library import Store
from test_playback import APP, wait, SAMPLES


class GameTests(unittest.TestCase):
    def setUp(self):
        self.store = Store(Path('.local/library-tests') / f'{uuid.uuid4().hex}.sqlite3')
        self.window = Window(store=self.store)
        self.window.show()

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()
        APP.sendPostedEvents(None, QEvent.DeferredDelete)

    def test_association_keeps_playback_and_can_postpone(self):
        gid = self.store.create(name='比赛')
        self.window.open_video(SAMPLES / 'h264-aac.mkv', gid)
        wait(lambda: bool(self.window.source_id))
        self.assertEqual(self.window.game_id, gid)
        self.assertEqual(len(self.store.load(gid).data['sources']), 1)
        self.assertEqual(self.store.load(gid).data['sources'][0]['rounds'], [])
        self.window.engine.set_playing(True)
        self.assertTrue(self.window.engine.playing)
        self.window.open_video(SAMPLES / 'h264-silent.mp4')
        wait(lambda: self.window.engine.ready)
        self.assertIsNone(self.window.game_id)
        self.assertFalse(self.window.engine.playing)

    def test_game_dialog_requires_name_and_preserves_optional_fields(self):
        dialog = GameDialog(self.store, parent=self.window)
        dialog.choice.setCurrentIndex(dialog.choice.findData('new'))
        dialog.save()
        self.assertIn('名称', dialog.feedback.text())
        dialog.fields['name'].setText('主队 vs 客队')
        dialog.fields['date'].setText('2026-11-12')
        dialog.fields['competition'].setText('常规赛')
        dialog.save()
        self.assertEqual(self.store.load(dialog.game_id).data['competition'], '常规赛')


if __name__ == '__main__':
    unittest.main()
