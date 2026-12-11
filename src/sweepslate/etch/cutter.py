"""Process the next local movement window at the mounted fixture."""
from dataclasses import dataclass

from sweepslate.fixture import executed
from sweepslate.storage import Hold, token
from sweepslate.vectors import sketch, steps


@dataclass(frozen=True)
class StrokeRequest:
    rack: str
    ref: str
    piece: str
    moves: list
    finish: bool

    @classmethod
    def read(cls, raw):
        if not isinstance(raw, dict) or raw.keys() != {'rack', 'ref', 'piece', 'moves', 'finish'}:
            raise Hold('invalid cut request')
        if type(raw['finish']) is not bool:
            raise Hold('finish must be boolean')
        return cls(token(raw['rack']), token(raw['ref']), token(raw['piece']), steps(raw['moves']), raw['finish'])


def agreement(actual, expected):
    """A finished piece must reproduce the whole world credential exactly."""
    return (actual.x, actual.y, actual.sweep) == (expected.x, expected.y, expected.sweep)


def perform(request, piece, target, polarity):
    prior = executed(piece)
    width = target.span.width()
    old_count = piece['progress']
    new_count = old_count+len(request.moves)
    if piece['confirmed']:
        return 'already-confirmed', prior, old_count
    if new_count > width or (request.finish and new_count != width) or (not request.finish and new_count == width):
        return 'wrong-window', prior, old_count
    local = sketch(request.moves).turn(polarity)
    actual = prior.stitch(local)
    if request.finish and not agreement(actual, target.motion):
        return 'wrong-sweep', actual, old_count
    return ('confirmed' if request.finish else 'advanced'), actual, new_count
