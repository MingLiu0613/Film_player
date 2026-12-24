"""Session-only source-time loop; never writes the library."""
from PySide6.QtCore import QObject, Signal


class Loop(QObject):
    START_HINT = '已记录起点，请确认终点。'
    changed = Signal()
    began = Signal()
    completed = Signal(object, object)  # Source microseconds exceed Qt's 32-bit int.

    def __init__(self, engine, parent=None):
        super().__init__(parent)
        self.engine = engine
        self.start = self.interval = None
        self.message = ''
        engine.changed.connect(self.tick)
        engine.open_started.connect(self.reset)
        engine.ended.connect(self.replay)

    def reset(self):
        self.start = self.interval = None
        self.message = ''
        self.changed.emit()

    def mark(self):
        if not self.engine.ready or self.engine.seeking:
            self.message = '请等待画面定位完成后再标记。'
        elif self.start is None or self.interval:
            self.interval = None
            self.start = self.engine.presented_position_us
            self.message = self.START_HINT
            self.began.emit()
        else:
            end = self.engine.presented_position_us
            if not self.start < end <= self.engine.duration_us:
                self.message = '终点须晚于起点；已保留起点，请重新定位终点。'
            else:
                self.activate(self.start, end)
                self.completed.emit(*self.interval)
                return
        self.changed.emit()

    def activate(self, start, end):
        if not self.engine.ready or not 0 <= start < end <= self.engine.duration_us:
            self.message = '回合区间与当前录像不符，无法循环。'
            self.changed.emit()
            return False
        self.start, self.interval = None, (start, end)
        self.message = '循环中'
        self.engine.seek_absolute(start, immediate=True)
        self.engine.set_playing(True)
        self.changed.emit()
        return True

    def cancel_start(self):
        self.start = None
        self.message = ''
        self.changed.emit()

    def disable(self):
        self.interval = None
        self.message = ''
        self.changed.emit()

    def jump_target(self, target):
        if self.interval:
            a, b = self.interval
            return a if target >= b else max(a, target)
        return target

    def scrub(self, target):
        if self.interval and not self.interval[0] <= target < self.interval[1]:
            self.disable()
        self.engine.seek_absolute(target)

    def tick(self):
        if self.interval and self.engine.playing and not self.engine.seeking:
            if max(self.engine.presented_position_us, self.engine.position_us) >= self.interval[1]:
                self.engine.seek_absolute(self.interval[0], immediate=True)

    def replay(self):
        if self.interval:
            self.engine.seek_absolute(self.interval[0], immediate=True)
            self.engine.set_playing(True)
