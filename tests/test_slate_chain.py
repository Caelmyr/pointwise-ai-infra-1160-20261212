"""Regression coverage for the corner-plate sweep and the dual-track spec.

Every exercise loads the shipped ``examples/`` files verbatim so the documented
CLI/HTTP scenarios and the tests share one physical witness.
"""
import json
from pathlib import Path

from support import Room, request
from sweepslate.permit import read_file
from sweepslate.storage import Hold
from sweepslate.workshop import Workshop

EXAMPLES = Path(__file__).resolve().parent.parent/'examples'


def example(name):
    with (EXAMPLES/name).open(encoding='utf-8') as file:
        return json.load(file)


CORNER = example('page-a.json')['moves'] + example('page-b.json')['moves']   # [[2,0],[0,2],[-1,0],[0,-2]]
SWAPPED = [[0, 2], [2, 0], [-1, 0], [0, -2]]


class TestSlateChain(Room):
    """Joined corner pages keep each window's own-origin signed sweep."""

    def survey(self, name='slate', moves=None, reverse_order=True):
        moves = CORNER if moves is None else moves
        self.shop.plans.register(example('plate.json') | {'name': name})
        pages = [example('page-a.json'), example('page-b.json')]
        if moves is not CORNER:
            pages = [{'page': 'front', 'start': 0, 'moves': moves[:2]},
                     {'page': 'back', 'start': 2, 'moves': moves[2:]}]
        for part in (reversed(pages) if reverse_order else pages):
            self.shop.pages.ingest(name, part)
        return self.shop.inspection.report(name)

    def handoff(self, name='slate', rack='chase'):
        envelope = self.shop.office.issue(name, 'pair')
        self.shop.office.export(name, self.home/f'{name}-pass.json')
        self.shop.fixture.install(rack, read_file(self.home/f'{name}-pass.json'))
        return envelope

    def prepared(self, name='slate'):
        self.survey(name)
        return self.handoff(name)

    def test_joined_pages_certify_each_window_from_its_own_origin(self):
        report = self.survey()
        self.assertTrue(report['ready'])
        self.assertEqual(report['windows']['main']['motion'], [1, 0, 4])
        self.assertEqual(report['windows']['left']['motion'], [2, 2, 4])
        self.assertEqual(report['windows']['right']['motion'], [-1, -2, 2])
        self.assertEqual([chunk['motion'] for chunk in report['windows']['main']['chunks']],
                         [[2, 2, 4], [-1, -2, 2]])

    def test_out_of_order_resharded_duplicate_pages_keep_one_certificate(self):
        canonical = self.survey('slate')['certificate']
        self.shop.pages.ingest('slate', example('page-a.json'))
        self.shop.pages.ingest('slate', {'page': 'mid', 'start': 1, 'moves': CORNER[1:3]})
        self.assertEqual(self.shop.pages.evidence('slate')['duplicated'], [1, 2])
        self.assertEqual(self.shop.inspection.report('slate')['certificate'], canonical)

        for order in (True, False):
            room = Workshop(self.home/('ordered' if order else 'as-sent'))
            room.plans.register(example('plate.json'))
            pages = [example('page-a.json'), example('page-b.json')]
            for part in (pages if order else list(reversed(pages))):
                room.pages.ingest('slate', part)
            self.assertEqual(room.inspection.report('slate')['certificate'], canonical)

    def test_swapping_first_two_steps_changes_sweep_but_not_endpoint(self):
        original = self.survey('slate')
        swapped = self.survey('swapped', moves=SWAPPED)
        self.assertEqual(original['windows']['main']['motion'][:2],
                         swapped['windows']['main']['motion'][:2])
        self.assertEqual(original['windows']['main']['motion'][2], 4)
        self.assertEqual(swapped['windows']['main']['motion'][2], -4)
        compared = self.shop.inspection.compare('slate', 'swapped')
        self.assertFalse(compared['same_moves'])
        self.assertEqual(compared['different'], [0, 1])
        self.assertEqual(compared['stable_windows'], ['right'])
        permit = self.handoff()
        self.assertEqual(permit['body']['targets']['left']['motion'], [2, 2, 4])

    def test_swapped_orientation_carries_its_own_credential_and_is_not_interchangeable(self):
        self.survey('slate')
        self.shop.plans.register({'name': 'swap', 'extent': 4, 'divide': 2})
        for start in (0, 2):
            self.shop.pages.ingest('swap', {'page': f's{start}', 'start': start, 'moves': SWAPPED[start:start+2]})
        self.handoff('slate')                                     # genuine mount for comparison
        envelope = self.shop.office.issue('swap', 'pair')
        self.shop.office.export('swap', self.home/'swap.json')
        self.assertEqual(envelope['body']['targets']['left']['motion'], [2, 2, -4])
        self.shop.fixture.install('mirror', read_file(self.home/'swap.json'))
        # Same endpoint and same span: only the signed sweep distinguishes them.
        wrong = self.shop.station.cut(request('mirror', 'wrong', 'left', CORNER[:2]))
        self.assertEqual(wrong['state'], 'wrong-sweep')
        self.assertEqual(wrong['observed'][:2], envelope['body']['targets']['left']['motion'][:2])
        self.assertFalse(self.shop.inventory.inspect('mirror', 'left')['confirmed'])
        own = self.shop.station.cut(request('mirror', 'own', 'left', SWAPPED[:2]))
        self.assertEqual(own['state'], 'confirmed')
        self.assertEqual(own['observed'], [2, 2, -4])
        # The genuine mount still signs its own orientation, not the mirror's.
        genuine = self.shop.station.cut(request('chase', 'mine', 'left', CORNER[:2]))
        self.assertEqual(genuine['state'], 'confirmed')
        self.assertEqual(genuine['observed'], [2, 2, 4])

    def test_wrong_example_has_same_endpoint_but_is_held_before_consumption(self):
        self.prepared()
        # The correct first-piece ticket mounts a fresh left blank; the wrong
        # request has the same endpoint but the opposite signed sweep.
        wrong = self.shop.station.cut(example('wrong.json'))
        self.assertEqual(wrong['state'], 'wrong-sweep')
        self.assertEqual(wrong['before'], wrong['after'])
        self.assertEqual(wrong['observed'][:2], [2, 2])          # same endpoint as the genuine path
        self.assertNotEqual(wrong['observed'][2], 4)             # opposite signed sweep
        piece = self.shop.inventory.inspect('chase', 'left')
        self.assertEqual((piece['count'], piece['confirmed']), (0, False))
        self.assertEqual(piece['executed'], [0, 0, 0])
        self.assertEqual(self.shop.station.delivered('chase')['completed'], [])
        confirmed = self.shop.station.cut(example('finish.json'))
        self.assertEqual(confirmed['state'], 'confirmed')
        self.assertEqual(confirmed['observed'], [2, 2, 4])

    def test_finish_example_delivers_the_left_piece(self):
        self.prepared()
        finished = self.shop.station.cut(example('finish.json'))
        self.assertEqual(finished['state'], 'confirmed')
        self.assertEqual(finished['observed'], [2, 2, 4])
        self.assertEqual(finished['before']['executed'], [0, 0, 0])
        self.assertEqual(finished['after']['remaining'], [2, 2])
        cold = Workshop(self.home)
        self.assertEqual(cold.station.receipt('chase', 'finish'), finished)
        self.assertEqual(cold.station.delivered('chase')['completed'][0]['piece'], 'left')

    def test_reverse_and_resume_examples_keep_the_world_prefix(self):
        self.prepared()
        first = self.shop.station.cut(example('first.json'))
        turned = self.shop.station.reverse(example('reverse.json'))
        self.assertEqual((turned['state'], turned['fixture']['polarity']), ('reversed', -1))
        reopened = Workshop(self.home)
        self.assertEqual(reopened.inventory.inspect('chase', 'left')['executed'], first['observed'])
        needed = reopened.inventory.target_report('chase', 'left')
        self.assertEqual((needed['world_position'], needed['local_endpoint']), ([2, 0], [0, -2]))
        resumed = reopened.station.cut(example('resume.json'))
        self.assertEqual(resumed['state'], 'confirmed')
        self.assertEqual(resumed['observed'], [2, 2, 4])
        self.assertEqual(resumed['fixture']['generation'], 1)
        # Repeating any identical request reads its receipt without new consumption.
        before = reopened.station.tally('chase')
        self.assertEqual(reopened.station.cut(example('resume.json')), resumed)
        self.assertEqual(reopened.station.cut(example('first.json')), first)
        self.assertEqual(reopened.station.reverse(example('reverse.json')), turned)
        self.assertEqual(reopened.station.tally('chase')['receipts'], before['receipts'])
        self.assertEqual(reopened.inventory.overview('chase')['total_executed_moves'], 2)

    def test_original_reversal_receipt_matches_cold_read_and_chain(self):
        self.prepared()
        self.shop.station.cut(example('first.json'))
        self.shop.station.reverse(example('reverse.json'))
        resumed = self.shop.station.cut(example('resume.json'))
        cold = Workshop(self.home).station
        chain = cold.check_receipt_chain('chase', 'left')
        self.assertTrue(chain['valid'])
        self.assertEqual([row['ref'] for row in chain['successful']], ['first', 'resume'])
        self.assertEqual(chain['last']['count'], 2)
        self.assertTrue(chain['last']['confirmed'])
        self.assertEqual(chain['last']['executed'], resumed['observed'])
        groups = cold.sessions('chase')['generations']
        self.assertEqual(groups[0]['completed'], [])
        self.assertEqual(groups[1]['completed'], ['left'])

    def test_second_room_with_same_ticket_runs_prefix_flip_and_resume(self):
        self.survey('slate')
        self.shop.office.issue('slate', 'pair')
        self.shop.office.export('slate', self.home/'slate-pass.json')
        # A different workroom installs its own blank from the same correct ticket.
        elsewhere = Workshop(self.home/'hut')
        mount = elsewhere.fixture.install('chase', read_file(self.home/'slate-pass.json'))
        self.assertEqual(mount['piece_steps'], {'left': 2, 'right': 2})
        first = elsewhere.station.cut(example('first.json'))
        self.assertEqual(first['state'], 'advanced')
        turn = elsewhere.station.reverse(example('reverse.json'))
        self.assertEqual(turn['fixture']['generation'], 1)
        # Process boundary: reopen and inspect the fixed world prefix.
        awake = Workshop(self.home/'hut')
        self.assertEqual(awake.inventory.inspect('chase', 'left')['executed'], [2, 0, 0])
        needed = awake.inventory.target_report('chase', 'left')
        self.assertEqual((needed['world_endpoint'], needed['local_endpoint']), ([2, 2], [0, -2]))
        resumed = awake.station.cut(example('resume.json'))
        self.assertEqual(resumed['state'], 'confirmed')
        self.assertEqual(resumed['observed'], [2, 2, 4])
        self.assertEqual(awake.station.receipt('chase', 'first'), first)
        self.assertEqual(awake.station.receipt('chase', 'flip'), turn)
        # Repeats are read-only and never spend another step or sign again.
        counted = awake.inventory.overview('chase')['total_executed_moves']
        for _ in range(2):
            self.assertEqual(awake.station.cut(example('resume.json')), resumed)
            self.assertEqual(awake.station.reverse(example('reverse.json')), turn)
        self.assertEqual(awake.inventory.overview('chase')['total_executed_moves'], counted)
        self.assertEqual(awake.station.tally('chase')['pieces'], ['left'])
        # The original room has no blank yet; the same ticket can sign there too.
        self.shop.fixture.install('bench', read_file(self.home/'slate-pass.json'))
        self.assertEqual(self.shop.inventory.overview('bench')['total_executed_moves'], 0)
        self.assertEqual(self.shop.station.cut(
            {**example('finish.json'), 'rack': 'bench'})['state'], 'confirmed')


