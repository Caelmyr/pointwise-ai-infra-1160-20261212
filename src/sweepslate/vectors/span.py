"""Half-open windows over physically numbered steps."""
from dataclasses import dataclass

from sweepslate.storage import Hold, bounded

from .motion import MAX_STEPS, bounds, magnitude, sketch


@dataclass(frozen=True)
class Span:
    start: int
    stop: int

    @classmethod
    def read(cls, raw, limit=MAX_STEPS):
        if not isinstance(raw, list) or len(raw) != 2:
            raise Hold('window needs two indices')
        left, right = (bounded(a, 0, limit) for a in raw)
        if left >= right:
            raise Hold('window must have positive width')
        return cls(left, right)

    def pack(self):
        return [self.start, self.stop]

    def width(self):
        return self.stop-self.start

    def covers(self, index):
        return self.start <= index < self.stop


def runs(indices):
    start = previous = None
    for index in indices:
        if start is None:
            start = index
        elif index != previous+1:
            yield Span(start, previous+1)
            start = index
        previous = index
    if start is not None:
        yield Span(start, previous+1)


def examine(moves):
    summary = sketch(moves)
    return {'motion': summary.pack(), 'bounds': bounds(moves), 'travel': magnitude(moves)}


def clip(span, limit):
    left = max(span.start, limit.start)
    right = min(span.stop, limit.stop)
    return Span(left, right) if left < right else None


def partition(length, cut):
    bounded(length, 2, MAX_STEPS)
    bounded(cut, 1, length-1)
    return [Span(0, cut), Span(cut, length)]


def gaps(length, occupied):
    missing = (i for i in range(length) if i not in occupied)
    return [item.pack() for item in runs(missing)]


def outlets(length, cut):
    first, second = partition(length, cut)
    return {'main': Span(0, length), 'left': first, 'right': second}


def positions(spans):
    return [index for span in spans for index in range(span.start, span.stop)]
