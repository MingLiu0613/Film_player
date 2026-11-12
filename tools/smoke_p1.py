"""Real desktop/database P1 acceptance. All generated data remains local."""
import argparse
import json
import sqlite3
import time
import uuid
from contextlib import closing
from pathlib import Path
from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from player.ui import Window
from player.settings import Settings
from player.library import Store
from player.actions import Action


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('file', type=Path)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--screenshot', type=Path)
    args = parser.parse_args()
    app = QApplication([])
    app.setApplicationName('BasketballFilm')
    app.setOrganizationName('BasketballFilm')
    path = Path('.local/p1-smoke') / (uuid.uuid4().hex + '.sqlite3')
    store = Store(path)
    gid = store.create(name='验收比赛', competition='本地录像分析')
    settings = Settings(Path('.local/p1-smoke/jump-settings.json'))
    settings.update('5', '30')
    window = Window(settings, store)
    window.show()

    def wait(predicate, limit=120):
        start = time.monotonic()
        while time.monotonic() - start < limit:
            app.processEvents()
            if predicate():
                return round(time.monotonic() - start, 3)
            QTest.qWait(5)
        raise AssertionError('P1 desktop acceptance timed out')

    started = time.monotonic()
    window.open_video(args.file, gid)
    wait(lambda: window.engine.ready and bool(window.source_id))
    open_and_identity = round(time.monotonic() - started, 3)
    requested_a = 600000000 if window.engine.duration_us > 700000000 else 60000000

    def at(position):
        window.engine.seek_absolute(position)
        wait(lambda: not window.engine.seeking)

    def mark_interval(a, b):
        window.engine.set_playing(False)
        at(a)
        window.actions.dispatch(Action.MARK)
        at(b)
        window.actions.dispatch(Action.MARK)
        wait(lambda: not window.engine.seeking)
        window.engine.set_playing(False)

    mark_interval(requested_a, requested_a + 12000000)
    a, b = window.loop.interval
    assert not store.load(gid).data['sources'][0]['rounds']
    window.engine.set_rate(2)
    for action, offset in ((Action.SMALL_FORWARD, 10000000), (Action.LARGE_FORWARD, 10000000),
                           (Action.SMALL_BACK, 2000000), (Action.LARGE_BACK, 2000000)):
        at(a + offset)
        window.actions.dispatch(action)
        assert window.engine.position_us == a
        wait(lambda: not window.engine.seeking)
        assert window.loop.interval == (a, b) and not window.engine.playing and window.engine.rate == 2
    text = ('挡拆后观察弱侧轮转。\n保留多行分析与空行。\n\n' * 3000) + '完整结尾'
    window.annotation.setPlainText(text)
    assert window.save_annotation()
    mark_interval(requested_a + 20000000, requested_a + 32000000)
    assert window.save_annotation()  # Empty analysis is valid.
    sid = window.source_id
    duration = window.engine.duration_us
    window.close()
    window.deleteLater()
    app.sendPostedEvents(None, QEvent.DeferredDelete)
    window = Window(settings, Store(path))
    window.show()
    window.open_game(gid)
    wait(lambda: window.loop.interval is not None)
    assert window.annotation.toPlainText() == text
    items = [window.round_list.item(i) for i in range(window.round_list.count())
             if window.round_list.item(i).data(256) is not None]
    assert len(items) == 2
    window.choose_round_item(items[1])
    wait(lambda: not window.engine.seeking)
    window.annotation.setPlainText('继续标注\n更新原回合')
    assert window.save_annotation()
    with closing(sqlite3.connect(path)) as db, db:
        assert db.execute('SELECT COUNT(*) FROM games').fetchone()[0] == 1
    source = Store.source(store.load(gid).data, sid)
    assert len(source['rounds']) == 2 and source['rounds'][1]['annotate'] == '继续标注\n更新原回合'
    if args.screenshot:
        args.screenshot.parent.mkdir(parents=True, exist_ok=True)
        window.engine.set_playing(False)
        QTest.qWait(100)
        assert window.grab().save(str(args.screenshot))
    window.close()
    window.deleteLater()
    app.sendPostedEvents(None, QEvent.DeferredDelete)
    result = dict(container=args.file.suffix, duration_us=duration, open_and_full_identity_s=open_and_identity,
                  loop=[a, b], boundary_actions=4, rate=2, game_rows=1, round_count=2,
                  long_text_characters=len(text), restart_and_update=True)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(result, indent=2), encoding='utf-8')
    args.report.with_suffix('.md').write_text(
        '# P1 原生桌面验收\n\n真实 Qt、SQLite、全文件身份核验和源录像；无媒体或数据库 mock。\n\n'
        '覆盖关联比赛、只圈定不落库、四种循环跳转边界、2 倍保持、长文本与空分析、重开窗口和数据库后恢复列表、点击回合并更新原文；数据库一场一行、两个回合。\n'
        'macOS 和主观音画同步仍待实机验收。\n\n```json\n' + json.dumps(result, indent=2) + '\n```\n', encoding='utf-8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
