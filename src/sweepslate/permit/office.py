"""Freeze one fulfilment mode and carry the surveyed targets across rooms."""
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from sweepslate.fold import snapshot
from sweepslate.storage import Hold, canonical, found

from .card import Capsule, Target, choice, validated


class Office:
    def __init__(self, files):
        self.files = files

    def issue(self, name, mode='master'):
        names = choice(mode)
        with self.files.open('survey', write=True) as db:
            already = db.execute('SELECT capsule FROM pass WHERE plan=?', (name,)).fetchone()
            if already:
                saved = json.loads(already['capsule'])
                if saved['body']['mode'] != mode:
                    raise Hold('material has already been reserved in a different shape')
                return saved
            evidence = snapshot(db, name)
            if not evidence.ready():
                raise Hold('survey has missing or disputed motion')
            expected = {}
            intervals = evidence.plan.windows()
            for label in names:
                result, _ = evidence.window(intervals[label])
                expected[label] = Target(result.span, result.motion)
            number = Capsule(evidence.plan, mode, evidence.evidence(), expected).seal()
            db.execute('INSERT INTO pass VALUES (?,?)', (name, canonical(number)))
        return number

    def lookup(self, name):
        with self.files.open('survey') as db:
            row = found(db.execute('SELECT capsule FROM pass WHERE plan=?', (name,)).fetchone(), 'frozen permit')
            return json.loads(row['capsule'])

    def export(self, name, dest):
        data = self.lookup(name)
        dest = Path(dest)
        with NamedTemporaryFile('w', encoding='utf-8', dir=dest.parent, delete=False) as file:
            temp = Path(file.name)
            try:
                file.write(canonical(data)+'\n')
                file.flush()
                os.fsync(file.fileno())
                temp.replace(dest)
            finally:
                temp.unlink(missing_ok=True)
        return {'identity': data['identity'], 'file': str(dest)}

    def audit(self, data):
        live = validated(data)
        with self.files.open('survey') as db:
            latest = snapshot(db, live.material())
        return {'identity': data['identity'], 'original': live.evidence,
                'now': latest.evidence(), 'matches': live.evidence == latest.evidence(),
                'missing': latest.missing(), 'conflicts': sorted(latest.conflicts)}


def read_file(path):
    with Path(path).open('rb') as file:
        raw = file.read(16385)
    if len(raw) > 16384:
        raise Hold('permit file too large')
    data = json.loads(raw)
    validated(data)
    return data


def manifest(envelope):
    ticket = validated(envelope)
    return {'material': ticket.material(), 'identity': envelope['identity'], 'piece_steps': ticket.lengths(),
            'scope': ticket.mode, 'evidence': ticket.evidence}


def compare_cards(first, second):
    left, right = validated(first), validated(second)
    shared = left.targets.keys() & right.targets.keys()
    return {'same_material': left.material() == right.material(), 'same_evidence': left.evidence == right.evidence,
            'same_scope': left.mode == right.mode, 'same_ticket': first['identity'] == second['identity'],
            'different_targets': [key for key in sorted(shared) if left.targets[key] != right.targets[key]],
            'only_first': sorted(left.targets.keys()-shared), 'only_second': sorted(right.targets.keys()-shared)}


def preview(envelope, label):
    ticket = validated(envelope)
    target = found(ticket.targets.get(label), 'permit piece')
    return {'identity': envelope['identity'], 'material': ticket.material(), 'piece': label,
            'window_steps': target.span.width(), 'axis_world': target.motion.pack()[:2],
            'world_sweep': target.motion.sweep}
