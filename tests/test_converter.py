"""Tests for :mod:`smps_design.converter`."""

from __future__ import annotations

import math
import unittest

from smps_design.converter import Converter, boundary_current


class TestBuckWorkedExample(unittest.TestCase):
    """Vin = 12 V, Vout = 5 V, Iout = 3 A, fsw = 500 kHz, 30% ripple."""

    def setUp(self):
        self.c = Converter("buck", 12.0, 5.0, 3.0, 500e3, ripple_ratio=0.3)

    def test_duty(self):
        self.assertAlmostEqual(self.c.duty, 5.0 / 12.0, places=12)

    def test_inductor_current(self):
        self.assertAlmostEqual(self.c.inductor_current, 3.0, places=12)

    def test_inductor_ripple(self):
        self.assertAlmostEqual(self.c.inductor_ripple, 0.9, places=12)

    def test_inductance(self):
        expected = (12.0 - 5.0) * (5.0 / 12.0) / (500e3 * 0.9)
        self.assertAlmostEqual(self.c.inductance, expected, delta=1e-12)
        self.assertAlmostEqual(self.c.inductance, 6.4814814815e-6, delta=1e-12)

    def test_default_output_ripple(self):
        self.assertAlmostEqual(self.c.vout_ripple, 0.05, places=12)

    def test_output_capacitance(self):
        expected = 0.9 / (8.0 * 500e3 * 0.05)
        self.assertAlmostEqual(self.c.output_capacitance, expected, delta=1e-12)
        self.assertAlmostEqual(self.c.output_capacitance, 4.5e-6, delta=1e-12)

    def test_ccm_boundary_and_mode(self):
        self.assertAlmostEqual(self.c.ccm_boundary_current, 0.45, places=12)
        self.assertTrue(self.c.continuous)
        self.assertEqual(self.c.mode, "CCM")

    def test_peak_currents(self):
        self.assertAlmostEqual(self.c.peak_inductor_current, 3.45, places=12)
        self.assertAlmostEqual(self.c.peak_switch_current, 3.45, places=12)
        self.assertAlmostEqual(self.c.peak_diode_current, 3.45, places=12)

    def test_rms_switch(self):
        self.assertAlmostEqual(
            self.c.rms_switch_current, 3.0 * math.sqrt(5.0 / 12.0), places=12
        )

    def test_rms_diode(self):
        self.assertAlmostEqual(
            self.c.rms_diode_current, 3.0 * math.sqrt(7.0 / 12.0), places=12
        )

    def test_rms_inductor(self):
        self.assertAlmostEqual(
            self.c.rms_inductor_current,
            math.sqrt(3.0 ** 2 + 0.9 ** 2 / 12.0),
            places=12,
        )

    def test_rms_input_cap(self):
        expected = 3.0 * math.sqrt((5.0 / 12.0) * (7.0 / 12.0))
        self.assertAlmostEqual(self.c.rms_input_cap_current, expected, places=12)

    def test_diode_average(self):
        self.assertAlmostEqual(self.c.diode_average_current, 1.75, places=12)

    def test_output_ripple_property(self):
        self.assertAlmostEqual(self.c.output_ripple, 0.05, places=12)

    def test_period_property(self):
        self.assertAlmostEqual(self.c.period, 2e-6, places=15)


class TestBuckWithESR(unittest.TestCase):
    def test_esr_consumes_ripple_budget(self):
        c = Converter("buck", 12.0, 5.0, 3.0, 500e3, esr=0.01)
        self.assertAlmostEqual(c.esr_ripple, 0.009, places=12)
        self.assertAlmostEqual(c.capacitive_ripple, 0.041, places=12)
        self.assertAlmostEqual(
            c.output_capacitance, 0.9 / (8.0 * 500e3 * 0.041), delta=1e-12
        )
        # A larger capacitor is needed once ESR eats some of the budget.
        self.assertGreater(c.output_capacitance, 4.5e-6)

    def test_esr_too_large_raises(self):
        with self.assertRaises(ValueError):
            Converter("buck", 12.0, 5.0, 3.0, 500e3, esr=0.1)


class TestBoost(unittest.TestCase):
    def setUp(self):
        self.c = Converter("boost", 5.0, 12.0, 1.0, 400e3, ripple_ratio=0.3)

    def test_duty(self):
        self.assertAlmostEqual(self.c.duty, 1.0 - 5.0 / 12.0, places=12)

    def test_inductor_current(self):
        self.assertAlmostEqual(self.c.inductor_current, 2.4, places=12)

    def test_ripple_and_inductance(self):
        self.assertAlmostEqual(self.c.inductor_ripple, 0.72, places=12)
        expected = 5.0 * (7.0 / 12.0) / (400e3 * 0.72)
        self.assertAlmostEqual(self.c.inductance, expected, delta=1e-12)

    def test_output_capacitance(self):
        expected = 1.0 * (7.0 / 12.0) / (400e3 * 0.12)
        self.assertAlmostEqual(self.c.output_capacitance, expected, delta=1e-12)

    def test_boundary_and_mode(self):
        self.assertAlmostEqual(self.c.ccm_boundary_current, 0.15, places=12)
        self.assertEqual(self.c.mode, "CCM")

    def test_rms_currents(self):
        self.assertAlmostEqual(
            self.c.rms_switch_current, 2.4 * math.sqrt(7.0 / 12.0), places=12
        )
        self.assertAlmostEqual(
            self.c.rms_diode_current, 2.4 * math.sqrt(5.0 / 12.0), places=12
        )

    def test_diode_average_is_iout(self):
        self.assertAlmostEqual(self.c.diode_average_current, 1.0, places=12)


