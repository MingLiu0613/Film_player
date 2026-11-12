"""One action entry point shared by controls and exact keyboard chords."""
from enum import Enum, auto
from PySide6.QtCore import Qt


class Action(Enum):
    TOGGLE = auto()
    SEEK = auto()
    SMALL_BACK = auto()
    SMALL_FORWARD = auto()
    LARGE_BACK = auto()
    LARGE_FORWARD = auto()


def key_action(key, modifiers):
    if modifiers == Qt.NoModifier and key == Qt.Key_Space:
        return Action.TOGGLE
    if modifiers == Qt.NoModifier:
        return {Qt.Key_Left: Action.SMALL_BACK, Qt.Key_Right: Action.SMALL_FORWARD}.get(key)
    if modifiers == Qt.ShiftModifier:
        return {Qt.Key_Left: Action.LARGE_BACK, Qt.Key_Right: Action.LARGE_FORWARD}.get(key)
    return None


class Actions:
    def __init__(self, engine, settings=None):
        self.engine = engine
        self.settings = settings

    def dispatch(self, action, value=None):
        if not self.engine.ready:
            return
        if action == Action.TOGGLE:
            self.engine.set_playing(not self.engine.playing)
        elif action == Action.SEEK:
            self.engine.seek_absolute(value)
        elif action in (Action.SMALL_BACK, Action.SMALL_FORWARD, Action.LARGE_BACK, Action.LARGE_FORWARD):
            large = action in (Action.LARGE_BACK, Action.LARGE_FORWARD)
            step = self.settings.large_seconds if large else self.settings.small_seconds
            direction = -1 if action in (Action.SMALL_BACK, Action.LARGE_BACK) else 1
            self.engine.seek_absolute(self.engine.position_us + direction * step * 1000000)
