from support import Room, STRAIGHT
from sweepslate.storage import Hold
from sweepslate.workshop import Workshop


class TestFixture(Room):
    def setUp(self):
        super().setUp()
        self.sent = self.paired()

    def test_duplicate_install_preserves_existing_fixture_generation(self):
        self.flip()
        duplicate = self.shop.fixture.install('rack', self.sent['permit'])
        self.assertEqual(duplicate['generation'], 1)
        self.assertEqual(duplicate['polarity'], -1)
        self.assertEqual(duplicate['permit'], self.sent['installed']['permit'])
        self.assertEqual(len(self.shop.fixture.roster()), 1)

    def test_physical_blank_cannot_use_another_fixture_alias(self):
        with self.assertRaisesRegex(Hold, 'already installed'):
            self.shop.fixture.install('other', self.sent['permit'])
        self.assertEqual(len(self.shop.fixture.roster()), 1)

    def test_partial_is_read_back_with_physical_remaining_interval(self):
        self.mark('first', STRAIGHT[:1], finish=False)
        cold = Workshop(self.home).inventory
        view = cold.inspect('rack', 'left')
        self.assertEqual(view['executed'], [2, 0, 0])
        self.assertEqual(view['remaining'], [1, 2])
        self.assertTrue(cold.locate('rack', 'left', 0)['executed'])
        self.assertFalse(cold.locate('rack', 'left', 1)['executed'])
        with self.assertRaisesRegex(Hold, 'outside'):
            cold.locate('rack', 'left', 2)

    def test_remaining_target_references_current_axis_and_fixed_world_prefix(self):
        self.mark('first', STRAIGHT[:1], finish=False)
        self.flip()
        view = self.shop.inventory.target_report('rack', 'left')
        self.assertEqual(view['polarity'], -1)
        self.assertEqual(view['world_position'], [2, 0])
        self.assertEqual(view['world_endpoint'], [3, 0])
        self.assertEqual(view['local_endpoint'], [1, 0])
        self.assertEqual(view['steps_left'], 1)

    def test_disposition_tracks_unstarted_in_process_and_confirmed(self):
        before = self.shop.inventory.disposition('rack')
        self.assertEqual([r['piece'] for r in before['unstarted']], ['left', 'right'])
        self.mark('first', STRAIGHT[:1], finish=False)
        mid = self.shop.inventory.disposition('rack')
        self.assertEqual(mid['in_process'], [{'piece': 'left', 'next': 1}])
        self.mark('ends', STRAIGHT[1:2])
        after = self.shop.inventory.disposition('rack')
        self.assertEqual(after['delivered'], ['left'])
        self.assertEqual(after['in_process'], [])
        self.assertEqual(self.shop.inventory.available('rack')['unused_pieces'], ['right'])

    def test_occupied_prefix_is_not_counted_in_multi_piece_remaining_match(self):
        self.mark('first', STRAIGHT[:1], finish=False)
        view = self.shop.inventory.match('rack', 0, 3)
        self.assertEqual(view['parts'], [{'piece': 'left', 'span': [1, 2], 'steps': 1},
                                        {'piece': 'right', 'span': [2, 3], 'steps': 1}])
        self.assertEqual(view['work_left'], 2)
        marks = self.shop.inventory.piece_marks('rack', 'left', 0, 2)
        self.assertEqual(marks['etched'], [0, 1])
        self.assertEqual(marks['remaining'], [1, 2])
        with self.assertRaisesRegex(Hold, 'disjoint'):
            self.shop.inventory.piece_marks('rack', 'left', 3, 6)

    def test_roster_keeps_installed_shape_independent_of_another_blank(self):
        self.sample('alternate')
        self.shop.handoff('alternate', 'whole', 'master')
        descriptions = self.shop.fixture.roster()
        self.assertEqual([row['rack'] for row in descriptions], ['rack', 'whole'])
        self.assertEqual([row['mode'] for row in descriptions], ['pair', 'master'])
        different = self.shop.inventory.same_mount('rack', 'whole')
        self.assertFalse(different['same_claim'])
        self.assertFalse(different['same_mode'])
        self.assertTrue(different['same_progress'])
