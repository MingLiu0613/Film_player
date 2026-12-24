"""Capture constructed presentation states using Qt, never desktop automation."""
import datetime
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tests'))

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import QMessageBox
from PySide6.QtTest import QTest
from player.ui import JumpDialog
from player.game_dialog import GameDialog
from test_presentation import PresentationTests, APP


def main():
    stamp = datetime.datetime.now().strftime('%Y_%m_%d-%H_%M_%S')
    target = ROOT / '.local' / 'ui-qa' / stamp
    target.mkdir(parents=True)
    fixture = PresentationTests()
    fixture.setUp()
    window = fixture.window
    captures = []

    def capture(widget, name):
        APP.processEvents()
        QTest.qWait(340)
        if widget is window:
            # Constructed states do not emit media refresh signals. Recompute
            # display text after the layout has settled, as the UI tests do.
            window.refresh()
            APP.processEvents()
        path = target / f'{name}.png'
        if not widget.grab().save(str(path)):
            raise RuntimeError('Qt screenshot save failed')
        captures.append(dict(file=path.name, width=widget.width(), height=widget.height()))

    def modal_capture(name):
        dialog = APP.activeModalWidget()
        if dialog is None:
            raise RuntimeError('Expected real modal dialog')
        capture(dialog, name)
        if isinstance(dialog, QMessageBox):
            dialog.button(QMessageBox.Cancel).click()
        else:
            dialog.reject()

    try:
        window.show()
        capture(window, '01-empty-1100')
        fixture.populate()
        window.resize(1100, 740)
        window.refresh()
        window.annotation.setFocus()
        capture(window, '02-list-draft-1100')
        window.resize(640, 420)
        QTest.qWait(80)
        window.refresh()
        window.annotation.setFocus()
        capture(window, '03-list-draft-640')
        window.list_button.click()
        window.round_list.setCurrentRow(1)
        window.round_list.setFocus()
        capture(window, '04-list-selection-focus')
        window.edit_button.click()
        # Enable the real combo solely to inspect its popup drawing in this
        # constructed, unloaded state. This is not playback evidence.
        window.speed.setEnabled(True)
        window.speed.showPopup()
        capture(window.speed.view().window(), '05-speed-popup')
        window.speed.hidePopup()
        window.selected_round = (window.game_id, window.source_id, 0)
        window.notice = '原录像缺失。分析已保留，请重新定位原录像的完整副本。'
        window.refresh()
        capture(window, '06-missing-source-feedback')
        jump = JumpDialog(window.settings, window)
        jump.show()
        capture(jump, '07a-jump-initial')
        for index, name in [(1, '07b-shortcuts'), (0, '07c-jump-return')]:
            QTest.mouseClick(jump.tabs, Qt.LeftButton, pos=jump.tabs.tabRect(index).center())
            jump.tabs.slide.pause()
            jump.tabs.slide.setCurrentTime(16)
            capture(jump, name + '-16ms')
            jump.tabs.slide.resume()
            capture(jump, name)
        jump.small.setText('0')
        jump.large.setText('文字')
        jump.save()
        capture(jump, '07-jump-invalid')
        jump.reject()
        game = GameDialog(window.store, window.game_id, window)
        game.resize(400, game.sizeHint().height())
        game.show()
        capture(game, '08-game-long-name')
        game.choice.showPopup()
        capture(game.choice.view().window(), '09-game-popup')
        game.choice.hidePopup()
        game.choice.setCurrentIndex(game.choice.findData('new'))
        game.save()
        capture(game, '10-game-required-feedback')
        game.reject()
        QTimer.singleShot(80, lambda: modal_capture('11-open-game'))
        window.choose_game()
        window.annotation.setPlainText('未保存的中文分析\n第二行')
        QTimer.singleShot(80, lambda: modal_capture('12-unsaved'))
        window.guard_changes()
        manifest = dict(scope='constructed Qt presentation only; not media/business evidence',
                        platform=APP.platformName(), captures=captures)
        (target / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
        print(target.relative_to(ROOT).as_posix())
        print(f'{len(captures)} QWidget.grab captures; platform={APP.platformName()}')
    finally:
        fixture.tearDown()
    return 0


if __name__ == '__main__':
    sys.exit(main())
