"""Preserve evidence from overlapping transport sheets."""
from collections import defaultdict

from sweepslate.storage import Hold, bounded, fingerprint, token
from sweepslate.vectors import gaps, runs, steps

from .plan import plan_for


def sightings(db, name):
    rows = db.execute('SELECT idx,dx,dy,page FROM observation WHERE plan=? ORDER BY idx,page', (name,))
    gathered = defaultdict(dict)
    for row in rows:
        entry = gathered[row['idx']]
        entry[row['page']] = (row['dx'], row['dy'])
    return gathered


def flatten(gathered):
    canonical_moves, conflicts = {}, {}
    for idx, incoming in gathered.items():
        choices = set(incoming.values())
        if len(choices) == 1:
            canonical_moves[idx] = choices.pop()
        else:
            conflicts[idx] = sorted(choices)
    return canonical_moves, conflicts


class Pages:
    def __init__(self, files):
        self.files = files

    def ingest(self, name, raw):
        if not isinstance(raw, dict) or raw.keys() != {'page', 'start', 'moves'}:
            raise Hold('invalid transport page')
        label = token(raw['page'])
        vectors = steps(raw['moves'])
        digest = fingerprint(raw)
        with self.files.open('survey', write=True) as db:
            plan = plan_for(db, name)
            begin = bounded(raw['start'], 0, plan.extent-1)
            if begin+len(vectors) > plan.extent:
                raise Hold('page extends beyond physical plan')
            old = db.execute('SELECT digest FROM page WHERE plan=? AND name=?', (name, label)).fetchone()
            if old is not None:
                if old['digest'] != digest:
                    raise Hold('page name has conflicting contents')
                return {'new': False, 'digest': digest, 'width': len(vectors)}
            db.execute('INSERT INTO page VALUES (?,?,?)', (name, label, digest))
            db.executemany('INSERT INTO observation VALUES (?,?,?,?,?)',
                           ((name, label, i, x, y) for i, (x, y) in enumerate(vectors, begin)))
        return {'new': True, 'digest': digest, 'width': len(vectors)}

    def evidence(self, name):
        with self.files.open('survey') as db:
            plan = plan_for(db, name)
            seen = sightings(db, name)
        unique, conflicts = flatten(seen)
        return {'plan': name, 'visible': [span.pack() for span in runs(sorted(seen))],
                'missing': gaps(plan.extent, seen), 'disputed': conflicts,
                'duplicated': [i for i, values in seen.items() if len(values) > 1], 'unanimous': len(unique)}

    def owners(self, name, index):
        with self.files.open('survey') as db:
            plan = plan_for(db, name)
            index = bounded(index, 0, plan.extent-1)
            rows = db.execute('SELECT page,dx,dy FROM observation WHERE plan=? AND idx=? ORDER BY page',
                              (name, index)).fetchall()
        return {'index': index, 'witnesses': {row['page']: [row['dx'], row['dy']] for row in rows}}

    def lineage(self, name):
        with self.files.open('survey') as db:
            plan = plan_for(db, name)
            shipping = db.execute('SELECT name,digest FROM page WHERE plan=? ORDER BY name', (name,)).fetchall()
            observed = sightings(db, name)
        covered = defaultdict(list)
        for idx, sources in observed.items():
            for source in sources:
                covered[source].append(idx)
        sheets = []
        for row in shipping:
            indices = covered[row['name']]
            sheets.append({'page': row['name'], 'digest': row['digest'],
                           'ownership': [span.pack() for span in runs(indices)],
                           'sole_reads': sum(len(observed[i]) == 1 for i in indices)})
        return {'plan': plan.record(), 'sheets': sheets}

    def redundancy(self, name, target):
        """Determine where a survey depends solely on one transport sheet."""
        target = token(target)
        with self.files.open('survey') as db:
            plan_for(db, name)
            incoming = sightings(db, name)
        mine, missing, settled, unresolved = [], [], [], []
        for index, by_page in incoming.items():
            if target not in by_page:
                continue
            mine.append(index)
            backups = {value for page, value in by_page.items() if page != target}
            if not backups:
                missing.append(index)
            elif len(backups) == 1:
                settled.append(index)
            else:
                unresolved.append(index)
        if not mine:
            raise Hold('unknown survey sheet')
        unsupported = [span.pack() for span in runs(missing)]
        return {'plan': name, 'page': target, 'covered': [span.pack() for span in runs(mine)],
                'unsupported_ranges': unsupported, 'affected': len(mine), 'missing_without': missing,
                'unambiguous_without': settled, 'disputed_without': unresolved}
