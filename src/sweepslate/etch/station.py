"""Atomic cut, lens reversal, and idempotent physical receipts."""
from collections import Counter
import json

from sweepslate.fixture import capsule, describe, load, physical, piece_for
from sweepslate.storage import Hold, bounded, canonical, found, token

from .cutter import StrokeRequest, perform


def prior(db, name, ref, action, raw):
    row = db.execute('SELECT payload,receipt FROM log WHERE rack=? AND ref=?', (name, ref)).fetchone()
    if row is None:
        return None
    if row['payload'] != canonical([action, raw]):
        raise Hold('request reference has different input')
    return json.loads(row['receipt'])


def append(db, name, ref, action, raw, receipt):
    db.execute('INSERT INTO log VALUES (?,?,?,?)', (name, ref, canonical([action, raw]), canonical(receipt)))


class Station:
    def __init__(self, files):
        self.files = files

    def cut(self, raw):
        request = StrokeRequest.read(raw)
        with self.files.open('bench', write=True) as db:
            rack = load(db, request.rack)
            replay = prior(db, request.rack, request.ref, 'cut', raw)
            if replay is not None:
                return replay
            row = piece_for(db, request.rack, request.piece)
            target = capsule(rack).targets[request.piece]
            state, actual, count = perform(request, row, target, rack['polarity'])
            if state in ('advanced', 'confirmed'):
                db.execute('UPDATE piece SET progress=?,dx=?,dy=?,area=?,confirmed=? WHERE rack=? AND label=?',
                           (count, *map(str, actual.pack()), int(state == 'confirmed'), request.rack, request.piece))
            receipt = {'action': 'cut', 'state': state, 'fixture': describe(rack), 'ref': request.ref,
                       'observed': actual.pack(), 'before': physical(row, target),
                       'after': physical(piece_for(db, request.rack, request.piece), target)}
            append(db, request.rack, request.ref, 'cut', raw, receipt)
            return receipt

    def reverse(self, raw):
        if not isinstance(raw, dict) or raw.keys() != {'rack', 'ref', 'polarity'}:
            raise Hold('invalid reversal request')
        name, key = token(raw['rack']), token(raw['ref'])
        polarity = bounded(raw['polarity'], -1, 1)
        if not polarity:
            raise Hold('polarity must be +1 or -1')
        with self.files.open('bench', write=True) as db:
            rack = load(db, name)
            replay = prior(db, name, key, 'reverse', raw)
            if replay is not None:
                return replay
            changed = rack['polarity'] != polarity
            if changed:
                db.execute('UPDATE rack SET polarity=?,generation=generation+1 WHERE name=?', (polarity, name))
            current = load(db, name)
            receipt = {'action': 'reverse', 'state': 'reversed' if changed else 'unchanged', 'ref': key,
                       'previous': rack['polarity'], 'fixture': describe(current)}
            append(db, name, key, 'reverse', raw, receipt)
            return receipt

    def receipt(self, name, key):
        with self.files.open('bench') as db:
            load(db, name)
            row = found(db.execute('SELECT receipt FROM log WHERE rack=? AND ref=?',
                                   (name, token(key))).fetchone(), 'work receipt')
        return json.loads(row['receipt'])

    def history(self, name):
        with self.files.open('bench') as db:
            load(db, name)
            return [json.loads(row['receipt']) for row in db.execute(
                'SELECT receipt FROM log WHERE rack=? ORDER BY rowid', (name,))]

    def tally(self, name):
        records = self.history(name)
        outcomes = Counter(row['state'] for row in records)
        completed = [row['after']['piece'] for row in records if row['state'] == 'confirmed']
        return {'rack': name, 'actions': dict(outcomes), 'pieces': completed, 'receipts': len(records)}

    def sessions(self, name):
        """Group receipts by the actual fixture generation at execution."""
        by_generation = {}
        for action in self.history(name):
            stamp = action['fixture']['generation']
            state = by_generation.setdefault(stamp, {'polarity': action['fixture']['polarity'],
                                                      'completed': [], 'actions': []})
            state['actions'].append({'ref': action['ref'], 'state': action['state']})
            if action['state'] == 'confirmed':
                state['completed'].append(action['after']['piece'])
        return {'rack': name, 'generations': by_generation}

    def check_receipt_chain(self, name, label):
        """Verify saved progress receipts form a coherent high-water sequence."""
        accepted = {'advanced', 'confirmed'}
        previous, bad, successful = None, [], []
        for row in self.history(name):
            if row['action'] != 'cut' or row['before']['piece'] != label:
                continue
            start, stop = row['before'], row['after']
            if previous is not None and previous != start:
                bad.append({'ref': row['ref'], 'kind': 'missing-predecessor'})
            if (row['state'] in accepted) != (stop['count'] > start['count']):
                bad.append({'ref': row['ref'], 'kind': 'invalid-progress'})
            if row['state'] in accepted:
                successful.append({'ref': row['ref'], 'count': stop['count'], 'observed': stop['executed']})
            previous = stop
        return {'rack': name, 'piece': label, 'valid': not bad,
                'issues': bad, 'successful': successful, 'last': previous}


    def delivered(self, name):
        """Recall confirmed pieces with their physical witnesses and receipt names."""
        completed = []
        for row in self.history(name):
            if row['state'] == 'confirmed':
                completed.append({'piece': row['after']['piece'], 'ref': row['ref'],
                                  'motion': row['observed'], 'generation': row['fixture']['generation']})
        return {'rack': name, 'completed': completed}
