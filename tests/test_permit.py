from copy import deepcopy

from support import CORNER, STRAIGHT, Room, page
from sweepslate.permit import compare_cards, manifest, preview, read_file, validated
from sweepslate.storage import Hold, fingerprint


class TestPermit(Room):
    def setUp(self):
        super().setUp()
        self.sample()

    def test_frozen_permit_is_not_replaced_by_later_dispute(self):
        initial = self.shop.office.issue('trial', 'pair')
        self.shop.pages.ingest('trial', page('late-warning', CORNER, 1, 2))
        self.assertEqual(self.shop.office.issue('trial', 'pair'), initial)
        view = self.shop.office.audit(initial)
        self.assertEqual(view['conflicts'], [1])
        self.assertFalse(view['matches'])
        self.assertIsNone(view['now'])
        self.assertEqual(view['original'], initial['body']['evidence'])

    def test_same_material_cannot_get_both_scopes_in_the_office(self):
        first = self.shop.office.issue('trial', 'master')
        with self.assertRaisesRegex(Hold, 'different shape'):
            self.shop.office.issue('trial', 'pair')
        self.assertEqual(self.shop.office.lookup('trial'), first)
        self.assertEqual(manifest(first)['piece_steps'], {'main': 4})

    def test_transferred_ticket_has_only_verified_physical_pieces(self):
        shipment = self.shop.handoff('trial', 'bench', 'pair')
        permit = shipment['permit']
        file = self.home/'trial-pass.json'
        self.assertEqual(read_file(file), permit)
        self.assertEqual(shipment['installed']['permit'], permit['identity'])
        self.assertEqual(manifest(permit)['piece_steps'], {'left': 2, 'right': 2})
        self.assertTrue(self.shop.office.audit(permit)['matches'])
        self.assertEqual(preview(permit, 'left')['axis_world'], [3, 0])
        with self.assertRaisesRegex(Hold, 'permit piece'):
            preview(permit, 'main')

    def test_editor_cannot_change_target_without_new_fingerprint(self):
        permit = deepcopy(self.shop.office.issue('trial'))
        permit['body']['targets']['main']['motion'][2] += 1
        with self.assertRaisesRegex(Hold, 'does not match'):
            validated(permit)

    def test_structural_validation_requires_exact_physical_scope_after_hashing(self):
        permit = deepcopy(self.shop.office.issue('trial', 'pair'))
        permit['body']['targets']['left']['span'] = [0, 3]
        permit['identity'] = fingerprint(permit['body'])
        with self.assertRaisesRegex(Hold, 'differs'):
            validated(permit)

    def test_version_boolean_and_missing_target_are_rejected(self):
        permit = self.shop.office.issue('trial', 'pair')
        with self.assertRaisesRegex(Hold, 'version'):
            validated({**permit, 'version': True})
        broken = deepcopy(permit)
        broken['body']['targets'].pop('left')
        broken['identity'] = fingerprint(broken['body'])
        with self.assertRaisesRegex(Hold, 'piece set'):
            validated(broken)

    def test_comparison_names_material_scale_and_target_changes(self):
        first = self.shop.office.issue('trial', 'master')
        separate = self.sample('second', STRAIGHT)
        second = self.shop.office.issue('second', 'pair')
        view = compare_cards(first, second)
        self.assertFalse(view['same_material'])
        self.assertFalse(view['same_scope'])
        self.assertFalse(view['same_ticket'])
        self.assertFalse(view['same_evidence'])
        self.assertIsNotNone(separate['certificate'])
        self.assertEqual(view['different_targets'], [])
        self.assertEqual(view['only_first'], ['main'])
        self.assertEqual(view['only_second'], ['left', 'right'])
