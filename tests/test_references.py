# SPDX-License-Identifier: AGPL-3.0-only
import unittest

from snapref_moss.references import ADV, MIX, MULTI, DEFAULT_ROLES, resolve


class ReferenceTests(unittest.TestCase):
    def groups(self, mode=ADV, slots=(0, 1), weights=(), roles=DEFAULT_ROLES,
               separate=False, c=.5, s=.85):
        images = [str(i) if i in slots else None for i in range(11)]
        options = [*weights, *([1.] * (11 - len(weights))), *roles, separate]
        return resolve(mode, images, c, s, .4, options)

    def test_old_arguments(self):
        images = ['portrait', 'side'] + [None] * 9
        for role in ('Character', 'Style'):
            [(name, gain, cards)] = resolve(role, images, .8, .85, 1.)
            self.assertEqual((name, gain), (role, .8))
            self.assertEqual([c.weight for c in cards], [1., 1.])

    def test_dual_role(self):
        a, b = self.groups(roles=('Both', 'Style', 'Character', 'Character'),
                           weights=(.25, 1.5))
        self.assertIs(a[2][0], b[2][0])
        self.assertEqual([c.weight for c in b[2]], [.25, 1.5])
        self.assertEqual((a[1], b[1]), (.5, .85))

    def test_budget(self):
        opts = dict(slots=range(4), roles=('Both', *DEFAULT_ROLES[1:]))
        with self.assertRaisesRegex(ValueError, 'four active reads'):
            self.groups(**opts)
        for args in [dict(s=0), dict(c=0), dict(weights=(1, 0))]:
            self.assertLessEqual(sum(len(g[2]) for g in self.groups(**opts, **args)), 4)
        with self.assertRaisesRegex(ValueError, 'four active reads'):
            self.groups(MULTI, slots=range(11))

    def test_muted_primary(self):
        self.assertEqual(self.groups(weights=(0, 0)), [])
        [group] = self.groups('Character', slots=(1,), weights=(0, .6))
        self.assertEqual(group[2][0].weight, .6)
        with self.assertRaises(ValueError):
            self.groups('Character', slots=(1,))

    def test_separate(self):
        opts = dict(separate=True, slots=(0, 1, 2))
        self.assertEqual(self.groups(**opts)[0][0], MULTI)
        self.assertEqual(self.groups(weights=(0,), **opts)[0][0], 'Character')

    def test_specific_slots(self):
        weights = [i / 10 for i in range(1, 12)]
        a, b = self.groups(MIX, range(11), weights)
        self.assertEqual([c.weight for c in a[2] + b[2]], [.1, .6, .5, .7])
        a, b = self.groups(MULTI, (0, 7, 9, 10), weights)
        self.assertEqual([c.weight for c in a[2] + b[2]], [.1, .8, 1., 1.1])
        self.assertEqual(b[1], .4)

    def test_bad_inputs(self):
        for value in [-.1, 2.01, float('nan'), float('inf'), '1']:
            with self.assertRaises(ValueError):
                self.groups(weights=(value,))
        with self.assertRaises(ValueError):
            self.groups(roles=('wrong', *DEFAULT_ROLES[1:]))
        with self.assertRaises(ValueError):
            self.groups(slots=())
