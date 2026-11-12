"""Qt/FFmpeg adapter. All public times are integer source-media microseconds.

Qt's position/seek boundary has millisecond resolution. No wall-clock or speed
conversion belongs here. P1 must use presented_position_us for frame marks.
"""
import os
from dataclasses import dataclass
from pathlib import Path

os.environ['QT_MEDIA_BACKEND'] = 'ffmpeg'
from PySide6.QtCore import QObject, Signal, QTimer, QUrl
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer


@dataclass(frozen=True)
class Source:
    # A file locator, deliberately NOT a persistent source identity.
    path: Path
    name: str


class Engine(QObject):
    changed = Signal()
    failed = Signal(str)

    def __init__(self, video_sink, parent=None):
        super().__init__(parent)
        self.sink = video_sink
        self.sink.videoFrameChanged.connect(self._frame)
        self.audio = QAudioOutput(self)
        self.audio.setVolume(1)
        self.media = None
        self.source = None
        self.error = ''
        self.loading = False
        self.ready = False
        self.presented_position_us = 0
        self._target = None
        self._seek_timer = QTimer(self)
        self._seek_timer.setSingleShot(True)
        self._seek_timer.setInterval(35)
        self._seek_timer.timeout.connect(self._flush_seek)
        self._load_timer = QTimer(self)
        self._load_timer.setSingleShot(True)
        self._load_timer.setInterval(30000)
        self._load_timer.timeout.connect(lambda: self._fail('打开超时。请确认文件已下载到本机，然后重新选择。'))

    @property
    def duration_us(self):
        return max(0, self.media.duration() * 1000) if self.media else 0

    @property
    def position_us(self):
        if self._target is not None:
            return self._target
        return max(0, self.media.position() * 1000) if self.media else 0

    @property
    def playing(self):
        return bool(self.media and self.media.playbackState() == QMediaPlayer.PlayingState)

    @property
    def rate(self):
        return self.media.playbackRate() if self.media else 1.0

    @property
    def seeking(self):
        return self._target is not None

    def _dispose_media(self):
        self._seek_timer.stop()
        self._load_timer.stop()
        self._target = None
        if self.media:
            self.media.blockSignals(True)
            self.media.stop()
            self.media.setVideoSink(None)
            self.media.setAudioOutput(None)
            self.media.deleteLater()
            self.media = None

    def open(self, path):
        self._dispose_media()
        self.source, self.error = None, ''
        self.ready, self.loading = False, True
        self.presented_position_us = 0
        self.changed.emit()
        path = Path(path).expanduser().absolute()
        try:
            if not path.is_file():
                raise OSError()
            with path.open('rb') as stream:
                if not stream.read(1):
                    raise ValueError()
        except OSError:
            self._fail('文件不存在或无法读取。请检查文件权限，或重新选择本地文件。')
            return
        except ValueError:
            self._fail('文件为空，无法播放。请重新选择完整录像。')
            return
        self.source = Source(path, path.name)
        self.media = QMediaPlayer(self)
        self.media.setVideoSink(self.sink)
        self.media.setAudioOutput(self.audio)
        self.media.durationChanged.connect(self._status)
        self.media.mediaStatusChanged.connect(self._status)
        self.media.positionChanged.connect(lambda _: self.changed.emit())
        self.media.playbackStateChanged.connect(lambda _: self.changed.emit())
        self.media.playbackRateChanged.connect(lambda _: self.changed.emit())
        self.media.errorOccurred.connect(self._media_error)
        self.media.setPlaybackRate(1.0)
        self._load_timer.start()
        self.media.setSource(QUrl.fromLocalFile(str(path)))
        self.media.pause()  # Preroll the first frame without starting playback.

    def _status(self, *_):
        if self.media and self.media.mediaStatus() in (
            QMediaPlayer.LoadedMedia, QMediaPlayer.BufferedMedia):
            if not self.media.hasVideo():
                self._fail('文件中没有可播放的视频轨道。请重新选择录像。')
                return
            if not self.media.isSeekable():
                self._fail('此文件无法定位进度。请使用完整下载的本地录像。')
                return
        self.changed.emit()

    def _frame(self, frame):
        if not self.media or self.error or not frame.isValid():
            return
        self.presented_position_us = max(0, frame.startTime())
        if self.loading and self.duration_us > 0:
            self.ready, self.loading = True, False
            self._load_timer.stop()
        if self._target is not None and not self._seek_timer.isActive():
            # setPosition emits its target before decoding. Only a matching
            # presented frame acknowledges completion; stale signals don't.
            if abs(self.presented_position_us - self._target) <= 100000:
                self._target = None
        self.changed.emit()

    def _media_error(self, code, *_):
        if code == QMediaPlayer.AccessDeniedError:
            message = '没有读取权限。请检查权限，或重新选择本地文件。'
        elif code == QMediaPlayer.FormatError:
            message = '文件损坏或编码不支持。请使用完整的 H.264 MP4 / MKV，或重新选择文件。'
        else:
            message = '无法解码或读取录像。文件可能损坏或不完整，请重新选择完整文件。'
        self._fail(message)

    def _fail(self, message):
        self.error = message
        self.ready = self.loading = False
        self._seek_timer.stop()
        self._load_timer.stop()
        self._target = None
        if self.media:
            self.media.stop()
        self.failed.emit(message)
        self.changed.emit()

    def set_playing(self, playing):
        if self.ready:
            if playing:
                if self.position_us >= self.duration_us:
                    self.seek_absolute(0)
                    self._flush_seek()
                self.media.play()
            else:
                self.media.pause()

    def seek_absolute(self, position_us):
        if self.ready:
            self._target = min(self.duration_us, max(0, int(position_us))) // 1000 * 1000
            self._seek_timer.start()
            self.changed.emit()

    def _flush_seek(self):
        self._seek_timer.stop()
        if self.media and self._target is not None:
            self.media.setPosition(self._target // 1000)

    def set_rate(self, rate):
        if self.ready:
            self.media.setPlaybackRate(rate)

    def close(self):
        self.ready = self.loading = False
        self._dispose_media()
