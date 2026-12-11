"""Inspect the physical prefix and remaining work on the installed blank."""
from sweepslate.storage import Hold, found, token
from sweepslate.vectors import Motion

from .rack import capsule, describe, load


def piece_for(db, name, label):
    return found(db.execute('SELECT * FROM piece WHERE rack=? AND label=?',
                            (name, token(label))).fetchone(), 'physical piece')


def executed(row):
    return Motion(int(row['dx']), int(row['dy']), int(row['area']))


def physical(row, target):
    left = target.span.start+row['progress']
    return {'piece': row['label'], 'target': target.entry(), 'executed': executed(row).pack(),
            'count': row['progress'], 'remaining': [left, target.span.stop], 'confirmed': bool(row['confirmed'])}


class Inventory:
    def __init__(self, files):
        self.files = files

    def inspect(self, name, label):
        with self.files.open('bench') as db:
            rack = load(db, name)
            row = piece_for(db, name, label)
            return {'fixture': describe(rack), **physical(row, capsule(rack).targets[label])}

    def overview(self, name):
        with self.files.open('bench') as db:
            row = load(db, name)
            targets = capsule(row).targets
            listing = [physical(item, targets[item['label']]) for item in db.execute(
                'SELECT * FROM piece WHERE rack=? ORDER BY label', (name,))]
        return {'fixture': describe(row), 'pieces': listing, 'confirmed': sum(p['confirmed'] for p in listing),
                'total_executed_moves': sum(p['count'] for p in listing)}

    def available(self, name):
        view = self.overview(name)
        unfinished = [p for p in view['pieces'] if not p['confirmed']]
        return {'rack': name, 'generation': view['fixture']['generation'],
                'remaining': {row['piece']: row['remaining'] for row in unfinished},
                'unused_pieces': [row['piece'] for row in unfinished if row['count'] == 0]}

    def locate(self, name, label, physical_index):
        view = self.inspect(name, label)
        left, right = view['target']['span']
        if type(physical_index) is not int or not left <= physical_index < right:
            raise Hold('index outside installed piece')
        return {'rack': name, 'piece': label, 'index': physical_index,
                'executed': physical_index < view['remaining'][0],
                'confirmed': view['confirmed']}

    def disposition(self, name):
        """Give the operator the actual material shape and its consumption state."""
        state = self.overview(name)
        available, in_process, delivered = [], [], []
        for piece in state['pieces']:
            if piece['confirmed']:
                delivered.append(piece['piece'])
            elif piece['count']:
                in_process.append({'piece': piece['piece'], 'next': piece['remaining'][0]})
            else:
                available.append({'piece': piece['piece'], 'span': piece['target']['span']})
        return {'rack': name, 'material': state['fixture']['material'], 'mode': state['fixture']['mode'],
                'unstarted': available, 'in_process': in_process, 'delivered': delivered}

    def target_report(self, name, label):
        current = self.inspect(name, label)
        direction = current['fixture']['polarity']
        goal = current['target']['motion']
        performed = current['executed']
        desired = [goal[0]-performed[0], goal[1]-performed[1]]
        return {'rack': name, 'piece': label, 'polarity': direction, 'world_endpoint': goal[:2],
                'world_position': performed[:2], 'remaining_endpoint': desired,
                'local_endpoint': [desired[0], desired[1]*direction],
                'expected_world_sweep': goal[2], 'committed_world_sweep': performed[2],
                'steps_left': current['remaining'][1]-current['remaining'][0]}

    def match(self, name, start, stop):
        """Find the installed physical pieces that can cover an inquiry."""
        from sweepslate.vectors import Span, clip

        inquiry = Span.read([start, stop])
        state = self.overview(name)
        intersections = []
        for piece in state['pieces']:
            active = Span(*piece['remaining'])
            common = clip(active, inquiry)
            if common is not None:
                intersections.append({'piece': piece['piece'], 'span': common.pack(), 'steps': common.width()})
        count = sum(item['steps'] for item in intersections)
        return {'rack': name, 'query': inquiry.pack(), 'work_left': count, 'parts': intersections}

    def same_mount(self, first, second):
        left, right = self.overview(first), self.overview(second)
        return {'first': first, 'second': second, 'same_claim': left['fixture']['permit'] == right['fixture']['permit'],
                'same_mode': left['fixture']['mode'] == right['fixture']['mode'],
                'same_progress': left['total_executed_moves'] == right['total_executed_moves'],
                'first_delivered': left['confirmed'], 'second_delivered': right['confirmed']}


    def piece_marks(self, name, label, start, stop):
        """Split an inquiry into already etched and still available portions."""
        from sweepslate.vectors import Span, clip

        mounted = self.inspect(name, label)
        bounds = Span(*mounted['target']['span'])
        query = Span.read([start, stop])
        relevant = clip(query, bounds)
        if relevant is None:
            raise Hold('window is disjoint from this piece')
        current = mounted['remaining'][0]
        before = clip(relevant, Span(bounds.start, current))
        after = clip(relevant, Span(current, bounds.stop))
        etched_steps = before.width() if before else 0
        remaining_steps = after.width() if after else 0
        return {'rack': name, 'piece': label, 'requested': query.pack(), 'material_range': relevant.pack(),
                'etched': before.pack() if before else None, 'remaining': after.pack() if after else None,
                'etched_steps': etched_steps, 'remaining_steps': remaining_steps,
                'outside_steps': query.width()-relevant.width(), 'confirmed': mounted['confirmed']}
