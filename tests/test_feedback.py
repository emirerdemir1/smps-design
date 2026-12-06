"""Tests for :mod:`smps_design.feedback`."""

from __future__ import annotations

import cmath
import math
import unittest

from smps_design.feedback import (
    MAX_BOOST_DEG,
    TypeII,
    design_from_plant,
    design_type_ii,
    find_crossover,
    loop_response,
    phase_margin_deg,
)


def _plant(f):
    """A typical plant: one pole at the origin, one pole at 5 kHz."""
    omega = 2.0 * math.pi * f
    return 1.0 / ((1j * omega) * (1.0 + 1j * omega / (2.0 * math.pi * 5000.0)))


class TestDesignFromPlant(unittest.TestCase):
    def setUp(self):
        self.fc = 2000.0
        self.comp = design_from_plant(_plant, self.fc, 60.0)

    def test_zero_below_crossover(self):
        self.assertLess(self.comp.fz, self.fc)

    def test_pole_above_crossover(self):
        self.assertGreater(self.comp.fp, self.fc)

    def test_crossover_is_geometric_mean(self):
        self.assertAlmostEqual(
            math.sqrt(self.comp.fz * self.comp.fp), self.fc, delta=1e-6
        )

    def test_gain_at_crossover_is_inverse_plant_gain(self):
        plant_gain = abs(_plant(self.fc))
        self.assertAlmostEqual(self.comp.gain(self.fc), 1.0 / plant_gain, places=6)

    def test_phase_at_crossover_is_minus_90_plus_boost(self):
        plant_phase = math.degrees(cmath.phase(_plant(self.fc)))
        boost = 60.0 - 90.0 - plant_phase
        self.assertAlmostEqual(self.comp.phase_deg(self.fc), -90.0 + boost, places=6)

    def test_crossover_found_near_target(self):
        found = find_crossover(_plant, self.comp)
        self.assertAlmostEqual(found, self.fc, delta=5.0)

    def test_phase_margin_near_target(self):
        margin = phase_margin_deg(_plant, self.comp)
        self.assertAlmostEqual(margin, 60.0, delta=1.0)


class TestDesignTypeII(unittest.TestCase):
    def test_unity_plant_gain_sets_unit_compensator_gain(self):
        comp = design_type_ii(1000.0, 60.0, 1.0, -90.0)
        self.assertAlmostEqual(comp.gain(1000.0), 1.0, places=6)

    def test_zero_boost_collapses_zero_and_pole(self):
        # A plant with zero phase and a 90 degree margin needs no boost.
        comp = design_type_ii(1000.0, 90.0, 1.0, 0.0)
        self.assertAlmostEqual(comp.fz, 1000.0, places=6)
        self.assertAlmostEqual(comp.fp, 1000.0, places=6)

    def test_more_margin_widens_the_zero_pole_spread(self):
        low = design_type_ii(1000.0, 45.0, 1.0, -90.0)
        high = design_type_ii(1000.0, 70.0, 1.0, -90.0)
        self.assertLess(high.fz, low.fz)
        self.assertGreater(high.fp, low.fp)

    def test_boost_is_clamped(self):
        comp = design_type_ii(1000.0, 80.0, 1.0, -180.0)
        self.assertGreater(comp.fz, 0.0)
        self.assertTrue(math.isfinite(comp.fp))
        # The requested boost exceeds the maximum, so the placement saturates.
        self.assertLess(comp.fz, 1000.0)

    def test_max_boost_constant(self):
        self.assertEqual(MAX_BOOST_DEG, 88.0)

    def test_invalid_crossover_raises(self):
        with self.assertRaises(ValueError):
            design_type_ii(0.0, 60.0, 1.0, -90.0)

    def test_invalid_plant_gain_raises(self):
        with self.assertRaises(ValueError):
            design_type_ii(1000.0, 60.0, 0.0, -90.0)


class TestTypeIIResponse(unittest.TestCase):
    def setUp(self):
        self.comp = TypeII(k=1e6, fz=100.0, fp=100000.0)

    def test_response_is_complex(self):
        self.assertIsInstance(self.comp.response(1000.0), complex)

    def test_gain_equals_abs_response(self):
        self.assertAlmostEqual(self.comp.gain(1000.0), abs(self.comp.response(1000.0)), places=12)

    def test_gain_db(self):
        expected = 20.0 * math.log10(self.comp.gain(500.0))
        self.assertAlmostEqual(self.comp.gain_db(500.0), expected, places=9)

    def test_phase_between_minus_90_and_plus_90(self):
        phase = self.comp.phase_deg(1000.0)
        self.assertGreater(phase, -90.0)
        self.assertLess(phase, 90.0)

    def test_high_frequency_rolls_off(self):
        self.assertLess(self.comp.gain(1e6), self.comp.gain(1e4))


class TestLoopHelpers(unittest.TestCase):
    def setUp(self):
        self.comp = design_from_plant(_plant, 2000.0, 60.0)

    def test_loop_response_matches_product(self):
        f = 1500.0
        self.assertAlmostEqual(
            loop_response(_plant, self.comp, f),
            _plant(f) * self.comp.response(f),
            places=12,
        )

    def test_crossover_is_float(self):
        found = find_crossover(_plant, self.comp, fmin=100.0, fmax=100000.0)
        self.assertIsInstance(found, float)

    def test_phase_margin_is_positive(self):
        margin = phase_margin_deg(_plant, self.comp)
        self.assertGreater(margin, 0.0)


if __name__ == "__main__":
    unittest.main()