class TestDeliveryPromise(Room):
    """One blank, one frozen scope: the alternative route must be blocked."""

    def prepare(self):
        self.shop.plans.register(example('plate.json'))
        for part in (example('page-b.json'), example('page-a.json')):
            self.shop.pages.ingest('slate', part)

    def install(self, rack, mode):
        envelope = self.shop.office.issue('slate', mode)
        self.shop.office.export('slate', self.home/f'{mode}.json')
        return envelope, self.shop.fixture.install(rack, read_file(self.home/f'{mode}.json'))

    def test_master_route_signs_whole_plate_and_blocks_pair_route(self):
        self.prepare()
        envelope, mounted = self.install('whole', 'master')
        self.assertEqual(mounted['piece_steps'], {'main': 4})
        self.assertEqual(mounted['mode'], 'master')
        done = self.shop.station.cut(request('whole', 'all', 'main', CORNER))
        self.assertEqual(done['state'], 'confirmed')
        self.assertEqual(done['observed'], [1, 0, 4])
        self.assertEqual(self.shop.station.tally('whole')['pieces'], ['main'])
        with self.assertRaisesRegex(Hold, 'different shape'):
            self.shop.office.issue('slate', 'pair')
        with self.assertRaisesRegex(Hold, 'already installed'):
            self.install('split', 'master')
        # A pair piece simply does not exist on this mount.
        with self.assertRaises(Hold):
            self.shop.station.cut(request('whole', 'left', 'left', CORNER[:2]))
        self.assertEqual(envelope['body']['mode'], 'master')

    def test_pair_route_signs_two_independent_pieces_and_blocks_master(self):
        self.prepare()
        envelope, mounted = self.install('two', 'pair')
        self.assertEqual(mounted['piece_steps'], {'left': 2, 'right': 2})
        left = self.shop.station.cut(request('two', 'left', 'left', CORNER[:2]))
        right = self.shop.station.cut(request('two', 'right', 'right', CORNER[2:]))
        self.assertEqual(left['state'], 'confirmed')
        self.assertEqual(right['state'], 'confirmed')
        self.assertEqual([left['observed'], right['observed']], [[2, 2, 4], [-1, -2, 2]])
        self.assertEqual(sorted(self.shop.station.tally('two')['pieces']), ['left', 'right'])
        with self.assertRaisesRegex(Hold, 'different shape'):
            self.shop.office.issue('slate', 'master')
        with self.assertRaisesRegex(Hold, 'already installed'):
            self.install('whole', 'pair')
        with self.assertRaises(Hold):
            self.shop.station.cut(request('two', 'main', 'main', CORNER))
        self.assertEqual(envelope['body']['mode'], 'pair')

    def test_same_evidence_and_blank_initial_state_underlie_both_routes(self):
        self.prepare()
        evidence = self.shop.inspection.report('slate')['certificate']
        master = self.shop.office.issue('slate', 'master')
        pair_room = Workshop(self.home/'pair')
        pair_room.plans.register(example('plate.json'))
        for part in (example('page-a.json'), example('page-b.json')):
            pair_room.pages.ingest('slate', part)
        pair = pair_room.office.issue('slate', 'pair')
        self.assertEqual(master['body']['evidence'], evidence)
        self.assertEqual(pair['body']['evidence'], evidence)
        # The same frozen evidence yields complementary target sets.
        self.assertEqual(master['body']['targets']['main']['motion'], [1, 0, 4])
        self.assertEqual(pair['body']['targets']['left']['motion'], [2, 2, 4])
        self.assertEqual(pair['body']['targets']['right']['motion'], [-1, -2, 2])
