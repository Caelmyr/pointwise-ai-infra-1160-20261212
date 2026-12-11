"""Define a physical plate run and its one permitted split."""
from dataclasses import dataclass
import json

from sweepslate.storage import Hold, bounded, canonical, fingerprint, found, token
from sweepslate.vectors import MAX_STEPS, outlets


@dataclass(frozen=True)
class Plan:
    name: str
    extent: int
    divide: int

    @classmethod
    def load(cls, raw):
        if not isinstance(raw, dict) or raw.keys() != {'name', 'extent', 'divide'}:
            raise Hold('invalid plate plan')
        length = bounded(raw['extent'], 2, MAX_STEPS)
        return cls(token(raw['name']), length, bounded(raw['divide'], 1, length-1))

    def record(self):
        return {'name': self.name, 'extent': self.extent, 'divide': self.divide}

    def windows(self):
        return outlets(self.extent, self.divide)


def plan_for(db, label):
    row = found(db.execute('SELECT layout FROM plan WHERE name=?', (token(label),)).fetchone(), 'survey')
    return Plan.load(json.loads(row['layout']))


class Plans:
    def __init__(self, files):
        self.files = files

    def register(self, raw):
        model = Plan.load(raw)
        data = canonical(model.record())
        with self.files.open('survey', write=True) as db:
            new = db.execute('INSERT OR IGNORE INTO plan VALUES (?,?)', (model.name, data)).rowcount
            if plan_for(db, model.name) != model:
                raise Hold('different geometry for existing plan')
        return {'registered': bool(new), 'survey': model.name, 'digest': fingerprint(model.record())}

    def show(self, name):
        with self.files.open('survey') as db:
            model = plan_for(db, name)
        return {**model.record(), 'windows': {key: span.pack() for key, span in model.windows().items()}}

    def names(self):
        with self.files.open('survey') as db:
            return [json.loads(row['layout']) for row in db.execute('SELECT layout FROM plan ORDER BY name')]
