"""Local receipt ledgers for the survey and the bench."""
from contextlib import closing, contextmanager
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

SURVEY = '''
CREATE TABLE IF NOT EXISTS plan(name TEXT PRIMARY KEY, layout TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS page(plan TEXT, name TEXT, digest TEXT, PRIMARY KEY(plan,name));
CREATE TABLE IF NOT EXISTS observation(plan TEXT, page TEXT, idx INTEGER, dx INTEGER, dy INTEGER,
    PRIMARY KEY(plan,page,idx));
CREATE INDEX IF NOT EXISTS observation_slot ON observation(plan,idx);
CREATE TABLE IF NOT EXISTS pass(plan TEXT PRIMARY KEY, capsule TEXT NOT NULL);
'''
BENCH = '''
CREATE TABLE IF NOT EXISTS rack(name TEXT PRIMARY KEY, origin TEXT UNIQUE, capsule TEXT NOT NULL,
    polarity INTEGER NOT NULL, generation INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS piece(rack TEXT, label TEXT, progress INTEGER, dx TEXT, dy TEXT, area TEXT,
    confirmed INTEGER, PRIMARY KEY(rack,label));
CREATE TABLE IF NOT EXISTS log(rack TEXT, ref TEXT, payload TEXT NOT NULL, receipt TEXT NOT NULL,
    PRIMARY KEY(rack,ref));
'''


class Hold(ValueError):
    """The request does not fit the selected workroom state."""


def canonical(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'), sort_keys=True)


def fingerprint(value):
    return sha256(canonical(value).encode()).hexdigest()


def token(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 48:
        raise Hold('invalid label')
    if any(not (c.isascii() and (c.isalnum() or c in '._-')) for c in value):
        raise Hold('invalid label')
    return value


def bounded(value, lower, upper):
    if type(value) is not int or not lower <= value <= upper:
        raise Hold('value outside integer range')
    return value


def found(row, subject):
    if row is None:
        raise Hold(f'unknown {subject}')
    return row


class Files:
    def __init__(self, room):
        self.room = Path(room)
        self.room.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def open(self, desk, write=False):
        definitions = {'survey': SURVEY, 'bench': BENCH}
        with closing(sqlite3.connect(self.room/f'{desk}.sqlite', timeout=5)) as db:
            try:
                db.row_factory = sqlite3.Row
                if db.execute('PRAGMA user_version').fetchone()[0] == 0:
                    db.executescript(definitions[desk]+'PRAGMA user_version=1;')
                db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
                yield db
                db.commit()
            except BaseException:
                db.rollback()
                raise
