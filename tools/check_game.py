"""Benchmark the actual adapter on a local full game; never saves file paths."""
import argparse
import json
import platform
import time
from pathlib import Path

from PySide6.QtWidgets import QApplication
from PySide6.QtMultimedia import QVideoSink
from PySide6.QtCore import QEvent
from player.engine import Engine


def wait(app, predicate, seconds=30):
    start = time.monotonic()
    while time.monotonic() - start < seconds:
        app.processEvents()
        if predicate():
            return round(time.monotonic() - start, 3)
        time.sleep(.005)
    raise AssertionError('Full game adapter check timed out')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('file', type=Path)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    app = QApplication([])
    sink = QVideoSink()
    engine = Engine(sink)
    engine.open(args.file)
    opened = wait(app, lambda: engine.ready or bool(engine.error))
    assert engine.ready, engine.error
    assert engine.duration_us > 3600000000, 'Use a full game, not a short fixture'
    target = engine.duration_us * 3 // 4
    engine.seek_absolute(target)
    sought = wait(app, lambda: not engine.seeking)
    assert abs(engine.presented_position_us - target) < 100000
    assert not engine.playing
    engine.set_rate(3)
    engine.set_playing(True)
    wait(app, lambda: engine.presented_position_us > target + 1000000)
    assert engine.playing and engine.rate == 3
    result = {'platform': platform.platform(), 'container': args.file.suffix,
              'duration_us': engine.duration_us, 'file_bytes': args.file.stat().st_size,
              'open_first_frame_s': opened, 'seek_75_percent_s': sought,
              'target_us': target, 'resumed_at_3x': True}
    engine.close()
    engine.deleteLater()
    app.sendPostedEvents(None, QEvent.DeferredDelete)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(result, indent=2), encoding='utf-8')
    args.report.with_suffix('.md').write_text(
        '# 完整比赛引擎验证\n\n真实引擎打开、暂停、75% 目标帧定位并以 3 倍继续播放均通过。\n'
        '未记录文件名或路径；完整人工观看和主观音画同步仍待用户实机验收。\n\n```json\n'
        + json.dumps(result, indent=2) + '\n```\n', encoding='utf-8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
