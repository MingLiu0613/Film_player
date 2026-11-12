"""One action entry point shared by controls and exact keyboard chords."""
from enum import Enum, auto
from PySide6.QtCore import Qt

RATES = (.25, .5, .75, 1.0, 1.25, 1.5, 2.0, 3.0)


class Action(Enum):
    TOGGLE = auto()
    SEEK = auto()
    SMALL_BACK = auto()
    SMALL_FORWARD = auto()
    LARGE_BACK = auto()
    LARGE_FORWARD = auto()
    RATE_DOWN = auto()
    RATE_UP = auto()
    SET_RATE = auto()
    MARK = auto()
    CANCEL_START = auto()
    EXIT_LOOP = auto()


def key_action(key, modifiers):
    if modifiers == Qt.NoModifier and key == Qt.Key_Space:
        return Action.TOGGLE
    if modifiers == Qt.NoModifier:
        return {Qt.Key_Left: Action.SMALL_BACK, Qt.Key_Right: Action.SMALL_FORWARD,
                Qt.Key_BracketLeft: Action.RATE_DOWN, Qt.Key_BracketRight: Action.RATE_UP,
                Qt.Key_M: Action.MARK}.get(key)
    if modifiers == Qt.ShiftModifier:
        return {Qt.Key_Left: Action.LARGE_BACK, Qt.Key_Right: Action.LARGE_FORWARD}.get(key)
    return None


class Actions:
    def __init__(self, engine, settings=None, loop=None, before=None):
        self.engine = engine
        self.settings = settings
        self.loop = loop
        self.before = before

    def dispatch(self, action, value=None):
        if self.before and not self.before(action, value):
            return
        if self.loop and action in (Action.MARK, Action.CANCEL_START, Action.EXIT_LOOP):
            {Action.MARK: self.loop.mark, Action.CANCEL_START: self.loop.cancel_start,
             Action.EXIT_LOOP: self.loop.disable}[action]()
            return
        if not self.engine.ready:
            return
        if action == Action.TOGGLE:
            self.engine.set_playing(not self.engine.playing)
        elif action == Action.SEEK:
            if self.loop:
                self.loop.scrub(value)
            else:
                self.engine.seek_absolute(value)
        elif action in (Action.SMALL_BACK, Action.SMALL_FORWARD, Action.LARGE_BACK, Action.LARGE_FORWARD):
            large = action in (Action.LARGE_BACK, Action.LARGE_FORWARD)
            step = self.settings.large_seconds if large else self.settings.small_seconds
            direction = -1 if action in (Action.SMALL_BACK, Action.LARGE_BACK) else 1
            target = self.engine.position_us + direction * step * 1000000
            self.engine.seek_absolute(self.loop.jump_target(target) if self.loop else target)
        elif action in (Action.RATE_DOWN, Action.RATE_UP):
            current = RATES.index(self.engine.rate)
            delta = -1 if action == Action.RATE_DOWN else 1
            self.engine.set_rate(RATES[max(0, min(len(RATES) - 1, current + delta))])
        elif action == Action.SET_RATE and value in RATES:
            self.engine.set_rate(value)
