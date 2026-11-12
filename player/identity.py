"""Cancellable full-file identity checks; workers never touch UI or database."""
import hashlib
import threading
from pathlib import Path
from PySide6.QtCore import QObject, Signal, QRunnable, QThreadPool


def identify(path, cancelled=None):
    path = Path(path).resolve()
    before = path.stat()
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        while chunk := stream.read(4 * 1024 * 1024):
            if cancelled and cancelled.is_set():
                return None
            digest.update(chunk)
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise OSError('File changed during identity check')
    return dict(locator=str(path), name=path.name, sha256=digest.hexdigest(), size=after.st_size)


class Signals(QObject):
    result = Signal(int, object, str)


class Task(QRunnable):
    def __init__(self, token, path, cancelled, signals):
        super().__init__()
        self.token, self.path, self.cancelled, self.signals = token, path, cancelled, signals

    def run(self):
        identity, error = None, ''
        try:
            identity = identify(self.path, self.cancelled)
        except OSError:
            error = '无法核验源录像。请确认文件可读、完整且核验期间未被修改，然后重试。'
        if not self.cancelled.is_set():
            self.signals.result.emit(self.token, identity, error)


class Scanner(QObject):
    finished = Signal(object, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.token = 0
        self.cancelled = threading.Event()
        self.signals = Signals(self)
        self.signals.result.connect(self._result)

    def cancel(self):
        self.cancelled.set()
        self.token += 1

    def start(self, path):
        self.cancel()
        self.cancelled = threading.Event()
        QThreadPool.globalInstance().start(Task(self.token, path, self.cancelled, self.signals))

    def _result(self, token, identity, error):
        if token == self.token:
            self.finished.emit(identity, error)
