"""Create named transfer sheets from numbered sample strokes."""
import json
from pathlib import Path

from sweepslate.storage import Hold, bounded
from sweepslate.vectors import MAX_STEPS

STRAIGHT = [[2, 0], [1, 0], [-1, 0], [1, 0]]
CORNER = [[2, 0], [0, 2], [-1, 0], [0, -2]]


def definition(name, length, split=None):
    return {'name': name, 'extent': length, 'divide': length//2 if split is None else split}


def page(name, data, start, stop):
    return {'page': name, 'start': start, 'moves': data[start:stop]}


def request(rack, key, piece, moves, finish=True):
    return {'rack': rack, 'ref': key, 'piece': piece, 'moves': moves, 'finish': finish}


def reverse(rack, key, polarity):
    return {'rack': rack, 'ref': key, 'polarity': polarity}


def sheet_list(moves, widths):
    if not isinstance(widths, (list, tuple)) or not widths:
        raise Hold('specify transport widths')
    begin, count = 0, 0
    for count, width in enumerate(widths, 1):
        size = bounded(width, 1, MAX_STEPS)
        if begin == len(moves):
            break
        yield page(f'sheet-{count}', moves, begin, begin+size)
        begin = min(begin+size, len(moves))
    if begin < len(moves):
        yield page(f'sheet-{count+1}', moves, begin, len(moves))


def read_payload(path):
    with Path(path).open('rb') as file:
        raw = file.read(262145)
    if len(raw) > 262144:
        raise Hold('JSON command file is too big')
    return json.loads(raw)
