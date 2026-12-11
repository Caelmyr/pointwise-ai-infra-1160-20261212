from support import CORNER, STRAIGHT, Room, definition, page
from sweepslate.storage import Hold


class TestSurvey(Room):
    def test_invalid_division_cannot_leave_an_empty_physical_piece(self):
        for divide in (0, 4, True):
            with self.subTest(divide=divide), self.assertRaises(Hold):
                self.shop.plans.register(definition('line', 4, divide))
        self.assertEqual(self.shop.plans.names(), [])

    def test_identical_geometry_reopens_without_overwriting_original(self):
        first = self.shop.plans.register(definition('line', 4))
        second = self.shop.plans.register(definition('line', 4))
        self.assertTrue(first['registered'])
        self.assertFalse(second['registered'])
        self.assertEqual(first['digest'], second['digest'])
        with self.assertRaises(Hold):
            self.shop.plans.register(definition('line', 4, 1))
        self.assertEqual(self.shop.plans.show('line')['windows']['right'], [2, 4])

    def test_same_page_different_content_rejects_atomically(self):
        self.sample(data=STRAIGHT)
        raw = page('sheet-2', CORNER, 1, 4)
        before = self.shop.pages.evidence('trial')
        with self.assertRaisesRegex(Hold, 'conflicting contents'):
            self.shop.pages.ingest('trial', raw)
        self.assertEqual(self.shop.pages.evidence('trial'), before)
        self.assertEqual(self.shop.pages.owners('trial', 1)['witnesses'], {'sheet-2': [1, 0]})

    def test_overlapping_same_physical_step_counts_once(self):
        self.sample()
        output = self.shop.pages.ingest('trial', page('repeat', STRAIGHT, 1, 3))
        self.assertTrue(output['new'])
        evidence = self.shop.pages.evidence('trial')
        self.assertEqual(evidence['duplicated'], [1, 2])
        self.assertEqual(evidence['unanimous'], 4)
        self.assertEqual(evidence['visible'], [[0, 4]])

    def test_dispute_cannot_masquerade_as_missing_observation(self):
        self.shop.plans.register(definition('sparse', 4))
        self.shop.pages.ingest('sparse', page('one', CORNER, 0, 2))
        self.shop.pages.ingest('sparse', page('two', STRAIGHT, 1, 2))
        state = self.shop.pages.evidence('sparse')
        self.assertEqual(state['missing'], [[2, 4]])
        self.assertEqual(state['disputed'], {1: [(0, 2), (1, 0)]})
        self.assertEqual(state['unanimous'], 1)
        self.assertEqual(len(self.shop.pages.owners('sparse', 1)['witnesses']), 2)

    def test_nonexistent_tail_cannot_be_added_to_survey(self):
        self.shop.plans.register(definition('a', 4))
        bad = {'page': 'strayed', 'start': 3, 'moves': [[1, 1], [2, 2]]}
        with self.assertRaisesRegex(Hold, 'extends beyond'):
            self.shop.pages.ingest('a', bad)
        self.assertEqual(self.shop.pages.evidence('a')['missing'], [[0, 4]])
        self.assertEqual(self.shop.pages.lineage('a')['sheets'], [])

    def test_lineage_and_redundancy_keep_owner_ids(self):
        self.sample()
        self.shop.pages.ingest('trial', page('second-ear', STRAIGHT, 0, 2))
        lineage = self.shop.pages.lineage('trial')['sheets']
        self.assertEqual([item['page'] for item in lineage], ['second-ear', 'sheet-1', 'sheet-2'])
        self.assertEqual([item['sole_reads'] for item in lineage], [0, 0, 2])
        settled = self.shop.pages.redundancy('trial', 'sheet-2')
        self.assertEqual(settled['covered'], [[1, 4]])
        self.assertEqual(settled['affected'], 3)
        self.assertEqual(settled['missing_without'], [2, 3])
        self.assertEqual(settled['unambiguous_without'], [1])
        self.assertEqual(settled['disputed_without'], [])
