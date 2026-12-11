"""Compare two shaped surveys and inspect evidence at shop coordinates."""
from sweepslate.storage import Hold
from sweepslate.vectors import Span, clip

from .reduce import snapshot


class Inspection:
    def __init__(self, files):
        self.files = files

    def report(self, name):
        with self.files.open('survey') as db:
            return snapshot(db, name).report()

    def segment(self, name, start, stop):
        with self.files.open('survey') as db:
            return snapshot(db, name).segment(start, stop)

    def islands(self, name):
        with self.files.open('survey') as db:
            catalog = snapshot(db, name)
            return {'missing': catalog.missing(), 'conflicts': sorted(catalog.conflicts),
                    'islands': catalog.segments()}

    def compare(self, first, second):
        with self.files.open('survey') as db:
            x, y = snapshot(db, first), snapshot(db, second)
        if not x.ready() or not y.ready():
            raise Hold('comparison requires two full surveys')
        if (x.plan.extent, x.plan.divide) != (y.plan.extent, y.plan.divide):
            raise Hold('surveys have a different partition')
        a, b = (view.report()['windows'] for view in (x, y))
        differing = [i for i in x.moves if x.moves[i] != y.moves[i]]
        return {'same_moves': not differing, 'different': differing,
                'stable_windows': [key for key in a if a[key]['motion'] == b[key]['motion']],
                'first': {key: val['motion'] for key, val in a.items()},
                'second': {key: val['motion'] for key, val in b.items()}}

    def overlaps(self, name, start, end):
        with self.files.open('survey') as db:
            current = snapshot(db, name)
            query = Span.read([start, end], current.plan.extent)
            windows = current.plan.windows()
        result = []
        for label, span in windows.items():
            shared = clip(query, span)
            if shared is not None:
                result.append({'piece': label, 'common': shared.pack(), 'steps': shared.width()})
        return {'plan': name, 'query': query.pack(), 'matches': result}

    def trace(self, name, start, stop):
        from sweepslate.vectors import registration, trace

        with self.files.open('survey') as db:
            view = snapshot(db, name)
            span = Span.read([start, stop], view.plan.extent)
            if view.window(span) is None:
                raise Hold('trace includes an unconfirmed step')
            moves = [view.moves[i] for i in range(start, stop)]
        rows = trace(moves)
        for row in rows:
            row['index'] += start
        return {'plan': name, 'span': span.pack(), 'trace': rows, 'registration': registration(moves)}

    def agreement(self, name, windows):
        """Compare what the receiver can verify about each requested span."""
        if not isinstance(windows, list) or not 1 <= len(windows) <= 32:
            raise Hold('inspect one to 32 motion windows')
        with self.files.open('survey') as db:
            view = snapshot(db, name)
            results = []
            for raw in windows:
                span = Span.read(raw, view.plan.extent)
                summary = view.window(span)
                if summary is not None:
                    results.append({'status': 'known', **summary[0].record()})
                    continue
                holes = [i for i in range(span.start, span.stop) if i not in view.moves and i not in view.conflicts]
                disputes = [i for i in sorted(view.conflicts) if span.covers(i)]
                results.append({'status': 'pending', 'span': span.pack(), 'missing': holes, 'conflicts': disputes})
        return {'plan': name, 'results': results}


    def extremes(self, name, start, stop):
        view = self.trace(name, start, stop)
        positions = [(start, [0, 0]), *((row['index']+1, row['to']) for row in view['trace'])]
        ranks = [row['step_sweep'] for row in view['trace']]
        maximum = max(ranks)
        minimum = min(ranks)
        return {'plan': name, 'span': view['span'], 'step_sweep': [minimum, maximum],
                'first_min_step': start+ranks.index(minimum), 'first_max_step': start+ranks.index(maximum),
                'first_furthest': max(positions, key=lambda item: sum(x*x for x in item[1]))[0]}
