"""Inspect canonical indexed evidence and fold its contiguous slices."""
from dataclasses import dataclass

from sweepslate.storage import Hold, fingerprint
from sweepslate.survey import flatten, plan_for, sightings
from sweepslate.vectors import Motion, Span, examine, gaps, handed, runs, sketch


@dataclass(frozen=True)
class Stroke:
    span: Span
    motion: Motion

    def record(self):
        return {'span': self.span.pack(), 'motion': self.motion.pack(), 'hand': handed(self.motion)}


def reduce_spans(ordered, span):
    """Stream the canonical tape in short contiguous work slices."""
    chunks = []
    result = Motion()
    for start in range(span.start, span.stop, 2):
        end = min(start+2, span.stop)
        local = sketch(ordered[i] for i in range(start, end))
        result = result.stitch(local)
        chunks.append(Stroke(Span(start, end), local))
    return Stroke(span, result), chunks


@dataclass(frozen=True)
class Readout:
    plan: object
    moves: dict
    conflicts: dict

    def missing(self):
        return gaps(self.plan.extent, self.moves.keys() | self.conflicts.keys())

    def ready(self):
        return not self.conflicts and len(self.moves) == self.plan.extent

    def evidence(self):
        if not self.ready():
            return None
        return fingerprint([self.plan.record(), [self.moves[i] for i in range(self.plan.extent)]])

    def window(self, span):
        if any(i not in self.moves for i in range(span.start, span.stop)):
            return None
        return reduce_spans(self.moves, span)

    def report(self):
        values = {}
        for tag, span in self.plan.windows().items():
            computed = self.window(span)
            if computed is None:
                values[tag] = {'span': span.pack(), 'motion': None}
            else:
                total, chunks = computed
                values[tag] = {**total.record(), 'chunks': [chunk.record() for chunk in chunks]}
        return {'plan': self.plan.record(), 'ready': self.ready(), 'certificate': self.evidence(),
                'missing': self.missing(), 'conflicts': sorted(self.conflicts), 'windows': values}

    def segment(self, begin, end):
        span = Span.read([begin, end], self.plan.extent)
        if self.window(span) is None:
            raise Hold('cannot inspect incomplete physical stroke')
        data = [self.moves[i] for i in range(begin, end)]
        return {'span': span.pack(), **examine(data)}

    def segments(self):
        return [self.segment(span.start, span.stop) for span in runs(sorted(self.moves))]


def snapshot(db, name):
    plan = plan_for(db, name)
    moves, conflicts = flatten(sightings(db, name))
    return Readout(plan, moves, conflicts)
