"""End-to-end exercises for operators using independent workrooms."""
from pathlib import Path
from time import perf_counter

from sweepslate.etch import Station
from sweepslate.fixture import Fixture, Inventory
from sweepslate.fold import Inspection
from sweepslate.permit import Office, read_file
from sweepslate.storage import Files, Hold, bounded
from sweepslate.survey import Pages, Plans

from .samples import CORNER, STRAIGHT, definition, page, request, reverse, sheet_list


class Workshop:
    def __init__(self, home):
        self.home = Path(home)
        measured, apparatus = Files(self.home/'measure'), Files(self.home/'apparatus')
        self.plans, self.pages = Plans(measured), Pages(measured)
        self.inspection, self.office = Inspection(measured), Office(measured)
        self.fixture, self.inventory, self.station = Fixture(apparatus), Inventory(apparatus), Station(apparatus)

    def measure(self, name, data, widths):
        self.plans.register(definition(name, len(data)))
        for part in reversed(list(sheet_list(data, widths))):
            self.pages.ingest(name, part)
        return self.inspection.report(name)

    def handoff(self, name, rack, mode):
        envelope = self.office.issue(name, mode)
        path = self.home/f'{name}-pass.json'
        self.office.export(name, path)
        install = self.fixture.install(rack, read_file(path))
        return {'permit': envelope, 'installed': install}

    def demo(self):
        measured = self.measure('morning', STRAIGHT, [1, 2])
        sent = self.handoff('morning', 'bench', 'master')
        job = request('bench', 'regular', 'main', STRAIGHT)
        receipt = self.station.cut(job)
        cold = Workshop(self.home).station.receipt('bench', 'regular')
        return {'report': measured, 'handoff': sent, 'receipt': receipt, 'cold': cold == receipt}

    def duplicate_trial(self):
        self.measure('layers', STRAIGHT, [2])
        shared = page('overlay', STRAIGHT, 1, 3)
        a = self.pages.ingest('layers', shared)
        b = self.pages.ingest('layers', shared)
        return {'first': a, 'repeat': b, 'evidence': self.pages.evidence('layers'),
                'windows': self.inspection.report('layers')['windows']}

    def independent(self):
        self.measure('parts', STRAIGHT, [3])
        sent = self.handoff('parts', 'rack', 'pair')
        products = [self.station.cut(request('rack', label+'-job', label, commands))
                    for label, commands in [('left', STRAIGHT[:2]), ('right', STRAIGHT[2:])]]
        return {'handoff': sent, 'products': products, 'station': self.station.tally('rack')}

    def quarantine(self):
        self.plans.register(definition('incomplete', len(CORNER)))
        self.pages.ingest('incomplete', page('first', CORNER, 0, 2))
        different = [[2, 0], [2, 2]]
        self.pages.ingest('incomplete', page('overlay', different, 0, 2))
        return self.inspection.islands('incomplete')

    def reverse_demo(self):
        self.measure('switchboard', STRAIGHT, [2, 1])
        self.handoff('switchboard', 'local', 'pair')
        advance = self.station.cut(request('local', 'first', 'left', [STRAIGHT[0]], finish=False))
        turn = self.station.reverse(reverse('local', 'blue-axis', -1))
        second = Workshop(self.home).station.cut(request('local', 'end', 'left', [STRAIGHT[1]]))
        return {'advance': advance, 'turn': turn, 'finish': second, 'parts': self.inventory.overview('local')}

    def bench(self, count):
        count = bounded(count, 2, 600)
        data = [[i%5-2, 0] for i in range(count)]
        before = perf_counter()
        checked = self.measure('speed', data, [17]*(count//17+1))
        elapsed = perf_counter()-before
        self.handoff('speed', 'speed', 'master')
        cut = self.station.cut(request('speed', 'all', 'main', data))
        if not checked['ready'] or cut['state'] != 'confirmed':
            raise Hold('benchmark did not deliver plate')
        return {'steps': count, 'elapsed': elapsed, 'steps_per_second': count/max(elapsed, 1e-9),
                'motion': cut['observed'], 'tally': self.station.tally('speed')}

    def transition_sample(self):
        """Read a partial plate at a separate process boundary and inspect the ledger."""
        offers = self.measure('transfer', STRAIGHT, [1, 1, 2])
        shipment = self.handoff('transfer', 'transfer', 'pair')
        first = self.station.cut(request('transfer', 'one-step', 'left', STRAIGHT[:1], finish=False))
        closed = Workshop(self.home)
        state = closed.inventory.disposition('transfer')
        needed = closed.inventory.target_report('transfer', 'left')
        second = closed.station.cut(request('transfer', 'left-end', 'left', STRAIGHT[1:2]))
        remaining = closed.inventory.disposition('transfer')
        return {'ready': offers['ready'], 'handoff': shipment, 'first': first, 'required': needed,
                'before': state, 'second': second, 'after': remaining,
                'audit': closed.station.check_receipt_chain('transfer', 'left')}

    def transport_compare(self):
        first = self.measure('source-a', STRAIGHT, [1, 2, 1])
        second = self.measure('source-b', STRAIGHT, [2, 2])
        comparison = self.inspection.compare('source-a', 'source-b')
        evidence = self.pages.lineage('source-a')
        return {'ready': first['ready'] and second['ready'], 'comparison': comparison, 'shipping': evidence,
                'windows': self.inspection.agreement('source-a', [[0, 2], [2, 4]])}

    def motion_rehearsal(self):
        self.measure('corners', CORNER, [2, 2])
        first = self.inspection.trace('corners', 0, 4)
        alternate = [CORNER[1], CORNER[0], *CORNER[2:]]
        self.measure('alternate', alternate, [3, 1])
        second = self.inspection.trace('alternate', 0, 4)
        return {'first': first, 'second': second,
                'comparison': self.inspection.compare('corners', 'alternate')}


    def issue_trial(self):
        self.measure('cross-room', STRAIGHT, [1, 3])
        sent = self.handoff('cross-room', 'copy', 'master')
        state = self.office.audit(sent['permit'])
        left = self.inventory.disposition('copy')
        return {'installed': sent['installed'], 'matches_survey': state['matches'],
                'unstarted': left['unstarted'], 'mode': left['mode']}
