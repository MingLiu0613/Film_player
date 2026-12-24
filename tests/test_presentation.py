"""Presentation geometry only; constructed state is not media evidence."""
import sys
import unittest
import uuid
from pathlib import Path

from PySide6.QtCore import QEvent, QPoint, QTimer, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QPushButton, QComboBox, QMessageBox

from player.engine import Source
from player.library import Store, Round
from player.settings import Settings
from player.ui import Window, JumpDialog
from player.game_dialog import GameDialog
from test_playback import APP


class PresentationTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path('.local/presentation-tests') / uuid.uuid4().hex
        self.directory.mkdir(parents=True)
        self.store = Store(self.directory / 'library.sqlite3')
        self.window = Window(store=self.store, settings=Settings(self.directory / 'settings.json'))

    def tearDown(self):
        self.window.annotation.setPlainText(self.window.saved_text)
        self.window.close()
        self.window.deleteLater()
        APP.sendPostedEvents(None, QEvent.DeferredDelete)
        APP.processEvents()

    def populate(self):
        name = '主队对客队季后赛第七场完整比赛中文超长名称' * 4
        gid = self.store.create(name=name)
        filename = '季后赛录像中文超长文件名_' * 8 + '.mkv'
        identity = dict(name=filename, sha256='a' * 64, size=1,
                        locator=str((self.directory / filename).resolve()))
        sid = self.store.link(gid, identity, 7_200_000_000)
        for index in range(20):
            self.store.save_round(gid, sid, Round(600_123_000 + index * 20_000_000,
                                                 612_987_000 + index * 20_000_000,
                                                 '中文分析\n第二行'))
        w = self.window
        w.game_id, w.source_id, w.record = gid, sid, self.store.load(gid)
        w.engine.source = Source(Path(identity['locator']), filename)
        w.loop.interval = (600_123_000, 612_987_000)
        w.loop.message = '循环中 · M 开始新回合'
        w.set_draft(Round(600_123_000, 612_987_000, '中文分析\n第二行'))
        w.refresh()
        w.show_mode('edit')

    def test_minimum_window_long_game_list_draft_and_loop_remain_640_by_420(self):
        self.populate()
        w = self.window
        w.resize(640, 420)
        w.show()
        QTest.qWait(360)
        APP.processEvents()
        print(f'presentation requested=640x420 actual={w.width()}x{w.height()} '
              f'minimumHint={w.minimumSizeHint().width()}x{w.minimumSizeHint().height()}', flush=True)
        content = w.splitter.widget(0)
        print(f'content={content.geometry().getRect()} sidebar={w.review_panel.geometry().getRect()} '
              f'game_button={w.game_button.geometry().getRect()}', flush=True)
        self.assertEqual((w.width(), w.height()), (640, 420),
                         'long game/list/draft/loop must not increase minimum window size')
        self.assertLessEqual(w.minimumSizeHint().width(), 640,
                             'layout minimum must support the declared 640px minimum')
        for widget in (w.open_button, w.game_button, w.open_game_button, w.settings_button,
                       w.time, w.speed, w.timeline, w.annotation, w.save_button, w.exit_loop):
            with self.subTest(widget=widget.accessibleName() or widget.objectName() or type(widget).__name__):
                self.assertTrue(widget.isVisible())
                point = widget.mapTo(w, QPoint(0, 0))
                self.assertGreater(widget.width(), 0)
                self.assertGreater(widget.height(), 0)
                self.assertTrue(w.rect().contains(point))
                self.assertTrue(w.rect().contains(point + QPoint(widget.width()-1, widget.height()-1)))

    def test_both_sizes_keep_sidebar_controls_and_millisecond_labels_visible(self):
        self.populate()
        w = self.window
        for width, height in ((1100, 740), (640, 420)):
            with self.subTest(size=(width, height)):
                w.resize(width, height)
                w.show()
                QTest.qWait(360)
                w.refresh()
                APP.processEvents()
                self.assertEqual((w.width(), w.height()), (width, height))
                self.assertIn('00:10:00.123', w.interval_label.text())
                self.assertIn('00:10:12.987', w.interval_label.text())
                self.assertEqual(w.title.toolTip(), w.engine.source.name)
                self.assertLessEqual(w.title.fontMetrics().horizontalAdvance(w.title.text()),
                                     w.title.width(), 'elided title must fit its actual display font')
                self.assertTrue(w.title.text().endswith('.mkv'))
                self.assertFalse(w.round_list.isVisible())
                self.assertTrue(w.annotation.hasFocus() or w.mode == 'edit')
                for control in (w.open_button, w.game_button, w.open_game_button, w.settings_button,
                                w.timeline, w.time, w.speed, w.interval_label,
                                w.annotation, w.save_button, w.exit_loop):
                    self.assertTrue(control.isVisible())
                    self.assertTrue(control.parentWidget().rect().contains(control.geometry()),
                                    f'{type(control).__name__} clipped by parent at {width}x{height}')
                buttons = (w.open_button, w.game_button, w.open_game_button, w.settings_button)
                for first, second in zip(buttons, buttons[1:]):
                    self.assertFalse(first.geometry().intersects(second.geometry()))
                self.assertGreaterEqual(w.time.width(), w.time.fontMetrics().horizontalAdvance(w.time.text()))

                w.list_button.click()
                QTest.qWait(220)
                self.assertTrue(w.round_list.isVisible())
                self.assertFalse(w.annotation.isVisible())
                self.assertTrue(w.round_list.parentWidget().rect().contains(w.round_list.geometry()))
                self.assertGreater(w.round_list.verticalScrollBar().maximum(), 0)
                w.edit_button.click()
                QTest.qWait(220)
                self.assertTrue(w.annotation.isVisible())

    @unittest.skipIf(sys.platform == 'darwin', 'macOS keeps its platform window controls')
    def test_chrome_tracks_window_state_and_respects_dirty_close(self):
        w = self.window
        w.show()
        self.assertTrue(w.home.isVisible())
        self.assertFalse(w.timeline.isVisible())
        w.bar.maximize.click()
        QTest.qWait(100)
        self.assertTrue(w.isMaximized())
        self.assertEqual(w.bar.maximize.symbol, 'restore')
        w.bar.maximize.click()
        self.assertFalse(w.isMaximized())
        w.bar.minimize.click()
        self.assertTrue(w.isMinimized())
        w.showNormal()
        self.populate()
        w.annotation.setPlainText('保留草稿')
        w.ask_unsaved = lambda: 'cancel'
        w.bar.close_button.click()
        self.assertTrue(w.isVisible())
        self.assertEqual(w.annotation.toPlainText(), '保留草稿')

    def test_dialogs_long_game_and_invalid_feedback_fit_compact_window(self):
        self.populate()
        self.window.show()
        game = GameDialog(self.store, self.window.game_id, self.window)
        try:
            game.resize(400, game.sizeHint().height())
            game.show()
            QTest.qWait(60)
            print(f'game dialog actual={game.width()}x{game.height()}', flush=True)
            self.assertLessEqual(game.width(), 640, 'long game name must not force a wide dialog')
            game.choice.setCurrentIndex(game.choice.findData('new'))
            game.save()
            self.assertIn('名称', game.feedback.text())
            self.assertTrue(game.isVisible())
            for field in game.fields.values():
                self.assertTrue(game.rect().contains(field.geometry()))
        finally:
            game.reject()
        jump = JumpDialog(self.window.settings, self.window)
        try:
            jump.show()
            jump.small.setText('0')
            jump.large.setText('文字')
            jump.save()
            APP.processEvents()
            self.assertIn('正整数', jump.feedback.text())
            self.assertTrue(jump.rect().contains(jump.feedback.geometry()))
            for button in jump.findChildren(QPushButton):
                self.assertTrue(button.isVisible())
                self.assertTrue(button.parentWidget().rect().contains(button.geometry()))
        finally:
            jump.reject()

    def test_real_open_game_and_unsaved_dialogs_cancel_without_mutation(self):
        self.populate()
        w = self.window
        w.show()
        observations = []
        def cancel_modal():
            modal = APP.activeModalWidget()
            if modal is not None:
                observations.append((modal.windowTitle(), modal.width(), modal.height()))
                if isinstance(modal, QMessageBox):
                    modal.button(QMessageBox.Cancel).click()
                else:
                    modal.reject()
        QTimer.singleShot(60, cancel_modal)
        w.choose_game()
        self.assertEqual(observations[0][0], '打开比赛')
        self.assertLessEqual(observations[0][1], 640)
        w.annotation.setPlainText('修改中的中文草稿')
        QTimer.singleShot(60, cancel_modal)
        self.assertFalse(w.guard_changes())
        self.assertEqual(w.annotation.toPlainText(), '修改中的中文草稿')
        self.assertEqual(observations[1][0], '分析尚未保存')
        self.assertLessEqual(observations[1][1], 640)


if __name__ == '__main__':
    unittest.main()
