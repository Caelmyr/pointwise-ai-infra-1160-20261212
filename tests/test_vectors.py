from unittest import TestCase

from sweepslate.storage import Hold
from sweepslate.vectors import Motion, Span, clip, examine, gaps, registration, sketch, steps, trace
from sweepslate.workshop.samples import CORNER


class TestVectors(TestCase):
    def test_exact_huge_signed_motion(self):
        size = 2**50
        motion = sketch([[size, 0], [0, size], [1, 0]])
        self.assertEqual(motion.y, size)
        self.assertEqual(motion.x, size+1)
        self.assertEqual(motion.sweep, size**2-size)
        self.assertEqual(Motion.from_record(motion.pack()), motion)
        self.assertEqual(motion.turn(-1).sweep, -motion.sweep)

    def test_half_open_touch_does_not_overlap(self):
        self.assertIsNone(clip(Span(0, 2), Span(2, 4)))
        self.assertEqual(clip(Span(0, 3), Span(2, 4)).pack(), [2, 3])
        self.assertFalse(Span(0, 2).covers(2))
        self.assertTrue(Span(2, 4).covers(2))

    def test_gap_runs_are_absolute_even_on_empty_input(self):
        self.assertEqual(gaps(5, set()), [[0, 5]])
        self.assertEqual(gaps(9, {1, 4, 8}), [[0, 1], [2, 4], [5, 8]])
        self.assertEqual(gaps(2, {0, 1}), [])

    def test_boolean_rejected_like_arbitrary_float(self):
        for bad in [[[True, 0]], [[0, 1.0]], [], [[0]], [[0, 2**51]]]:
            with self.subTest(bad=bad), self.assertRaises(Hold):
                steps(bad)
        with self.assertRaises(Hold):
            Span.read([True, 2])

    def test_trace_calculates_world_vertices_and_signed_contributions(self):
        result = trace(CORNER)
        self.assertEqual([row['to'] for row in result], [[2, 0], [2, 2], [1, 2], [1, 0]])
        self.assertEqual([row['step_sweep'] for row in result], [0, 4, 2, -2])
        self.assertEqual(result[-1]['running_sweep'], 4)
        self.assertEqual(registration(CORNER)['total_sweep'], 4)
        self.assertEqual(registration(CORNER)['sweep_by_y_direction'], {'upper': 4, 'lower': -2, 'same-level': 2})

    def test_examine_includes_start_when_calculating_bounds(self):
        data = [[-2, -3], [-1, -4]]
        stats = examine(data)
        self.assertEqual(stats['bounds'], {'x': [-3, 0], 'y': [-7, 0], 'points': 3})
        self.assertEqual(stats['travel'], 10)
        self.assertEqual(stats['motion'], [-3, -7, 5])

    def test_opposite_orientation_keeps_same_window_length(self):
        a = sketch(CORNER[:2])
        b = sketch(list(reversed(CORNER[:2])))
        self.assertEqual(a.pack()[:2], b.pack()[:2])
        self.assertEqual((a.sweep, b.sweep), (4, -4))
        self.assertEqual(b.turn(-1).turn(-1), b)

    def test_collinear_motion_accumulates_signed_endpoint(self):
        left = sketch([[3, 0], [-2, 0]])
        right = sketch([[-5, 0], [1, 0]])
        combined = left.stitch(right)
        self.assertEqual(combined.pack(), [-3, 0, 0])
        self.assertEqual(Motion().stitch(combined), combined)

    def test_stitch_translates_sweep_by_cross_product_of_joined_endpoints(self):
        first, second = CORNER[:2], CORNER[2:]
        joined = sketch(first).stitch(sketch(second))
        self.assertEqual(joined, sketch(CORNER))
        self.assertEqual(joined.pack(), [1, 0, 4])
        # Two pieces with the same endpoint may carry opposite signed areas.
        other = sketch(CORNER[1::-1]).stitch(sketch(CORNER[2:]))
        self.assertEqual(other.pack()[:2], joined.pack()[:2])
        self.assertEqual(other.sweep, -4)
        self.assertEqual(sketch(CORNER[:2]).stitch(Motion()), sketch(CORNER[:2]))
