"""Install the physical blank and expose its current drawing registration."""
import json

from sweepslate.permit import validated
from sweepslate.storage import Hold, canonical, found, token


def load(db, name):
    return found(db.execute('SELECT * FROM rack WHERE name=?', (token(name),)).fetchone(), 'fixture')


def capsule(row):
    return validated(json.loads(row['capsule']))


def describe(row):
    packet = json.loads(row['capsule'])
    ticket = validated(packet)
    return {'rack': row['name'], 'material': row['origin'], 'polarity': row['polarity'],
            'generation': row['generation'], 'permit': packet['identity'], 'mode': ticket.mode,
            'piece_steps': ticket.lengths()}


class Fixture:
    def __init__(self, files):
        self.files = files

    def install(self, name, raw):
        name, ticket = token(name), validated(raw)
        text = canonical(raw)
        with self.files.open('bench', write=True) as db:
            previous = db.execute('SELECT * FROM rack WHERE name=?', (name,)).fetchone()
            if previous is not None:
                if previous['capsule'] != text:
                    raise Hold('fixture already holds another material claim')
                return describe(previous)
            if db.execute('SELECT 1 FROM rack WHERE origin=?', (ticket.material(),)).fetchone() is not None:
                raise Hold('physical blank already installed')
            db.execute('INSERT INTO rack VALUES (?,?,?,1,0)', (name, ticket.material(), text))
            db.executemany('INSERT INTO piece VALUES (?,?,0,\'0\',\'0\',\'0\',0)',
                           ((name, label) for label in ticket.targets))
            return describe(load(db, name))

    def status(self, name):
        with self.files.open('bench') as db:
            return describe(load(db, name))

    def roster(self):
        with self.files.open('bench') as db:
            return [describe(row) for row in db.execute('SELECT * FROM rack ORDER BY name')]
