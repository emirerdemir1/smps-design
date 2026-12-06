"""Tests for :mod:`smps_design.topologies`."""

from __future__ import annotations

import math
import unittest

from smps_design.topologies import (
    TOPOLOGIES,
    duty_buck,
    duty_buck_boost,
    duty_boost,
    duty_flyback,
    get_topology,
)


class TestDutyFunctions(unittest.TestCase):
    def test_duty_buck(self):
        self.assertAlmostEqual(duty_buck(12.0, 5.0), 5.0 / 12.0, places=12)

    def test_duty_boost(self):
        self.assertAlmostEqual(duty_boost(5.0, 12.0), 1.0 - 5.0 / 12.0, places=12)

    def test_duty_buck_boost(self):
        self.assertAlmostEqual(duty_buck_boost(12.0, 5.0), 5.0 / 17.0, places=12)

    def test_duty_flyback(self):
        self.assertAlmostEqual(duty_flyback(12.0, 5.0, 2.0), 5.0 / 11.0, places=12)

    def test_flyback_reduces_to_buck_boost(self):
        # With a 1:1 turns ratio the flyback duty equals the buck-boost duty.
        self.assertAlmostEqual(
            duty_flyback(12.0, 5.0, 1.0), duty_buck_boost(12.0, 5.0), places=12
        )


class TestRegistry(unittest.TestCase):
    def test_keys(self):
        self.assertEqual(
            set(TOPOLOGIES), {"buck", "boost", "buck-boost", "flyback"}
        )

    def test_get_topology_identity(self):
        for name in TOPOLOGIES:
            with self.subTest(name=name):
                self.assertIs(get_topology(name), TOPOLOGIES[name])

    def test_get_topology_case_insensitive(self):
        self.assertIs(get_topology("Buck"), TOPOLOGIES["buck"])

    def test_unknown_raises(self):
        with self.assertRaises(ValueError):
            get_topology("cuk")

    def test_isolated_flags(self):
        self.assertTrue(TOPOLOGIES["flyback"].isolated)
        for name in ("buck", "boost", "buck-boost"):
            self.assertFalse(TOPOLOGIES[name].isolated)

    def test_inverting_flags(self):
        self.assertTrue(TOPOLOGIES["buck-boost"].inverting)
        self.assertTrue(TOPOLOGIES["flyback"].inverting)
        self.assertFalse(TOPOLOGIES["buck"].inverting)
        self.assertFalse(TOPOLOGIES["boost"].inverting)

    def test_duty_in_unit_interval(self):
        points = {
            "buck": (12.0, 5.0),
            "boost": (5.0, 12.0),
            "buck-boost": (12.0, 5.0),
            "flyback": (12.0, 5.0),
        }
        for name, (vin, vout) in points.items():
            with self.subTest(name=name):
                topology = TOPOLOGIES[name]
                duty = topology.duty(vin, vout, 2.0)
                self.assertGreater(duty, 0.0)
                self.assertLess(duty, 1.0)


class TestCCMRatio(unittest.TestCase):
    def test_buck_ratio_is_one(self):
        self.assertAlmostEqual(TOPOLOGIES["buck"].ccm_ratio(0.4), 1.0, places=12)

    def test_boost_ratio(self):
        duty = duty_boost(5.0, 12.0)
        self.assertAlmostEqual(
            TOPOLOGIES["boost"].ccm_ratio(duty), 1.0 - duty, places=12
        )

    def test_flyback_ratio(self):
        duty = duty_flyback(12.0, 5.0, 2.0)
        self.assertAlmostEqual(
            TOPOLOGIES["flyback"].ccm_ratio(duty, 2.0),
            (1.0 - duty) / 2.0,
            places=12,
        )


class TestTopologyFormulas(unittest.TestCase):
    def test_on_voltage_buck(self):
        self.assertAlmostEqual(
            TOPOLOGIES["buck"].on_voltage(12.0, 5.0), 7.0, places=12
        )

    def test_on_voltage_vin_for_others(self):
        for name in ("boost", "buck-boost", "flyback"):
            with self.subTest(name=name):
                self.assertAlmostEqual(
                    TOPOLOGIES[name].on_voltage(12.0, 5.0), 12.0, places=12
                )

    def test_inductor_current_boost(self):
        self.assertAlmostEqual(
            TOPOLOGIES["boost"].inductor_current(5.0, 12.0, 1.0),
            1.0 * 12.0 / 5.0,
            places=12,
        )

    def test_inductor_current_flyback(self):
        duty = duty_flyback(12.0, 5.0, 2.0)
        expected = 1.0 * 0.5 / (1.0 - duty)
        self.assertAlmostEqual(
            TOPOLOGIES["flyback"].inductor_current(12.0, 5.0, 1.0, 2.0),
            expected,
            places=12,
        )

    def test_peak_switch(self):
        self.assertAlmostEqual(
            TOPOLOGIES["buck"].peak_switch(3.0, 0.9), 3.45, places=12
        )

    def test_peak_diode_flyback(self):
        expected = (0.9166666667 + 0.5 * 0.275) / 2.0
        self.assertAlmostEqual(
            TOPOLOGIES["flyback"].peak_diode(0.9166666667, 0.275, 2.0),
            expected,
            places=9,
        )

    def test_rms_switch_buck(self):
        duty = duty_buck(12.0, 5.0)
        self.assertAlmostEqual(
            TOPOLOGIES["buck"].rms_switch(3.0, duty),
            3.0 * math.sqrt(duty),
            places=12,
        )

    def test_rms_diode_flyback(self):
        duty = duty_flyback(12.0, 5.0, 2.0)
        self.assertAlmostEqual(
            TOPOLOGIES["flyback"].rms_diode(0.9166666667, duty, 2.0),
            0.9166666667 * math.sqrt(1.0 - duty) / 2.0,
            places=9,
        )

    def test_rms_inductor(self):
        self.assertAlmostEqual(
            TOPOLOGIES["buck"].rms_inductor(3.0, 0.9),
            math.sqrt(3.0 ** 2 + 0.9 ** 2 / 12.0),
            places=12,
        )

    def test_rms_input_cap_boost_is_ripple_over_sqrt12(self):
        self.assertAlmostEqual(
            TOPOLOGIES["boost"].rms_input_cap(2.4, 0.72, 0.58),
            0.72 / math.sqrt(12.0),
            places=12,
        )

    def test_diode_average_buck(self):
        self.assertAlmostEqual(
            TOPOLOGIES["buck"].diode_average(3.0, 0.4166666667),
            3.0 * (1.0 - 0.4166666667),
            places=9,
        )

    def test_diode_average_boost_is_iout(self):
        self.assertAlmostEqual(
            TOPOLOGIES["boost"].diode_average(1.0, 0.58), 1.0, places=12
        )


if __name__ == "__main__":
    unittest.main()
