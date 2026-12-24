import unittest
import uuid
from pathlib import Path
from unittest.mock import patch
from PySide6.QtCore import Qt, QEvent
from PySide6.QtTest import QTest
from player.ui import Window
from player.library import Store, Round
from player.identity import identify
from test_playback import APP, wait, SAMPLES


class RoundListTests(unittest.TestCase):
    def setUp(self):
        self.store = Store(Path('.local/library-tests') / f'{uuid.uuid4().hex}.sqlite3')
        self.gid = self.store.create(name='本场比赛')
        self.sid = self.store.link(self.gid, identify(SAMPLES / 'long-silent.mkv'), 3700000000)
        self.other = self.store.link(self.gid, identify(SAMPLES / 'h264-aac.mp4'), 130000000)
        for a, b, text in ((720, 732, '十二分钟'), (180, 192, '三分钟'), (720, 725, '同起点后保存')):
            self.store.save_round(self.gid, self.sid, Round(a * 1000000, b * 1000000, text))
        self.store.save_round(self.gid, self.other, Round(5000000, 8000000, '另一份源录像'))
        self.window = Window(store=self.store)
        self.window.show()
        self.window.open_game(self.gid)
        wait(lambda: self.window.loop.interval is not None)

    def tearDown(self):
        self.window.annotation.setPlainText(self.window.saved_text)
        self.window.close()
        self.window.deleteLater()
        APP.sendPostedEvents(None, QEvent.DeferredDelete)

    def rows(self):
        return [self.window.round_list.item(i) for i in range(self.window.round_list.count())
                if self.window.round_list.item(i).data(Qt.UserRole) is not None]

    def click(self, item):
        if self.window.mode != 'list':
            self.window.list_button.click()
            QTest.qWait(340)
        self.assertTrue(self.window.round_list.isVisible())
        self.window.round_list.scrollToItem(item)
        APP.processEvents()
        QTest.mouseClick(self.window.round_list.viewport(), Qt.LeftButton,
                         pos=self.window.round_list.visualItemRect(item).center())

    def test_sorted_groups_ties_and_click_updates_original(self):
        rows = self.rows()
        self.assertIn('00:03:00.000', rows[0].text())
        self.assertEqual([tuple(r.data(Qt.UserRole))[2] for r in rows], [1, 0, 2, 0])
        self.click(rows[0])
        wait(lambda: not self.window.engine.seeking)
        self.assertEqual(self.window.loop.interval, (180000000, 192000000))
        self.click(rows[1])
        wait(lambda: not self.window.engine.seeking)
        self.assertEqual(self.window.loop.interval, (720000000, 732000000))
        self.window.annotation.setPlainText('十二分钟补写\n第二行')
        self.assertTrue(self.window.save_annotation())
        record = Store(self.store.path).load(self.gid)
        self.assertEqual(len(Store.source(record.data, self.sid)['rounds']), 3)
        self.assertEqual(Store.source(record.data, self.sid)['rounds'][0]['annotate'], '十二分钟补写\n第二行')
        self.assertEqual(self.window.round_list.currentItem().data(Qt.UserRole), (self.gid, self.sid, 0))

    def test_cross_source_and_cancelled_switch_keep_selection_and_text(self):
        self.window.annotation.setPlainText('未保存修改')
        previous = self.window.selected_round
        with patch.object(self.window, 'ask_unsaved', return_value='cancel'):
            self.click(self.rows()[-1])
        self.assertEqual(self.window.selected_round, previous)
        self.assertEqual(self.window.round_list.currentItem().data(Qt.UserRole), previous)
        self.assertEqual(self.window.annotation.toPlainText(), '未保存修改')
        with patch.object(self.window, 'ask_unsaved', return_value='discard'):
            self.click(self.rows()[-1])
        wait(lambda: self.window.loop.interval == (5000000, 8000000))
        self.assertEqual(self.window.engine.source.path.name, 'h264-aac.mp4')
        self.assertEqual(self.window.annotation.toPlainText(), '另一份源录像')
        self.assertEqual(self.window.game_id, self.gid)

    def test_missing_source_preserves_all_list_rows_and_can_relink(self):
        original = identify(SAMPLES / 'long-silent.mkv')
        self.store.relink(self.gid, self.sid, dict(original, locator=str(Path('.local/no-file.mkv').resolve())))
        self.window.open_round(self.gid, self.sid, 0)
        self.assertEqual(len(self.rows()), 4)
        self.assertIn('十二分钟', self.window.annotation.toPlainText())
        self.assertTrue(self.window.relink_button.isVisible())
        self.assertTrue(self.window.relink_video(SAMPLES / 'h264-silent.mp4'))
        wait(lambda: not self.window._hashing)
        self.assertIn('不匹配', self.window.notice)
        self.assertEqual(len(self.rows()), 4)
        self.assertTrue(self.window.relink_video(SAMPLES / 'long-silent.mkv'))
        wait(lambda: self.window.loop.interval == (720000000, 732000000))
        self.assertEqual(len(self.rows()), 4)


if __name__ == '__main__':
    unittest.main()
