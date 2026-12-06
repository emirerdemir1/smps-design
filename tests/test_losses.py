"""Tests for :mod:`smps_design.losses`."""

from __future__ import annotations

import math
import unittest

from smps_design.converter import Converter
from smps_design.losses import (
    Components,
    analyse,
    conduction_losses,
    efficiency,
    switching_losses,
)


def _buck():
    return Converter("buck", 12.0, 5.0, 3.0, 500e3, ripple_ratio=0.3)


class TestConductionLosses(unittest.TestCase):
    def setUp(self):
        self.c = _buck()
        self.components = Components()
        self.losses = conduction_losses(self.c, self.components)

    def test_switch_conduction(self):
        expected = (3.0 * math.sqrt(5.0 / 12.0)) ** 2 * 0.02
        self.assertAlmostEqual(self.losses.switch, expected, places=12)
        self.assertAlmostEqual(self.losses.switch, 0.075, places=12)

    def test_inductor_copper(self):
        expected = (3.0 ** 2 + 0.9 ** 2 / 12.0) * 0.01
        self.assertAlmostEqual(self.losses.inductor, expected, places=12)
        self.assertAlmostEqual(self.losses.inductor, 0.090675, places=12)

    def test_diode_conduction(self):
        self.assertAlmostEqual(self.losses.diode, 0.5 * 1.75, places=12)
        self.assertAlmostEqual(self.losses.diode, 0.875, places=12)

    def test_total(self):
        self.assertAlmostEqual(self.losses.total, 1.040675, places=12)

    def test_zero_resistances(self):
        components = Components(rds_on=0.0, dcr=0.0, vf=0.0)
        losses = conduction_losses(self.c, components)
        self.assertEqual(losses.total, 0.0)


class TestSwitchingLosses(unittest.TestCase):
    def setUp(self):
        self.c = _buck()
        self.components = Components()
        self.losses = switching_losses(self.c, self.components)

    def test_gate_drive(self):
        self.assertAlmostEqual(self.losses.gate, 10e-9 * 5.0 * 500e3, places=12)
        self.assertAlmostEqual(self.losses.gate, 0.025, places=12)

    def test_coss(self):
        self.assertAlmostEqual(self.losses.coss, 0.5 * 100e-12 * 144 * 500e3, places=12)
        self.assertAlmostEqual(self.losses.coss, 0.0036, places=12)

    def test_transition(self):
        expected = 0.5 * 12.0 * 3.0 * (10e-9 + 10e-9) * 500e3
        self.assertAlmostEqual(self.losses.transition, expected, places=12)
        self.assertAlmostEqual(self.losses.transition, 0.18, places=12)

    def test_total(self):
        self.assertAlmostEqual(self.losses.total, 0.025 + 0.0036 + 0.18, places=12)


class TestBreakdown(unittest.TestCase):
    def setUp(self):
        self.c = _buck()
        self.breakdown = analyse(self.c, Components())

    def test_total_loss(self):
        self.assertAlmostEqual(self.breakdown.total_loss, 1.249275, places=9)

    def test_output_power(self):
        self.assertAlmostEqual(self.breakdown.output_power, 15.0, places=12)

    def test_input_power(self):
        self.assertAlmostEqual(self.breakdown.input_power, 16.249275, places=9)

    def test_efficiency(self):
        self.assertAlmostEqual(self.breakdown.efficiency, 15.0 / 16.249275, places=9)
        self.assertGreater(self.breakdown.efficiency, 0.0)
        self.assertLess(self.breakdown.efficiency, 1.0)

    def test_efficiency_helper_matches(self):
        self.assertAlmostEqual(
            efficiency(self.c, Components()), self.breakdown.efficiency, places=12
        )

    def test_quiescent_adds_to_total(self):
        components = Components(quiescent=0.1)
        breakdown = analyse(self.c, components)
        self.assertAlmostEqual(
            breakdown.total_loss, self.breakdown.total_loss + 0.1, places=9
        )

    def test_breakdown_sum_matches_total(self):
        b = self.breakdown
        summed = (
            b.switch_conduction
            + b.inductor_copper
            + b.diode_conduction
            + b.gate_drive
            + b.coss
            + b.transition
            + b.quiescent
        )
        self.assertAlmostEqual(summed, b.total_loss, places=9)


class TestComponentSensitivity(unittest.TestCase):
    def test_higher_rds_on_increases_loss(self):
        c = _buck()
        low = analyse(c, Components(rds_on=0.01)).total_loss
        high = analyse(c, Components(rds_on=0.05)).total_loss
        self.assertGreater(high, low)

    def test_higher_dcr_increases_loss(self):
        c = _buck()
        low = analyse(c, Components(dcr=0.005)).total_loss
        high = analyse(c, Components(dcr=0.05)).total_loss
        self.assertGreater(high, low)

    def test_higher_vf_increases_loss(self):
        c = _buck()
        low = analyse(c, Components(vf=0.3)).total_loss
        high = analyse(c, Components(vf=0.9)).total_loss
        self.assertGreater(high, low)

    def test_higher_fsw_increases_switching_loss(self):
        slow = Converter("buck", 12.0, 5.0, 3.0, 200e3)
        fast = Converter("buck", 12.0, 5.0, 3.0, 800e3)
        self.assertGreater(
            switching_losses(fast, Components()).total,
            switching_losses(slow, Components()).total,
        )


class TestOtherTopologies(unittest.TestCase):
    def test_boost_switch_loss(self):
        c = Converter("boost", 5.0, 12.0, 1.0, 400e3)
        losses = conduction_losses(c, Components())
        expected = c.rms_switch_current ** 2 * 0.02
        self.assertAlmostEqual(losses.switch, expected, places=12)

    def test_flyback_diode_loss(self):
        c = Converter("flyback", 12.0, 5.0, 1.0, 200e3, turns_ratio=2.0)
        losses = conduction_losses(c, Components())
        self.assertAlmostEqual(losses.diode, 0.5 * c.diode_average_current, places=12)

    def test_efficiency_positive_all_topologies(self):
        points = {
            "buck": (12.0, 5.0, 3.0),
            "boost": (5.0, 12.0, 1.0),
            "buck-boost": (12.0, 5.0, 1.0),
            "flyback": (12.0, 5.0, 1.0),
        }
        for name, (vin, vout, iout) in points.items():
            c = Converter(name, vin, vout, iout, 300e3, turns_ratio=2.0)
            with self.subTest(name=name):
                value = efficiency(c, Components())
                self.assertGreater(value, 0.0)
                self.assertLess(value, 1.0)


if __name__ == "__main__":
    unittest.main()
