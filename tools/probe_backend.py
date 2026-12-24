"""Early real-decoder feasibility probe; no player UI. Paths are never reported."""
import argparse
import json
import platform
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from player.media_backend import configure_media_backend
from PySide6 import __version__
from PySide6.QtCore import QUrl, qVersion
from PySide6.QtWidgets import QApplication
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput, QVideoSink, QAudioBufferOutput

_media_dll_directory = configure_media_backend()


def wait(app, predicate, seconds=15):
    start = time.monotonic()
    while time.monotonic() - start < seconds:
        app.processEvents()
        if predicate():
            return time.monotonic() - start
        time.sleep(.005)
    raise AssertionError('Timed out waiting for media state/frame')


def probe(app, path):
    player = QMediaPlayer()
    sink, audio, buffers = QVideoSink(), QAudioOutput(), QAudioBufferOutput()
    player.setVideoSink(sink)
    player.setAudioOutput(audio)
    player.setAudioBufferOutput(buffers)
    frames, decoded_audio, errors = [], [], []
    sink.videoFrameChanged.connect(lambda f: frames.append(f.startTime()) if f.isValid() else None)
    buffers.audioBufferReceived.connect(lambda b: decoded_audio.append(b.startTime()) if b.isValid() else None)
    player.errorOccurred.connect(lambda *_: errors.append('decoder error'))
    player.setSource(QUrl.fromLocalFile(str(path.resolve())))
    player.pause()
    opened = wait(app, lambda: bool(frames) and player.duration() > 0)
    assert not errors
    assert player.isSeekable() and player.hasVideo()
    target = player.duration() * 3 // 4
    before = len(frames)
    player.setPosition(target)
    seek = wait(app, lambda: len(frames) > before and abs(frames[-1] / 1000 - target) < 150)
    assert player.playbackState() != QMediaPlayer.PlayingState
    rates = []
    for rate in (.25, .5, .75, 1, 1.25, 1.5, 2, 3):
        player.setPosition(2000)
        player.setPlaybackRate(rate)
        player.play()
        before, audio_before = len(frames), len(decoded_audio)
        wait(app, lambda: len(frames) >= before + 4)
        start_pos, start = player.position(), time.monotonic()
        wait(app, lambda: time.monotonic() - start >= 1.2)
        elapsed = time.monotonic() - start
        measured = (player.position() - start_pos) / 1000 / elapsed
        assert abs(measured - rate) < max(.25, rate * .22), (rate, measured)
        assert not player.hasAudio() or len(decoded_audio) > audio_before
        assert not errors
        rates.append({'rate': rate, 'measured': round(measured, 2), 'frames': len(frames) - before})
        player.pause()
    result = {'container': path.suffix, 'duration_s': player.duration()/1000,
              'has_audio': player.hasAudio(), 'open_first_frame_s': round(opened, 3),
              'seek_75_percent_s': round(seek, 3), 'rates': rates}
    player.stop()
    player.setSource(QUrl())
    app.processEvents()
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('files', nargs='+', type=Path)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    app = QApplication([])
    result = {'platform': platform.platform(), 'pyside': __version__, 'qt': qVersion(),
              'backend': 'ffmpeg', 'results': [probe(app, f) for f in args.files]}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(result, indent=2), encoding='utf-8')
    args.report.with_suffix('.md').write_text(
        '# 播放后端实测\n\n真实解码器探测；未模拟媒体。样片路径不记录。\n\n'
        '覆盖打开首帧、暂停后跳至 75%、八档实际源时间推进、视频帧与音频缓冲输出。\n'
        '声音主观质量与音画同步仍需人工验收。\n\n```json\n' + json.dumps(result, indent=2) + '\n```\n', encoding='utf-8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
