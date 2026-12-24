"""One registry for the shortcut editor, displayed hints and runtime dispatch."""
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent, QKeySequence

from .actions import Action, RATES


GROUPS = {
    '播放与跳转': [
        ('TOGGLE', '播放 / 暂停', 'Space'),
        ('SMALL_BACK', '小跳快退', 'Left'),
        ('SMALL_FORWARD', '小跳快进', 'Right'),
        ('LARGE_BACK', '大跳快退', 'Shift+Left'),
        ('LARGE_FORWARD', '大跳快进', 'Shift+Right'),
        ('RATE_DOWN', '降低一档倍速', '['),
        ('RATE_UP', '提高一档倍速', ']'),
    ],
    '回合与分析': [
        ('MARK', '标记起点 / 终点', 'M'),
        ('CANCEL_START', '取消起点', ''),
        ('EXIT_LOOP', '关闭循环，保持播放状态', ''),
        ('RESUME', '退出循环并继续播放', 'F8'),
        ('EDIT', '切换看球 / 写分析', 'F6'),
        ('COLLAPSE', '收起面板', 'Esc'),
        ('SAVE', '保存分析', 'Ctrl+S'),
        ('LIST', '打开 / 收起本场回合', ''),
    ],
    '录像与比赛': [
        ('OPEN', '打开录像', 'Ctrl+O'),
        ('GAMES', '打开比赛', ''),
        ('LINK', '关联比赛', ''),
        ('RELINK', '重新定位录像', ''),
    ],
    '指定倍速': [(f'RATE_{i}', f'切换至 {rate:g}×', '') for i, rate in enumerate(RATES)],
    '设置与窗口': [
        ('SETTINGS', '打开设置', 'Ctrl+,'),
        ('MINIMIZE', '最小化', ''),
        ('MAXIMIZE', '最大化 / 还原', ''),
        ('CLOSE', '关闭播放器', ''),
    ],
}
LABELS = {code: label for group in GROUPS.values() for code, label, _ in group}
DEFAULTS = {code: key for group in GROUPS.values() for code, _, key in group}
JUMPS = {'SMALL_BACK', 'SMALL_FORWARD', 'LARGE_BACK', 'LARGE_FORWARD'}
PLAYBACK = {code: Action[code] for code in DEFAULTS if code in Action.__members__}
MODIFIERS = {Qt.Key_Shift, Qt.Key_Control, Qt.Key_Alt, Qt.Key_Meta, Qt.Key_AltGr,
             Qt.Key_unknown, Qt.Key_CapsLock, Qt.Key_NumLock, Qt.Key_ScrollLock}


def portable(event):
    if event.key() in MODIFIERS:
        return ''
    return QKeySequence(event.keyCombination()).toString(QKeySequence.PortableText)


def display(key):
    if not key:
        return ''
    text = QKeySequence.fromString(key, QKeySequence.PortableText).toString(QKeySequence.NativeText)
    for name, symbol in [('Space', '空格'), ('Left', '←'), ('Right', '→'), ('Up', '↑'), ('Down', '↓')]:
        if text == name or text.endswith('+' + name):
            return text[:-len(name)] + symbol
    return text


def validate(mapping):
    if not isinstance(mapping, dict):
        raise ValueError('快捷键格式错误。')
    used = {}
    for code in DEFAULTS:
        key = mapping.get(code, DEFAULTS[code])
        if key == '':
            continue
        if not isinstance(key, str):
            raise ValueError('快捷键格式错误。')
        seq = QKeySequence.fromString(key, QKeySequence.PortableText)
        if (seq.count() != 1 or seq[0].key() in MODIFIERS
                or seq.toString(QKeySequence.PortableText) != key):
            raise ValueError(f'「{LABELS[code]}」的按键无效，请重新录入。')
        if key in used:
            raise ValueError(f'{display(key)} 同时分配给了「{LABELS[used[key]]}」和「{LABELS[code]}」。')
        used[key] = code


def editor_key(event):
    """Leave text, cursor movement and native editing commands to the editor."""
    mods = event.modifiers()
    if Qt.Key_F1 <= event.key() <= Qt.Key_F35 or event.key() == Qt.Key_Escape:
        return True
    if not mods & (Qt.ControlModifier | Qt.MetaModifier | Qt.AltModifier):
        return False
    if mods & Qt.ControlModifier and mods & Qt.AltModifier and event.text() and event.text().isprintable():
        return False
    return not any(event.matches(getattr(QKeySequence, name)) for name in (
        'Copy', 'Paste', 'Cut', 'SelectAll', 'Undo', 'Redo', 'MoveToNextWord',
        'MoveToPreviousWord', 'SelectNextWord', 'SelectPreviousWord', 'DeleteEndOfWord',
        'DeleteStartOfWord', 'MoveToStartOfDocument', 'MoveToEndOfDocument',
        'SelectStartOfDocument', 'SelectEndOfDocument'))


def works_in_editor(key):
    if not key:
        return False
    combo = QKeySequence.fromString(key, QKeySequence.PortableText)[0]
    return editor_key(QKeyEvent(QEvent.KeyPress, combo.key(), combo.keyboardModifiers()))
