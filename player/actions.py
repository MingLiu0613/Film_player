"""One action entry point shared by controls and exact keyboard chords."""
from enum import Enum, auto
from PySide6.QtCore import Qt


class Action(Enum):
    TOGGLE = auto()
    SEEK = auto()


def key_action(key, modifiers):
    if modifiers == Qt.NoModifier and key == Qt.Key_Space:
        return Action.TOGGLE
    return None


class Actions:
    def __init__(self, engine):
        self.engine = engine

    def dispatch(self, action, value=None):
        if not self.engine.ready:
            return
        if action == Action.TOGGLE:
            self.engine.set_playing(not self.engine.playing)
        elif action == Action.SEEK:
            self.engine.seek_absolute(value)
