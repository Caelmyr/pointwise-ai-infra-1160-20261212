import sqlite3

from support import Room, STRAIGHT, request
from sweepslate.storage import Hold
from sweepslate.workshop import Workshop


class TestEtch(Room):
    def setUp(self):
        super().setUp()
        self.paired()

    def test_replay_prior_result_survives_reopen_and_reversal(self):
        first = self.mark('etch', STRAIGHT[:2])
        turned = self.flip()
        self.assertEqual(first['state'], 'confirmed')
        self.assertEqual(turned['state'], 'reversed')
        cold = Workshop(self.home).station
        self.assertEqual(cold.receipt('rack', 'etch'), first)
        self.assertEqual(self.mark('etch', STRAIGHT[:2]), first)
        self.assertEqual(self.flip(), turned)
        self.assertEqual(cold.tally('rack')['actions'], {'confirmed': 1, 'reversed': 1})
        self.assertEqual(cold.delivered('rack')['completed'][0]['generation'], 0)

    def test_wrong_window_and_wrong_endpoint_preserve_material(self):
        too_short = self.mark('short', STRAIGHT[:1])
        self.assertEqual(too_short['state'], 'wrong-window')
        self.assertEqual(too_short['before'], too_short['after'])
        end = self.mark('wrong', [[1, 1], [2, 1]])
        self.assertEqual(end['state'], 'wrong-sweep')
        self.assertEqual(end['before'], end['after'])
        self.assertEqual(self.shop.inventory.overview('rack')['total_executed_moves'], 0)
        self.assertEqual(self.mark('good', STRAIGHT[:2])['state'], 'confirmed')

    def test_cannot_cut_confirmed_part_or_change_previous_request(self):
        self.mark('right', STRAIGHT[2:], name='right')
        second = self.mark('twice', STRAIGHT[2:], name='right')
        self.assertEqual(second['state'], 'already-confirmed')
        self.assertEqual(second['before'], second['after'])
        with self.assertRaisesRegex(Hold, 'different input'):
            self.mark('right', [[1, 0], [-1, 0]], name='right')
        with self.assertRaisesRegex(Hold, 'different input'):
            self.flip(key='right')

    def test_receipt_write_failure_cancels_physical_update(self):
        with self.shop.station.files.open('bench', write=True) as db:
            db.execute("CREATE TRIGGER interrupted BEFORE INSERT ON log BEGIN SELECT RAISE(ABORT,'no log'); END")
        with self.assertRaisesRegex(sqlite3.IntegrityError, 'no log'):
            self.mark('first', STRAIGHT[:1], finish=False)
        self.assertEqual(self.shop.inventory.inspect('rack', 'left')['executed'], [0, 0, 0])
        self.assertEqual(self.shop.station.history('rack'), [])

    def test_reversal_is_atomic_without_modifying_executed_prefix(self):
        receipt = self.mark('first', STRAIGHT[:1], finish=False)
        changed = self.flip()
        self.assertEqual(self.shop.inventory.inspect('rack', 'left')['executed'], receipt['observed'])
        self.assertEqual(changed['fixture']['generation'], 1)
        self.assertEqual(changed['previous'], 1)
        self.assertEqual(changed['fixture']['polarity'], -1)
        again = self.flip(key='new')
        self.assertEqual(again['state'], 'unchanged')
        self.assertEqual(again['fixture']['generation'], 1)

    def test_partial_and_completion_form_one_exact_receipt_chain(self):
        self.mark('first', STRAIGHT[:1], finish=False)
        self.flip()
        self.mark('final', STRAIGHT[1:2])
        closed = Workshop(self.home).station
        result = closed.check_receipt_chain('rack', 'left')
        self.assertTrue(result['valid'])
        self.assertEqual(result['issues'], [])
        self.assertEqual(result['successful'], [{'ref': 'first', 'count': 1, 'observed': [2, 0, 0]},
                                                {'ref': 'final', 'count': 2, 'observed': [3, 0, 0]}])
        self.assertTrue(result['last']['confirmed'])
        groups = closed.sessions('rack')['generations']
        self.assertEqual(groups[0]['completed'], [])
        self.assertEqual(groups[1]['completed'], ['left'])

    def test_no_remaining_finish_flag_cannot_leave_unconfirmed_full_part(self):
        attempted = self.mark('all', STRAIGHT[:2], finish=False)
        self.assertEqual(attempted['state'], 'wrong-window')
        self.assertEqual(self.shop.inventory.inspect('rack', 'left')['remaining'], [0, 2])
        self.assertEqual(self.shop.station.delivered('rack')['completed'], [])
        with self.assertRaisesRegex(Hold, 'polarity'):
            self.flip(polarity=0)


class TestSignedCredential(Room):
    """A finished piece is accepted only when endpoint *and* sweep agree."""

    CORNER = [[2, 0], [0, 2], [-1, 0], [0, -2]]
    SWAPPED = [[0, 2], [2, 0], [-1, 0], [0, -2]]

    def setUp(self):
        super().setUp()
        self.shop.measure('slate', self.CORNER, [2, 2])
        self.shop.handoff('slate', 'rack', 'pair')

    def test_same_endpoint_opposite_orientation_is_held_without_material(self):
        wrong = self.mark('wrong', self.SWAPPED[:2])
        self.assertEqual(wrong['state'], 'wrong-sweep')
        self.assertEqual(wrong['before'], wrong['after'])
        self.assertEqual(self.shop.inventory.inspect('rack', 'left')['count'], 0)
        self.assertFalse(self.shop.inventory.inspect('rack', 'left')['confirmed'])
        self.assertEqual(self.shop.station.tally('rack')['pieces'], [])
        # The genuine orientation still confirms on the untouched blank.
        self.assertEqual(self.mark('good', self.CORNER[:2])['state'], 'confirmed')
        self.assertEqual(self.shop.station.delivered('rack')['completed'][0]['motion'], [2, 2, 4])

    def test_signed_sweep_is_part_of_the_transferred_permit(self):
        permit = self.shop.office.lookup('slate')
        self.assertEqual(permit['body']['targets']['left']['motion'], [2, 2, 4])
        self.assertEqual(permit['body']['targets']['right']['motion'], [-1, -2, 2])

    def test_reversal_applies_to_subsequent_input_not_the_fixed_prefix(self):
        first = self.mark('first', self.CORNER[:1], finish=False)
        self.assertEqual(first['observed'], [2, 0, 0])
        turned = self.flip()
        self.assertEqual(turned['fixture']['generation'], 1)
        # Y component of the next local step is negated by polarity -1.
        resumed = Workshop(self.home).station.cut(request('rack', 'resume', 'left', [[0, -2]]))
        self.assertEqual(resumed['state'], 'confirmed')
        self.assertEqual(resumed['observed'], [2, 2, 4])
        self.assertEqual(resumed['before']['executed'], [2, 0, 0])
        self.assertEqual(self.shop.inventory.inspect('rack', 'left')['executed'], [2, 2, 4])

    def test_polarity_change_cannot_rewrite_the_world_prefix(self):
        first = self.mark('first', self.CORNER[:1], finish=False)
        self.flip()
        # The identical request replays its original receipt; the fixed world
        # prefix is never re-transformed by the later polarity change.
        replay = self.shop.station.cut(request('rack', 'first', 'left', [[2, 0]], finish=False))
        self.assertEqual(replay, first)
        self.assertEqual(replay['fixture']['polarity'], 1)
        self.assertEqual(self.shop.inventory.inspect('rack', 'left')['executed'], [2, 0, 0])
        self.assertEqual(self.shop.inventory.inspect('rack', 'left')['count'], 1)