class TestBuckBoost(unittest.TestCase):
    def setUp(self):
        self.c = Converter("buck-boost", 12.0, 5.0, 1.0, 200e3, ripple_ratio=0.3)

    def test_duty(self):
        self.assertAlmostEqual(self.c.duty, 5.0 / 17.0, places=12)

    def test_inductor_current(self):
        self.assertAlmostEqual(self.c.inductor_current, 5.0 / 12.0, places=12)

    def test_inductance(self):
        expected = 12.0 * (5.0 / 17.0) / (200e3 * 0.125)
        self.assertAlmostEqual(self.c.inductance, expected, delta=1e-12)

    def test_boundary(self):
        self.assertAlmostEqual(
            self.c.ccm_boundary_current, 0.0625 * (1.0 - 5.0 / 17.0), places=12
        )

    def test_peak_switch(self):
        self.assertAlmostEqual(
            self.c.peak_switch_current, 5.0 / 12.0 + 0.0625, places=12
        )


class TestFlyback(unittest.TestCase):
    def setUp(self):
        self.c = Converter(
            "flyback", 12.0, 5.0, 1.0, 200e3, ripple_ratio=0.3, turns_ratio=2.0
        )

    def test_duty(self):
        self.assertAlmostEqual(self.c.duty, 5.0 / 11.0, places=12)

    def test_inductor_current(self):
        expected = 1.0 * 0.5 / (1.0 - 5.0 / 11.0)
        self.assertAlmostEqual(self.c.inductor_current, expected, places=12)

    def test_inductance(self):
        expected = 12.0 * (5.0 / 11.0) / (200e3 * 0.3 * 0.9166666667)
        self.assertAlmostEqual(self.c.inductance, expected, delta=1e-11)

    def test_peak_diode_referred_to_secondary(self):
        primary_peak = self.c.inductor_current + 0.5 * self.c.inductor_ripple
        self.assertAlmostEqual(
            self.c.peak_diode_current, primary_peak / 2.0, places=12
        )

    def test_boundary(self):
        expected = 0.5 * (0.3 * 0.9166666667) * (1.0 - 5.0 / 11.0) / 2.0
        self.assertAlmostEqual(self.c.ccm_boundary_current, expected, delta=1e-9)


class TestBoundaryHelper(unittest.TestCase):
    def test_matches_converter(self):
        c = Converter("buck", 12.0, 5.0, 3.0, 500e3)
        self.assertAlmostEqual(
            boundary_current(12.0, 5.0, 500e3, c.inductance, "buck"),
            c.ccm_boundary_current,
            places=12,
        )

    def test_small_inductor_gives_dcm(self):
        # A 1 uH inductor gives a 2.9 A boundary; a 1 A load is DCM.
        boundary = boundary_current(12.0, 5.0, 500e3, 1e-6, "buck")
        self.assertGreater(boundary, 1.0)

    def test_large_inductor_gives_ccm(self):
        boundary = boundary_current(12.0, 5.0, 500e3, 1e-3, "buck")
        self.assertLess(boundary, 1.0)


class TestValidation(unittest.TestCase):
    def test_negative_inputs_raise(self):
        cases = [
            ("buck", -1.0, 5.0, 3.0, 500e3),
            ("buck", 12.0, -5.0, 3.0, 500e3),
            ("buck", 12.0, 5.0, -3.0, 500e3),
            ("buck", 12.0, 5.0, 3.0, -1.0),
        ]
        for topology, vin, vout, iout, fsw in cases:
            with self.subTest(topology=topology, vin=vin):
                with self.assertRaises(ValueError):
                    Converter(topology, vin, vout, iout, fsw)

    def test_ripple_ratio_bounds(self):
        with self.assertRaises(ValueError):
            Converter("buck", 12.0, 5.0, 3.0, 500e3, ripple_ratio=0.0)
        with self.assertRaises(ValueError):
            Converter("buck", 12.0, 5.0, 3.0, 500e3, ripple_ratio=2.5)

    def test_turns_ratio_positive(self):
        with self.assertRaises(ValueError):
            Converter("flyback", 12.0, 5.0, 1.0, 200e3, turns_ratio=0.0)

    def test_buck_requires_vout_below_vin(self):
        with self.assertRaises(ValueError):
            Converter("buck", 5.0, 12.0, 1.0, 500e3)

    def test_boost_requires_vout_above_vin(self):
        with self.assertRaises(ValueError):
            Converter("boost", 12.0, 5.0, 1.0, 500e3)

    def test_vout_ripple_positive(self):
        with self.assertRaises(ValueError):
            Converter("buck", 12.0, 5.0, 3.0, 500e3, vout_ripple=0.0)

    def test_unknown_topology_raises(self):
        with self.assertRaises(ValueError):
            Converter("cuk", 12.0, 5.0, 3.0, 500e3)


class TestAsDict(unittest.TestCase):
    def test_keys(self):
        payload = Converter("buck", 12.0, 5.0, 3.0, 500e3).as_dict()
        for key in (
            "topology",
            "duty",
            "mode",
            "inductance",
            "output_capacitance",
            "peak_switch_current",
            "rms_switch_current",
            "rms_diode_current",
            "rms_inductor_current",
            "ccm_boundary_current",
        ):
            self.assertIn(key, payload)

    def test_topology_is_lowercased(self):
        payload = Converter("Buck", 12.0, 5.0, 3.0, 500e3).as_dict()
        self.assertEqual(payload["topology"], "buck")


if __name__ == "__main__":
    unittest.main()
