import json
import sqlite3
import unittest
import uuid
from contextlib import closing
from pathlib import Path
from player.library import Store, Round, LibraryError
from player.identity import identify


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.path = Path('.local/library-tests') / f'{uuid.uuid4().hex}.sqlite3'
        self.store = Store(self.path)

    def test_create_metadata_and_two_source_groups_one_game_row(self):
        with self.assertRaises(LibraryError):
            self.store.create(name=' ')
        gid = self.store.create(name='比赛', date='2026-11-12', home='主队')
        one = identify('.local/samples/h264-aac.mkv')
        two = identify('.local/samples/h264-silent.mkv')
        sid = self.store.link(gid, one, 130000000)
        self.assertEqual(sid, self.store.link(gid, one, 130000000))
        self.assertNotEqual(sid, self.store.link(gid, two, 130000000))
        record = self.store.load(gid)
        self.store.edit_metadata(gid, record.revision, name='更名', date='2026-11-13')
        restarted = Store(self.path).load(gid)
        self.assertEqual(restarted.data['name'], '更名')
        self.assertEqual(len(restarted.data['sources']), 2)
        with closing(sqlite3.connect(self.path)) as db, db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM games').fetchone()[0], 1)

    def test_corrupt_and_unknown_version_are_not_overwritten(self):
        self.path.write_bytes(b'not a database')
        with self.assertRaises(LibraryError):
            Store(self.path)
        self.assertEqual(self.path.read_bytes(), b'not a database')
        other = self.path.with_name(uuid.uuid4().hex + '.sqlite3')
        with closing(sqlite3.connect(other)) as db, db:
            db.execute('PRAGMA user_version=99')
        with self.assertRaises(LibraryError):
            Store(other)

    def test_two_sources_rounds_long_text_and_consistent_backup(self):
        gid = self.store.create(name='同场两源')
        ids = [self.store.link(gid, identify('.local/samples/' + name), 130000000)
               for name in ('h264-aac.mkv', 'h264-silent.mp4')]
        text = '多行\n\n原文\r\n' * 10000
        for sid in ids:
            self.store.save_round(gid, sid, Round(1000000, 2000000, text))
        backup = self.path.with_name(uuid.uuid4().hex + '.sqlite3')
        self.store.backup(backup)
        restored = Store(backup).load(gid)
        self.assertEqual(len(restored.data['sources']), 2)
        for source in restored.data['sources']:
            self.assertEqual(source['rounds'], [dict(start_time=1000000, end_time=2000000, annotate=text)])
        self.assertEqual(len(Store(backup).games()), 1)


if __name__ == '__main__':
    unittest.main()
