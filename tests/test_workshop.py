from support import Room, STRAIGHT


class TestWorkshop(Room):
    def test_demo_leaves_physical_receipt_and_cold_read(self):
        report = self.shop.demo()
        self.assertEqual(report['receipt']['state'], 'confirmed')
        self.assertEqual(report['receipt']['observed'], [3, 0, 0])
        self.assertTrue(report['cold'])
        self.assertTrue((self.home/'measure'/'survey.sqlite').exists())
        self.assertTrue((self.home/'apparatus'/'bench.sqlite').exists())

    def test_two_small_parts_are_independent_in_ordinary_exercise(self):
        separate = self.shop.independent()
        self.assertEqual(separate['station']['pieces'], ['left', 'right'])
        self.assertEqual([row['observed'] for row in separate['products']], [[3, 0, 0], [0, 0, 0]])
        self.assertTrue(all(row['after']['confirmed'] for row in separate['products']))

    def test_uncovered_and_conflicting_ranges_reported_together(self):
        quarantine = self.shop.quarantine()
        self.assertEqual(quarantine['missing'], [[2, 4]])
        self.assertEqual(quarantine['conflicts'], [1])
        self.assertEqual(quarantine['islands'][0]['span'], [0, 1])

    def test_fixture_change_is_real_and_recorded(self):
        result = self.shop.reverse_demo()
        self.assertEqual(result['advance']['state'], 'advanced')
        self.assertEqual(result['turn']['state'], 'reversed')
        self.assertEqual(result['finish']['state'], 'confirmed')
        self.assertEqual(result['parts']['total_executed_moves'], len(STRAIGHT[:2]))
        self.assertEqual(result['finish']['fixture']['polarity'], -1)

    def test_baseline_benchmark_confirms_whole_plate(self):
        status = self.shop.bench(25)
        self.assertEqual(status['steps'], 25)
        self.assertEqual(status['motion'], [0, 0, 0])
        self.assertEqual(status['tally']['pieces'], ['main'])
        self.assertGreater(status['steps_per_second'], 0)

    def test_opposite_corner_artifacts_keep_separate_trace(self):
        report = self.shop.motion_rehearsal()
        self.assertFalse(report['comparison']['same_moves'])
        self.assertEqual(report['comparison']['different'], [0, 1])
        self.assertEqual(report['first']['trace'][-1]['running_sweep'], 4)
        self.assertEqual(report['second']['trace'][-1]['running_sweep'], -4)
        self.assertEqual(report['first']['trace'][-1]['to'], report['second']['trace'][-1]['to'])

    def test_transport_alternatives_are_real_and_source_faithful(self):
        plan = self.shop.transport_compare()
        self.assertTrue(plan['ready'])
        self.assertTrue(plan['comparison']['same_moves'])
        self.assertEqual(len(plan['shipping']['sheets']), 3)
        self.assertEqual([row['span'] for row in plan['windows']['results']], [[0, 2], [2, 4]])
