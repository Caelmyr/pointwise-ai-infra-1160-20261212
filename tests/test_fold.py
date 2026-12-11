import random

from support import CORNER, STRAIGHT, Room, definition, page
from sweepslate.storage import Hold
from sweepslate.vectors import Span, sketch
from sweepslate.fold.reduce import Readout


class TestFold(Room):
    def test_corner_windows_close_to_true_signed_sweep(self):
        self.shop.measure('slate', CORNER, [2, 2])
        values = self.shop.inspection.report('slate')['windows']
        self.assertEqual(values['main']['motion'], [1, 0, 4])
        self.assertEqual(values['left']['motion'], [2, 2, 4])
        self.assertEqual(values['right']['motion'], [-1, -2, 2])
        self.assertEqual(values['main']['motion'], sketch(CORNER).pack())
        # Every chunked window is a re-origined walk closed by a straight chord.
        for label, span in [('main', (0, 4)), ('left', (0, 2)), ('right', (2, 4))]:
            truth = sketch(CORNER[span[0]:span[1]]).pack()
            self.assertEqual(values[label]['motion'], truth)

    def test_every_subwindow_matches_a_fresh_origin_closed_walk(self):
        generator = random.Random(1160)
        for _ in range(40):
            length = generator.randint(2, 24)
            moves = {i: (generator.randint(-9, 9), generator.randint(-9, 9)) for i in range(length)}

            class Shape:
                extent = length
                divide = length-1

                def windows(self):
                    return {'main': Span(0, length)}

            view = Readout(Shape(), moves, {})
            for start in range(length):
                for stop in range(start+1, length+1):
                    expected = sketch([moves[i] for i in range(start, stop)])
                    self.assertEqual(view.window(Span(start, stop))[0].motion, expected)

    def test_odd_tail_has_its_own_physical_witness(self):
        values = [[n, 0] for n in (2, 5, -3, 4, -1)]
        self.shop.measure('odd', values, [4, 1])
        full = self.shop.inspection.report('odd')['windows']['main']
        self.assertEqual(full['motion'], [7, 0, 0])
        self.assertEqual([item['span'] for item in full['chunks']], [[0, 2], [2, 4], [4, 5]])
        self.assertEqual(full['chunks'][-1]['motion'], [-1, 0, 0])

    def test_out_of_order_overlap_preserves_certificate(self):
        first = self.sample()
        self.shop.pages.ingest('trial', page('bell', STRAIGHT, 2, 4))
        self.shop.pages.ingest('trial', page('apple', STRAIGHT, 0, 3))
        second = self.shop.inspection.report('trial')
        self.assertEqual(first, second)
        self.assertEqual(second['windows']['main']['motion'], [3, 0, 0])
        self.assertEqual(self.shop.pages.evidence('trial')['duplicated'], [0, 1, 2, 3])

    def test_five_partitions_certify_one_entity(self):
        original = self.shop.measure('one', STRAIGHT, [4])
        for i, sizes in enumerate(([1], [1, 1, 1, 1], [2], [2, 1], [3])):
            with self.subTest(sizes=sizes):
                name = f'alternative-{i}'
                actual = self.shop.measure(name, STRAIGHT, sizes)
                self.assertEqual(actual['windows'], original['windows'])
                compare = self.shop.inspection.compare('one', name)
                self.assertTrue(compare['same_moves'])
                self.assertEqual(compare['stable_windows'], ['main', 'left', 'right'])

    def test_partial_evidence_can_report_diagnostic_without_issuance(self):
        self.shop.plans.register(definition('line', 4))
        self.shop.pages.ingest('line', page('left', STRAIGHT, 0, 2))
        status = self.shop.inspection.report('line')
        self.assertFalse(status['ready'])
        self.assertIsNone(status['certificate'])
        self.assertIsNone(status['windows']['main']['motion'])
        self.assertEqual(status['windows']['left']['motion'], [3, 0, 0])
        with self.assertRaisesRegex(Hold, 'missing or disputed'):
            self.shop.office.issue('line', 'pair')

    def test_intersection_uses_distinct_absolute_steps_across_divide(self):
        self.sample()
        results = self.shop.inspection.overlaps('trial', 1, 3)
        self.assertEqual(results['matches'], [{'piece': 'main', 'common': [1, 3], 'steps': 2},
                                              {'piece': 'left', 'common': [1, 2], 'steps': 1},
                                              {'piece': 'right', 'common': [2, 3], 'steps': 1}])

    def test_detailed_trace_reports_origin_closed_sweep_diagnostics(self):
        self.sample(data=CORNER)
        trace = self.shop.inspection.trace('trial', 1, 4)
        self.assertEqual([item['index'] for item in trace['trace']], [1, 2, 3])
        self.assertEqual(trace['trace'][0]['from'], [0, 0])
        self.assertEqual(trace['trace'][-1]['to'], [-1, 0])
        trace_all = self.shop.inspection.trace('trial', 0, 4)
        self.assertEqual(trace_all['trace'][-1]['running_sweep'], 4)
        extremes = self.shop.inspection.extremes('trial', 0, 4)
        self.assertEqual(extremes['step_sweep'], [-2, 4])
        self.assertEqual((extremes['first_min_step'], extremes['first_max_step']), (3, 1))
        self.assertEqual(extremes['first_furthest'], 2)

    def test_ambiguous_step_is_held_from_local_agreement(self):
        self.shop.plans.register(definition('slate', 4))
        self.shop.pages.ingest('slate', page('main', CORNER, 0, 3))
        self.shop.pages.ingest('slate', page('overlay', STRAIGHT, 2, 3))
        self.shop.pages.ingest('slate', {'page': 'dissent', 'start': 2, 'moves': [[0, 0]]})
        outcome = self.shop.inspection.agreement('slate', [[0, 2], [2, 4]])
        self.assertEqual(outcome['results'][0]['status'], 'known')
        self.assertEqual(outcome['results'][0]['motion'], [2, 2, 4])
        self.assertEqual(outcome['results'][1], {'status': 'pending', 'span': [2, 4], 'missing': [3], 'conflicts': [2]})
        self.assertEqual(self.shop.inspection.islands('slate')['islands'][0]['span'], [0, 2])
