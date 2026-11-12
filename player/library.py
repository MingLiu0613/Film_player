"""One SQLite row per game; rounds have exactly the three PRD fields."""
import copy
import json
import os
import sqlite3
import uuid
from contextlib import contextmanager, closing
from dataclasses import asdict, dataclass
from pathlib import Path
from PySide6.QtCore import QStandardPaths


class LibraryError(Exception):
    pass


@dataclass(frozen=True)
class Round:
    start_time: int
    end_time: int
    annotate: str = ''

    def validate(self, duration):
        if (type(self.start_time) is not int or type(self.end_time) is not int
                or not 0 <= self.start_time < self.end_time <= duration
                or not isinstance(self.annotate, str)):
            raise LibraryError('回合区间无效，请确认起点早于终点且位于视频时长内。')


@dataclass(frozen=True)
class Record:
    game_id: str
    revision: int
    data: dict


class Store:
    def __init__(self, path=None):
        default = Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation)) / 'library.sqlite3'
        self.path = Path(path or os.environ.get('BASKETBALLFILM_LIBRARY', default))
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self._connect() as db:
                version = db.execute('PRAGMA user_version').fetchone()[0]
                if version not in (0, 1):
                    raise LibraryError('数据库版本不兼容，请使用对应版本应用或从备份恢复。')
                db.execute('CREATE TABLE IF NOT EXISTS games (game_id TEXT PRIMARY KEY, revision INTEGER NOT NULL, document TEXT NOT NULL)')
                db.execute('PRAGMA user_version=1')
        except (OSError, sqlite3.Error):
            raise LibraryError('无法打开本地比赛数据库。请检查数据目录权限或从备份恢复；录像仍可独立播放。') from None

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.path, timeout=2)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def _decode(row):
        try:
            data = json.loads(row['document'])
            if not isinstance(data['name'], str) or not data['name'].strip() or not isinstance(data['sources'], list):
                raise ValueError()
            if (type(row['revision']) is not int or row['revision'] <= 0
                    or any(not isinstance(data.get(key, ''), str) for key in ('date', 'competition', 'home', 'away'))):
                raise ValueError()
            ids = set()
            for source in data['sources']:
                sid = source['source_id']
                if (not isinstance(sid, str) or not sid or sid in ids
                        or not isinstance(source['rounds'], list)
                        or type(source['duration_us']) is not int or source['duration_us'] <= 0
                        or type(source['size']) is not int or source['size'] <= 0
                        or not isinstance(source['sha256'], str) or len(source['sha256']) != 64
                        or any(c not in '0123456789abcdef' for c in source['sha256'])
                        or not isinstance(source['locator'], str) or not isinstance(source['name'], str)):
                    raise ValueError()
                ids.add(sid)
                for item in source['rounds']:
                    if set(item) != {'start_time', 'end_time', 'annotate'}:
                        raise ValueError()
                    Round(**item).validate(source['duration_us'])
            return Record(row['game_id'], row['revision'], data)
        except (ValueError, TypeError, KeyError, LibraryError):
            raise LibraryError('比赛记录损坏，已停止写入。请从备份恢复。') from None

    @staticmethod
    def metadata(name, date='', competition='', home='', away=''):
        if not name.strip():
            raise LibraryError('请填写比赛名称。')
        return dict(name=name.strip(), date=date, competition=competition, home=home, away=away)

    def create(self, **metadata):
        data = self.metadata(**metadata)
        data['sources'] = []
        game_id = uuid.uuid4().hex
        try:
            with self._connect() as db:
                db.execute('INSERT INTO games VALUES (?, 1, ?)', (game_id, json.dumps(data, ensure_ascii=False)))
        except sqlite3.Error:
            raise LibraryError('比赛保存失败，请检查磁盘空间和数据库写入权限后重试。') from None
        return game_id

    def games(self):
        try:
            with self._connect() as db:
                return [self._decode(row) for row in db.execute('SELECT * FROM games ORDER BY rowid')]
        except sqlite3.Error:
            raise LibraryError('无法读取比赛列表，请检查数据库或从备份恢复。') from None

    def load(self, game_id):
        try:
            with self._connect() as db:
                row = db.execute('SELECT * FROM games WHERE game_id=?', (game_id,)).fetchone()
                if row is None:
                    raise LibraryError('比赛记录不存在，请重新选择。')
                return self._decode(row)
        except sqlite3.Error:
            raise LibraryError('无法读取比赛记录，请检查数据库或从备份恢复。') from None

    def _update(self, game_id, change, revision=None):
        try:
            with self._connect() as db:
                db.execute('BEGIN IMMEDIATE')
                row = db.execute('SELECT * FROM games WHERE game_id=?', (game_id,)).fetchone()
                if row is None:
                    raise LibraryError('比赛记录不存在。')
                record = self._decode(row)
                if revision is not None and record.revision != revision:
                    raise LibraryError('比赛记录已在另一处更新。当前输入已保留，请重新打开记录再保存。')
                data = copy.deepcopy(record.data)
                result = change(data)
                db.execute('UPDATE games SET revision=revision+1, document=? WHERE game_id=?',
                           (json.dumps(data, ensure_ascii=False), game_id))
                return result
        except sqlite3.Error:
            raise LibraryError('保存失败，请检查磁盘空间、权限或关闭占用数据库的程序后重试。输入已保留。') from None

    def edit_metadata(self, game_id, revision=None, **metadata):
        values = self.metadata(**metadata)
        self._update(game_id, lambda data: data.update(values), revision)

    def link(self, game_id, identity, duration_us):
        if duration_us <= 0:
            raise LibraryError('请等待录像加载完成。')
        def change(data):
            for source in data['sources']:
                if (source['sha256'], source['size']) == (identity['sha256'], identity['size']):
                    source['locator'] = identity['locator']
                    source['name'] = identity['name']
                    return source['source_id']
            sid = uuid.uuid4().hex
            data['sources'].append(dict(identity, source_id=sid, duration_us=duration_us, rounds=[]))
            return sid
        return self._update(game_id, change)

    def save_round(self, game_id, source_id, round_value, index=None, revision=None):
        def change(data):
            source = self.source(data, source_id)
            round_value.validate(source['duration_us'])
            if index is None:
                source['rounds'].append(asdict(round_value))
                return len(source['rounds']) - 1
            if not 0 <= index < len(source['rounds']):
                raise LibraryError('原回合不存在，请重新打开比赛。')
            source['rounds'][index] = asdict(round_value)
            return index
        return self._update(game_id, change, revision)

    @staticmethod
    def source(data, source_id):
        for source in data['sources']:
            if source['source_id'] == source_id:
                return source
        raise LibraryError('源录像分组不存在。')

    def relink(self, game_id, source_id, identity):
        def change(data):
            source = self.source(data, source_id)
            if (source['sha256'], source['size']) != (identity['sha256'], identity['size']):
                raise LibraryError('文件身份不匹配，未更改引用。请选择原录像的完整副本。')
            source['locator'], source['name'] = identity['locator'], identity['name']
        self._update(game_id, change)

    def backup(self, destination):
        if Path(destination).resolve() == self.path.resolve():
            raise LibraryError('备份目标必须与当前数据库不同。')
        try:
            with self._connect() as original, closing(sqlite3.connect(destination)) as target:
                with target:
                    original.backup(target)
        except sqlite3.Error:
            raise LibraryError('数据库备份失败，请检查目标路径。') from None
