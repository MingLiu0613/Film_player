"""Qt/FFmpeg adapter. All public times are integer source-media microseconds.

Qt's position/seek boundary has millisecond resolution. No wall-clock or speed
conversion belongs here. P1 must use presented_position_us for frame marks.
"""
from dataclasses import dataclass
from pathlib import Path

from .media_backend import configure_media_backend
from PySide6.QtCore import QObject, Signal, QTimer, QUrl
from PySide6.QtMultimedia import QAudioOutput, QMediaDevices, QMediaPlayer, QMediaMetaData

_media_dll_directory = configure_media_backend()


@dataclass(frozen=True)
class Source:
    # A file locator, deliberately NOT a persistent source identity.
    path: Path
    name: str


class Engine(QObject):
    changed = Signal()
    failed = Signal(str)
    open_started = Signal()
    ended = Signal()

    def __init__(self, video_sink, parent=None):
        super().__init__(parent)
        self.sink = video_sink
        self.sink.videoFrameChanged.connect(self._frame)
        self.audio = QAudioOutput(self)
        self.audio.setVolume(1)
        self._devices = QMediaDevices(self)
        self._devices.audioOutputsChanged.connect(self._sync_audio_device)
        self.media = None
        self.source = None
        self.error = ''
        self.loading = False
        self.ready = False
        self._video_duration_us = 0
        self._origin_us = None
        self._matroska = False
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

    def _sync_audio_device(self):
        # QAudioOutput captures the default at construction. Follow later
        # headset/default changes without reopening media or changing volume.
        device = self._devices.defaultAudioOutput()
        if self.audio.device() != device:
            self.audio.setDevice(device)

    @property
    def duration_us(self):
        if self._video_duration_us:
            # Qt/FFmpeg reads Matroska's DURATION tag as an absolute end
            # timestamp; MP4 stream duration is already a duration span.
            offset = (self._origin_us or 0) if self._matroska else 0
            return max(0, self._video_duration_us - offset)
        return max(0, self.media.duration() * 1000 - (self._origin_us or 0)) if self.media else 0

    @property
    def position_us(self):
        if self._target is not None:
            return self._target
        return max(0, self.media.position() * 1000 - (self._origin_us or 0)) if self.media else 0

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
        self.open_started.emit()
        self._dispose_media()
        self.source, self.error = None, ''
        self.ready, self.loading = False, True
        self.presented_position_us = 0
        self._video_duration_us = 0
        self._origin_us = None
        self.changed.emit()
        path = Path(path).expanduser().absolute()
        try:
            if not path.is_file():
                raise OSError()
            with path.open('rb') as stream:
                header = stream.read(16)
                if not header:
                    raise ValueError()
                self._matroska = header.startswith(b'\x1aE\xdf\xa3')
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
        if self.media and self.media.mediaStatus() == QMediaPlayer.EndOfMedia:
            self.ended.emit()
        if self.media and self.media.mediaStatus() in (
            QMediaPlayer.LoadedMedia, QMediaPlayer.BufferedMedia):
            if not self.media.hasVideo():
                self._fail('文件中没有可播放的视频轨道。请重新选择录像。')
                return
            if not self.media.isSeekable():
                self._fail('此文件无法定位进度。请使用完整下载的本地录像。')
                return
            tracks = self.media.videoTracks()
            if tracks:
                duration = tracks[0].value(QMediaMetaData.Duration)
                if isinstance(duration, int) and duration > 0:
                    self._video_duration_us = duration * 1000
        self.changed.emit()

    def _frame(self, frame):
        if not self.media or self.error or not frame.isValid():
            return
        if self._origin_us is None:
            self._origin_us = max(0, frame.startTime())
            # Qt normalizes to the container start, which can precede video.
            # Skip audio-only preroll so source zero is the first video frame.
            if self._origin_us:
                self.media.setPosition(self._origin_us // 1000)
        self.presented_position_us = max(0, frame.startTime() - self._origin_us)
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
                if self.position_us >= max(0, self.duration_us - 1000):
                    self.seek_absolute(0)
                    self._flush_seek()
                self.media.play()
            else:
                self.media.pause()

    def seek_absolute(self, position_us, immediate=False):
        if self.ready:
            target = min(self.duration_us, max(0, int(position_us))) // 1000 * 1000
            # A no-op seek need not emit a frame. Never skip an in-flight
            # seek or rely on the media clock alone to acknowledge a frame.
            if (not self.seeking and self.media.playbackState() == QMediaPlayer.PausedState
                    and target == self.position_us == self.presented_position_us):
                return
            self._target = target
            self._seek_timer.start()
            if immediate:
                self._flush_seek()
            self.changed.emit()

    def _flush_seek(self):
        self._seek_timer.stop()
        if self.media and self._target is not None:
            # [0, duration) contains video frames; duration itself does not.
            # Audio may extend past the video. Seek the last video millisecond
            # at the endpoint so Qt actually presents a frame and acknowledges.
            position = min(self._target, max(0, self.duration_us - 1000))
            self.media.setPosition((position + (self._origin_us or 0)) // 1000)

    def set_rate(self, rate):
        if self.ready:
            self.media.setPlaybackRate(rate)

    def close(self):
        self.ready = self.loading = False
        self._dispose_media()
        self.source = None
        self._video_duration_us = 0
        self._origin_us = None
        self.presented_position_us = 0
        self.error = ''
        self.changed.emit()
