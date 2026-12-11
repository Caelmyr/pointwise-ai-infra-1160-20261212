"""Integration coverage for original material, inquiry windows and recovery."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json

from support import CORNER, STRAIGHT, Room, definition, page, request, reverse
from sweepslate.__main__ import main
from sweepslate.storage import Hold, fingerprint
from sweepslate.workshop import Workshop


class TestCommandFlow(Room):
    def run_cli(self, room, *args, status=0):
        sink, error = StringIO(), StringIO()
        with redirect_stdout(sink), redirect_stderr(error):
            actual = main(['--room', str(self.home/room), *map(str, args)])
        self.assertEqual(actual, status, error.getvalue())
        return json.loads(sink.getvalue() if not status else error.getvalue())

    def file(self, name, value):
        target = self.home/(name+'.json')
        target.write_text(json.dumps(value))
        return target

    def test_cli_survey_export_and_dedicated_room_confirm_and_read_material(self):
        plan = self.file('record', definition('sweep', 4))
        part_a = self.file('start', page('a', STRAIGHT, 0, 2))
        part_b = self.file('end', page('b', STRAIGHT, 2, 4))
        transfer = self.home/'portable.json'
        result = self.run_cli('survey', 'register', plan)
        self.assertTrue(result['registered'])
        self.assertEqual(self.run_cli('survey', 'ingest', 'sweep', part_b)['width'], 2)
        self.assertFalse(self.run_cli('survey', 'report', 'sweep')['ready'])
        self.assertTrue(self.run_cli('survey', 'ingest', 'sweep', part_a)['new'])
        intent = self.run_cli('survey', 'issue', 'sweep')
        self.assertEqual(intent['body']['mode'], 'master')
        self.assertEqual(self.run_cli('survey', 'export', 'sweep', transfer)['identity'], intent['identity'])
        mount = self.run_cli('bench', 'install', 'carriage', transfer)
        self.assertEqual(mount['material'], 'sweep')
        self.assertEqual(mount['permit'], intent['identity'])
        cut_file = self.file('production', request('carriage', 'test', 'main', STRAIGHT))
        proof = self.run_cli('bench', 'cut', cut_file)
        self.assertEqual(proof['state'], 'confirmed')
        self.assertEqual(proof['observed'], [3, 0, 0])
        self.assertEqual(proof['after']['remaining'], [4, 4])
        self.assertEqual(self.run_cli('bench', 'receipt', 'carriage', 'test'), proof)
        self.assertEqual(self.run_cli('bench', 'delivered', 'carriage')['completed'][0]['piece'], 'main')
        self.assertEqual(self.run_cli('bench', 'tally', 'carriage')['receipts'], 1)
        self.assertEqual(self.run_cli('bench', 'report', 'sweep', status=2)['error'], 'unknown survey')

    def test_same_command_after_secondary_room_restart_cannot_change_last_result(self):
        self.paired()
        folder = 'apparatus'
        first = self.file('cmd-1', request('rack', 'start', 'left', STRAIGHT[:1], finish=False))
        end = self.file('cmd-2', request('rack', 'end', 'left', STRAIGHT[1:2]))
        flip = self.file('polarity', reverse('rack', 'intermediate', -1))
        self.assertEqual(self.run_cli(folder, 'cut', first)['state'], 'advanced')
        self.assertEqual(self.run_cli(folder, 'reverse', flip)['fixture']['generation'], 1)
        result = self.run_cli(folder, 'cut', end)
        self.assertEqual(result['state'], 'confirmed')
        self.assertEqual(result['observed'], [3, 0, 0])
        self.assertEqual(result['fixture']['polarity'], -1)
        self.assertEqual(self.run_cli(folder, 'receipt', 'rack', 'end'), result)
        self.assertEqual(self.run_cli(folder, 'cut', end), result)
        self.assertEqual(self.run_cli(folder, 'inventory', 'rack')['confirmed'], 1)
        self.assertEqual(self.run_cli(folder, 'check-ledger', 'rack', 'left')['last']['count'], 2)

    def test_invalid_entitlement_cannot_be_imported_into_second_mount(self):
        self.sample()
        master = self.shop.office.issue('trial', 'master')
        whole = self.file('valid', master)
        self.run_cli('etch', 'install', 'one', whole)
        wrong_shape = {**master, 'body': {**master['body'], 'mode': 'pair'}}
        wrong_shape['identity'] = fingerprint(wrong_shape['body'])
        bad = self.file('forged', wrong_shape)
        message = self.run_cli('etch', 'install', 'two', bad, status=2)
        self.assertIn('piece set', message['error'])
        duplicate = self.run_cli('etch', 'install', 'two', whole, status=2)
        self.assertIn('already installed', duplicate['error'])
        self.assertEqual([r['rack'] for r in self.run_cli('etch', 'fixtures')], ['one'])


class TestWorkroomRecovery(Room):
    def test_traced_local_ranges_are_absolute_without_including_other_piece(self):
        self.sample(data=CORNER)
        full = self.shop.inspection.trace('trial', 0, 4)
        left = self.shop.inspection.trace('trial', 0, 2)
        right = self.shop.inspection.trace('trial', 2, 4)
        self.assertEqual([r['index'] for r in full['trace']], [0, 1, 2, 3])
        self.assertEqual([r['index'] for r in right['trace']], [2, 3])
        self.assertEqual(left['registration']['total_sweep'], 4)
        self.assertEqual(right['registration']['total_sweep'], 2)
        self.assertEqual(right['trace'][0]['from'], [0, 0])
        self.assertEqual(right['trace'][-1]['to'], [-1, -2])
        self.assertEqual(full['registration']['bounds']['points'], 5)
        self.assertEqual(full['registration']['direction_counts']['vertical'], 2)

    def test_redundancy_separates_ambiguous_backup_from_missing_backup(self):
        self.sample()
        self.shop.pages.ingest('trial', page('extra', STRAIGHT, 1, 3))
        self.shop.pages.ingest('trial', {'page': 'dissent', 'start': 1, 'moves': [[0, 9]]})
        result = self.shop.pages.redundancy('trial', 'sheet-2')
        self.assertEqual(result['covered'], [[1, 4]])
        self.assertEqual(result['disputed_without'], [1])
        self.assertEqual(result['unambiguous_without'], [2])
        self.assertEqual(result['missing_without'], [3])
        self.assertEqual(result['unsupported_ranges'], [[3, 4]])
        with self.assertRaisesRegex(Hold, 'unknown survey sheet'):
            self.shop.pages.redundancy('trial', 'never-seen')

    def test_mark_diagnostics_account_etched_available_and_outside(self):
        self.paired()
        self.mark('one', STRAIGHT[:1], finish=False)
        detail = self.shop.inventory.piece_marks('rack', 'left', 0, 3)
        self.assertEqual(detail['requested'], [0, 3])
        self.assertEqual(detail['material_range'], [0, 2])
        self.assertEqual(detail['etched_steps'], 1)
        self.assertEqual(detail['remaining_steps'], 1)
        self.assertEqual(detail['outside_steps'], 1)
        self.assertFalse(detail['confirmed'])
        self.mark('two', STRAIGHT[1:2])
        end = self.shop.inventory.piece_marks('rack', 'left', 0, 3)
        self.assertTrue(end['confirmed'])
        self.assertIsNone(end['remaining'])
        self.assertEqual(end['etched'], [0, 2])
        self.assertEqual(end['remaining_steps'], 0)
        self.assertEqual(end['etched_steps'], 2)

    def test_scope_and_target_agree_after_a_separate_process_loads_the_ticket(self):
        exercise = self.shop.issue_trial()
        self.assertEqual(exercise['mode'], 'master')
        self.assertTrue(exercise['matches_survey'])
        self.assertEqual(exercise['unstarted'], [{'piece': 'main', 'span': [0, 4]}])
        self.assertEqual(exercise['installed']['piece_steps'], {'main': 4})
        resumed = Workshop(self.home).inventory.overview('copy')
        self.assertEqual(resumed['confirmed'], 0)
        self.assertEqual(resumed['total_executed_moves'], 0)
        self.assertEqual(resumed['pieces'][0]['target']['motion'], [3, 0, 0])

    def test_transition_rehearsal_uses_original_plate_and_leaves_right_unstarted(self):
        exercise = self.shop.transition_sample()
        self.assertTrue(exercise['ready'])
        self.assertEqual(exercise['first']['after']['remaining'], [1, 2])
        self.assertEqual(exercise['before']['in_process'], [{'piece': 'left', 'next': 1}])
        self.assertEqual(exercise['required']['world_position'], [2, 0])
        self.assertEqual(exercise['required']['local_endpoint'], [1, 0])
        self.assertEqual(exercise['second']['observed'], [3, 0, 0])
        self.assertEqual(exercise['after']['delivered'], ['left'])
        self.assertEqual(exercise['after']['unstarted'], [{'piece': 'right', 'span': [2, 4]}])
        self.assertTrue(exercise['audit']['valid'])
        self.assertEqual(exercise['audit']['last']['remaining'], [2, 2])

    def test_late_conflicting_survey_cannot_erase_an_independent_physical_receipt(self):
        initial = self.paired()
        delivered = self.mark('sent', STRAIGHT[:2])
        self.assertEqual(delivered['state'], 'confirmed')
        self.shop.pages.ingest('trial', page('revision-witness', CORNER, 1, 2))
        lookup = self.shop.office.lookup('trial')
        self.assertEqual(lookup, initial['permit'])
        audit = self.shop.office.audit(lookup)
        self.assertEqual(audit['conflicts'], [1])
        self.assertFalse(audit['matches'])
        cold = Workshop(self.home)
        self.assertEqual(cold.station.receipt('rack', 'sent'), delivered)
        self.assertEqual(cold.inventory.disposition('rack')['delivered'], ['left'])
        self.assertEqual(cold.fixture.status('rack')['permit'], lookup['identity'])

    def test_integer_direction_change_keeps_large_physical_values_unrounded(self):
        unit = 2**50
        moves = [[unit, 0], [unit, 0], [-unit, 0], [unit-1, 0]]
        self.sample('heavy', moves)
        self.shop.handoff('heavy', 'carrier', 'master')
        first = self.shop.station.cut(request('carrier', 'first', 'main', moves[:2], finish=False))
        self.assertEqual(first['observed'], [2*unit, 0, 0])
        self.shop.station.reverse(reverse('carrier', 'switch', -1))
        fresh = Workshop(self.home)
        part = fresh.inventory.inspect('carrier', 'main')
        self.assertEqual(part['executed'], [2*unit, 0, 0])
        result = fresh.station.cut(request('carrier', 'finish', 'main', moves[2:]))
        self.assertEqual(result['state'], 'confirmed')
        self.assertEqual(result['observed'], [2*unit-1, 0, 0])
        self.assertEqual(fresh.station.receipt('carrier', 'finish'), result)
