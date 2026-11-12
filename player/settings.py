"""Only two jump settings persist. Atomic replacement; failures retain old values."""
import json
import re
from pathlib import Path
from PySide6.QtCore import QStandardPaths, QSaveFile, QIODevice


class Settings:
    def __init__(self, path=None):
        self.path = Path(path) if path else Path(QStandardPaths.writableLocation(
            QStandardPaths.AppConfigLocation)) / 'jump-settings.json'
        self.small_seconds, self.large_seconds = 5, 30
        self.warning = ''
        try:
            data = json.loads(self.path.read_text(encoding='utf-8'))
            for field in ('small_seconds', 'large_seconds'):
                value = data.get(field)
                if type(value) is int and value > 0:
                    setattr(self, field, value)
                else:
                    self.warning = '部分跳转设置无效，已使用默认值。可重新保存。'
        except FileNotFoundError:
            pass
        except (OSError, ValueError, AttributeError):
            self.warning = '无法读取跳转设置，已使用 5 秒 / 30 秒。可重新保存。'

    def update(self, small, large):
        errors = []
        candidate = {'small_seconds': self.small_seconds, 'large_seconds': self.large_seconds}
        for field, text, label in (('small_seconds', small, '小跳'), ('large_seconds', large, '大跳')):
            try:
                if not re.fullmatch(r'[0-9]+', text.strip()):
                    raise ValueError()
                value = int(text.strip())
                if value <= 0:
                    raise ValueError()
                candidate[field] = value
            except ValueError:
                errors.append(f'{label}请输入正整数秒，已保留上一次有效值。')
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            output = QSaveFile(str(self.path))
            if not output.open(QIODevice.WriteOnly):
                raise OSError()
            encoded = json.dumps(candidate).encode('utf-8')
            if output.write(encoded) != len(encoded):
                output.cancelWriting()
                raise OSError()
            if not output.commit():
                raise OSError()
        except OSError:
            return ['设置保存失败，请检查配置目录的写入权限后重试。已保留旧设置。']
        self.small_seconds = candidate['small_seconds']
        self.large_seconds = candidate['large_seconds']
        self.warning = ''
        return errors
