import sqlite3
import unittest
import uuid
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from PySide6.QtCore import Qt, QEvent, QTimer
from PySide6.QtTest import QTest
from player.ui import Window
from player.library import Store, Round, LibraryError
from player.identity import identify
from test_playback import APP, wait, SAMPLES


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        self.path = Path('.local/library-tests') / f'{uuid.uuid4().hex}.sqlite3'
        self.store = Store(self.path)
        self.gid = self.store.create(name='同一场比赛')
        self.window = Window(store=self.store)
        self.window.show()
        self.window.activateWindow()
        self.window.video.setFocus()
        QTest.qWait(60)

    def tearDown(self):
        if hasattr(self.window, 'annotation'):
            self.window.annotation.setPlainText(self.window.saved_text)
        self.window.close()
        self.window.deleteLater()
        APP.sendPostedEvents(None, QEvent.DeferredDelete)

    def draft(self, a=10, b=12, game=True):
        self.window.open_video(SAMPLES / 'h264-aac.mkv', self.gid if game else None)
        wait(lambda: self.window.engine.ready and (not game or bool(self.window.source_id)))
        self.window.engine.seek_absolute(a * 1000000)
        wait(lambda: not self.window.engine.seeking)
        self.window.loop.mark()
        self.window.engine.seek_absolute(b * 1000000)
        wait(lambda: not self.window.engine.seeking)
        self.window.loop.mark()
        self.window.engine.set_playing(False)

    def test_long_text_atomic_save_restart_update_and_empty_round(self):
        self.draft()
        self.assertEqual(self.store.load(self.gid).data['sources'][0]['rounds'], [])
        text = ('长篇分析，保留空行。\n第二行。\n\n' * 6000) + '末行'
        self.window.annotation.setPlainText(text)
        self.assertTrue(self.window.save_annotation())
        sid = self.window.source_id
        source = Store.source(Store(self.path).load(self.gid).data, sid)
        self.assertEqual(source['rounds'][0], dict(start_time=10000000, end_time=12000000, annotate=text))
        self.window.annotation.setPlainText('更新\n原回合')
        self.assertTrue(self.window.save_annotation())
        self.assertEqual(len(self.store.load(self.gid).data['sources'][0]['rounds']), 1)
        self.window.open_round(self.gid, sid, 0)
        wait(lambda: self.window.loop.interval is not None)
        self.assertEqual(self.window.annotation.toPlainText(), '更新\n原回合')
        self.window.annotation.clear()
        self.assertTrue(self.window.save_annotation())

    def test_cancel_association_and_leave_guards_preserve_draft(self):
        self.draft(game=False)
        self.window.annotation.setPlainText('尚未保存')
        with patch.object(self.window, 'associate_game', return_value=False):
            self.assertFalse(self.window.save_annotation())
        self.assertEqual(self.window.annotation.toPlainText(), '尚未保存')
        old = self.window.draft
        with patch.object(self.window, 'ask_unsaved', return_value='cancel'):
            self.assertFalse(self.window.open_video(SAMPLES / 'h264-silent.mp4'))
            self.assertFalse(self.window.close())
            self.window.actions.dispatch(__import__('player.actions', fromlist=['Action']).Action.MARK)
        self.assertEqual(old, self.window.draft)
        with patch.object(self.window, 'ask_unsaved', return_value='discard'):
            self.assertTrue(self.window.open_video(SAMPLES / 'h264-silent.mp4'))
        self.assertIsNone(self.window.draft)

    def test_text_keyboard_priority_and_real_write_failure_retains_text(self):
        self.draft()
        self.window.engine.set_playing(True)
        self.window.annotation.setFocus()
        QTest.keyClicks(self.window.annotation, 'm[] ')
        self.assertIsNotNone(self.window.loop.interval)
        self.assertEqual(self.window.engine.rate, 1)
        self.assertTrue(self.window.engine.playing)
        saved_path = self.store.path
        self.store.path = saved_path / 'not-a-database'
        try:
            self.assertFalse(self.window.save_annotation())
            self.assertEqual(self.window.annotation.toPlainText(), 'm[] ')
            self.assertIsNotNone(self.window.draft)
        finally:
            self.store.path = saved_path
        self.assertTrue(self.window.save_annotation())
        self.window.annotation.setPlainText('关闭前保存')
        with patch.object(self.window, 'ask_unsaved', return_value='save'):
            self.assertTrue(self.window.close())
        self.assertEqual(self.store.load(self.gid).data['sources'][0]['rounds'][0]['annotate'], '关闭前保存')

    def test_missing_source_text_survives_and_relink_checks_full_identity(self):
        self.draft()
        self.window.annotation.setPlainText('文件缺失仍能编辑')
        self.assertTrue(self.window.save_annotation())
        sid = self.window.source_id
        # Move a copied fixture, never the user's game file.
        identity = identify(SAMPLES / 'h264-aac.mkv')
        missing = dict(identity, locator=str(Path('.local/missing-source.mkv').resolve()))
        self.store.relink(self.gid, sid, missing)
        self.window.open_round(self.gid, sid, 0)
        self.assertEqual(self.window.annotation.toPlainText(), '文件缺失仍能编辑')
        self.window.annotation.setPlainText('离线更新')
        self.assertTrue(self.window.save_annotation())
        with self.assertRaises(LibraryError):
            self.store.relink(self.gid, sid, identify(SAMPLES / 'h264-silent.mp4'))
        self.store.relink(self.gid, sid, identity)
        self.window.open_round(self.gid, sid, 0)
        wait(lambda: self.window.loop.interval is not None)
        self.assertEqual(self.window.annotation.toPlainText(), '离线更新')

    def test_stale_revision_and_transaction_failure_do_not_overwrite(self):
        self.draft()
        self.window.annotation.setPlainText('原文')
        self.assertTrue(self.window.save_annotation())
        source_id = self.window.source_id
        old_revision = self.window.draft_revision
        self.store.edit_metadata(self.gid, name='另一处已更新')
        self.window.annotation.setPlainText('未覆盖的草稿')
        self.assertFalse(self.window.save_annotation())
        self.assertEqual(self.window.annotation.toPlainText(), '未覆盖的草稿')
        self.assertEqual(self.window.draft_revision, old_revision)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TRIGGER deny_save BEFORE UPDATE ON games BEGIN SELECT RAISE(ABORT, 'test disk failure'); END")
        with self.assertRaises(LibraryError):
            self.store.save_round(self.gid, source_id, Round(1000000, 2000000, '不得落库'))
        record = self.store.load(self.gid)
        self.assertEqual(Store.source(record.data, source_id)['rounds'][0]['annotate'], '原文')

    def test_first_save_association_dialog_keeps_text_and_saves_after_hash(self):
        self.draft(game=False)
        self.window.annotation.setPlainText('先写分析\n再关联比赛')
        def choose_existing():
            dialog = APP.activeModalWidget()
            dialog.choice.setCurrentIndex(dialog.choice.findData(self.gid))
            dialog.save()
        QTimer.singleShot(30, choose_existing)
        self.window.save_annotation()
        wait(lambda: self.window.selected_round is not None)
        self.assertEqual(self.window.game_id, self.gid)
        self.assertFalse(self.window.dirty)
        self.assertEqual(self.store.load(self.gid).data['sources'][0]['rounds'][0]['annotate'], '先写分析\n再关联比赛')

    def test_changing_association_after_reopening_round_links_new_game(self):
        self.draft()
        self.window.annotation.setPlainText('原比赛回合')
        self.assertTrue(self.window.save_annotation())
        sid = self.window.source_id
        self.window.engine.close()
        self.window.open_round(self.gid, sid, 0)
        wait(lambda: self.window._opening_saved is None)
        other = self.store.create(name='另一场比赛')
        def choose_other():
            dialog = APP.activeModalWidget()
            if hasattr(dialog, 'choice'):
                dialog.choice.setCurrentIndex(dialog.choice.findData(other))
                dialog.save()
            elif dialog:
                dialog.reject()
        def stop_waiting_dialog():
            dialog = APP.activeModalWidget()
            if dialog:
                dialog.reject()
        self.assertFalse(self.window.dirty)
        timeout = QTimer(self.window)
        timeout.setSingleShot(True)
        timeout.timeout.connect(stop_waiting_dialog)
        timeout.start(2500)
        QTimer.singleShot(30, choose_other)
        try:
            self.assertTrue(self.window.associate_game())
        finally:
            timeout.stop()
        wait(lambda: self.window.source_id is not None)
        self.assertEqual(self.window.game_id, other)
        self.assertEqual(self.store.load(other).data['sources'][0]['rounds'], [])
        self.assertEqual(self.store.load(self.gid).data['sources'][0]['rounds'][0]['annotate'], '原比赛回合')


if __name__ == '__main__':
    unittest.main()
