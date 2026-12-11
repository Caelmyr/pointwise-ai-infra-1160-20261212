"""Exact local motion summaries and independent path diagnostics."""
from dataclasses import dataclass

from sweepslate.storage import Hold, bounded

MAX_STEP = 2**50
MAX_STEPS = 4096
MAX_DISPLACEMENT = MAX_STEP*MAX_STEPS
MAX_SWEEP = MAX_DISPLACEMENT**2


@dataclass(frozen=True)
class Motion:
    x: int = 0
    y: int = 0
    sweep: int = 0

    def pack(self):
        return [self.x, self.y, self.sweep]

    def stitch(self, second):
        """Attach a stroke measured from its own origin to this one.

        The second summary is local to its own start, so its signed sweep must
        be translated by the cross product of this stroke's endpoint with the
        second stroke's local endpoint.  Omitting it would only be correct for
        straight collinear strokes.
        """
        return Motion(self.x+second.x, self.y+second.y,
                      self.sweep+second.sweep+self.x*second.y-self.y*second.x)

    def turn(self, direction):
        return Motion(self.x, self.y*direction, self.sweep*direction)

    @classmethod
    def from_record(cls, raw):
        if not isinstance(raw, list) or len(raw) != 3:
            raise Hold('invalid motion record')
        x = bounded(raw[0], -MAX_DISPLACEMENT, MAX_DISPLACEMENT)
        y = bounded(raw[1], -MAX_DISPLACEMENT, MAX_DISPLACEMENT)
        area = bounded(raw[2], -MAX_SWEEP, MAX_SWEEP)
        return cls(x, y, area)


def steps(raw, cap=MAX_STEPS):
    if not isinstance(raw, list) or not 1 <= len(raw) <= cap:
        raise Hold('invalid step count')
    points = []
    for part in raw:
        if not isinstance(part, list) or len(part) != 2:
            raise Hold('steps are integer coordinate pairs')
        points.append(tuple(bounded(x, -MAX_STEP, MAX_STEP) for x in part))
    return points


def sketch(moves):
    """Local numeric witness for one contiguous stroke."""
    x = y = area = 0
    for dx, dy in moves:
        area += x*dy-y*dx
        x, y = x+dx, y+dy
    return Motion(x, y, area)


def path(moves):
    x = y = 0
    yield x, y
    for dx, dy in moves:
        x, y = x+dx, y+dy
        yield x, y


def bounds(moves):
    vertices = list(path(moves))
    x, y = zip(*vertices)
    return {'x': [min(x), max(x)], 'y': [min(y), max(y)], 'points': len(vertices)}


def handed(motion):
    return 'positive' if motion.sweep > 0 else 'negative' if motion.sweep < 0 else 'flat'


def magnitude(moves):
    return sum(abs(x)+abs(y) for x, y in moves)


def trace(moves):
    """Compare every step with the origin-closed path for a gauge report."""
    rows = []
    x, y, area = 0, 0, 0
    for index, (dx, dy) in enumerate(moves):
        advance = x*dy-y*dx
        previous = [x, y]
        x, y = x+dx, y+dy
        area += advance
        rows.append({'index': index, 'from': previous, 'to': [x, y],
                     'step_sweep': advance, 'running_sweep': area})
    return rows


def registration(moves):
    """Envelope and signed contribution for each quadrant of a rehearsal."""
    values = list(moves)
    sectors = {'upper': 0, 'lower': 0, 'same-level': 0}
    count = {'forward': 0, 'backward': 0, 'stationary': 0, 'vertical': 0}
    for row in trace(values):
        first, last = row['from'], row['to']
        if last[1] > first[1]:
            key = 'upper'
        elif last[1] < first[1]:
            key = 'lower'
        else:
            key = 'same-level'
        sectors[key] += row['step_sweep']
        if last[0] > first[0]:
            count['forward'] += 1
        elif last[0] < first[0]:
            count['backward'] += 1
        else:
            count['vertical' if last[1] != first[1] else 'stationary'] += 1
    signed_total = sum(sectors.values())
    return {'bounds': bounds(values), 'direction_counts': count, 'sweep_by_y_direction': sectors,
            'total_sweep': signed_total}
