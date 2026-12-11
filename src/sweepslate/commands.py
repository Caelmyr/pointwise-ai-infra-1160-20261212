"""Public terminal operations for both workrooms."""
import argparse
from functools import cache

from .etch import Station
from .fixture import Fixture, Inventory
from .fold import Inspection
from .permit import Office, compare_cards, manifest, preview, read_file
from .storage import Files
from .survey import Pages, Plans
from .workshop import Workshop, read_payload


def actions(room):
    files = Files(room)
    plans, pages, check = Plans(files), Pages(files), Inspection(files)
    office, fixture, inventory = Office(files), Fixture(files), Inventory(files)
    station, workshop = Station(files), Workshop(room)
    return {
        'register': lambda file: plans.register(read_payload(file)), 'plan': plans.show, 'plans': plans.names,
        'ingest': lambda name, file: pages.ingest(name, read_payload(file)),
        'evidence': pages.evidence, 'owners': pages.owners, 'lineage': pages.lineage, 'redundancy': pages.redundancy,
        'report': check.report, 'segment': check.segment, 'islands': check.islands,
        'trace': check.trace, 'agreement': lambda name, file: check.agreement(name, read_payload(file)),
        'extremes': check.extremes, 'compare': check.compare, 'overlap': check.overlaps,
        'issue': office.issue, 'export': office.export, 'permit': office.lookup,
        'compare-permits': lambda a, b: compare_cards(read_file(a), read_file(b)),
        'target': lambda file, label: preview(read_file(file), label), 'audit': lambda file: office.audit(read_file(file)), 'manifest': lambda file: manifest(read_file(file)),
        'install': lambda name, file: fixture.install(name, read_file(file)), 'fixture': fixture.status,
        'fixtures': fixture.roster, 'piece': inventory.inspect, 'inventory': inventory.overview,
        'disposition': inventory.disposition, 'remaining-target': inventory.target_report,
        'fit-window': inventory.match, 'same-mount': inventory.same_mount, 'marks': inventory.piece_marks, 'available': inventory.available, 'locate': inventory.locate,
        'cut': lambda file: station.cut(read_payload(file)),
        'reverse': lambda file: station.reverse(read_payload(file)), 'receipt': station.receipt,
        'sessions': station.sessions, 'delivered': station.delivered, 'check-ledger': station.check_receipt_chain, 'history': station.history, 'tally': station.tally,
        'demo': workshop.demo, 'overlap-demo': workshop.duplicate_trial, 'pair-demo': workshop.independent,
        'fault-replay': workshop.quarantine, 'reverse-demo': workshop.reverse_demo, 'handoff-demo': workshop.transition_sample,
        'transport-demo': workshop.transport_compare, 'trace-demo': workshop.motion_rehearsal, 'issue-demo': workshop.issue_trial, 'bench': workshop.bench,
    }


ARGUMENTS = {
    'register': 'file', 'plan': 'name', 'plans': '', 'ingest': 'name file', 'evidence': 'name',
    'lineage': 'name', 'redundancy': 'name page', 'trace': 'name start:int stop:int', 'extremes': 'name start:int stop:int',
    'agreement': 'name file', 'owners': 'name index:int', 'report': 'name', 'segment': 'name start:int stop:int', 'islands': 'name',
    'compare': 'first second', 'overlap': 'name start:int stop:int', 'issue': 'name mode:str:master',
    'target': 'file label', 'compare-permits': 'first second', 'export': 'name dest', 'permit': 'name', 'audit': 'file', 'manifest': 'file', 'install': 'name file',
    'fit-window': 'name start:int stop:int', 'same-mount': 'first second', 'remaining-target': 'name label',
    'marks': 'name label start:int stop:int', 'disposition': 'name', 'fixture': 'name', 'fixtures': '', 'piece': 'name label', 'inventory': 'name', 'available': 'name',
    'locate': 'name label index:int', 'cut': 'file', 'reverse': 'file', 'receipt': 'name key',
    'delivered': 'name', 'sessions': 'name', 'check-ledger': 'name label', 'history': 'name', 'tally': 'name', 'demo': '', 'overlap-demo': '', 'pair-demo': '',
    'fault-replay': '', 'reverse-demo': '', 'handoff-demo': '', 'transport-demo': '', 'trace-demo': '', 'issue-demo': '', 'bench': 'count:int:51',
}


@cache
def parser():
    cli = argparse.ArgumentParser(prog='sweepslate')
    cli.add_argument('--room', default='work/default')
    sub = cli.add_subparsers(dest='command', required=True)
    for name, arguments in ARGUMENTS.items():
        item = sub.add_parser(name)
        for term in arguments.split():
            key, *flags = term.split(':')
            options = {}
            if flags:
                convert = {'int': int, 'str': str}[flags[0]]
                options['type'] = convert
                if len(flags) == 2:
                    options.update(nargs='?', default=convert(flags[1]))
            item.add_argument(key, **options)
    sub.add_parser('serve').add_argument('--port', type=int, default=23610)
    return cli
