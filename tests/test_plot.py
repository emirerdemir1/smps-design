"""Tests for :mod:`smps_design.plot`."""

from __future__ import annotations

import unittest

from smps_design.converter import Converter
from smps_design.plot import (
    inductor_current_series,
    inductor_current_svg,
    output_ripple_series,
    output_ripple_svg,
    svg_line_plot,
)


def _buck():
    return Converter("buck", 12.0, 5.0, 3.0, 500e3, ripple_ratio=0.3)


class TestInductorSeries(unittest.TestCase):
    def setUp(self):
        self.c = _buck()
        self.series = inductor_current_series(self.c, cycles=2, points_per_cycle=64)

    def test_length(self):
        self.assertEqual(len(self.series), 2 * 64 + 1)

    def test_start_value(self):
        self.assertAlmostEqual(self.series[0][1], 2.55, places=9)

    def test_stays_within_ripple_band(self):
        values = [value for _, value in self.series]
        self.assertGreater(min(values), 2.55 - 0.06)
        self.assertLess(max(values), 3.45 + 0.06)

    def test_time_is_monotonic(self):
        times = [t for t, _ in self.series]
        self.assertEqual(times, sorted(times))

    def test_first_time_is_zero(self):
        self.assertEqual(self.series[0][0], 0.0)

    def test_invalid_arguments(self):
        with self.assertRaises(ValueError):
            inductor_current_series(self.c, cycles=0)
        with self.assertRaises(ValueError):
            inductor_current_series(self.c, points_per_cycle=2)


class TestRippleSeries(unittest.TestCase):
    def setUp(self):
        self.c = _buck()
        self.series = output_ripple_series(self.c, cycles=2, points_per_cycle=64)

    def test_length(self):
        self.assertEqual(len(self.series), 2 * 64 + 1)

    def test_centred_on_vout(self):
        values = [value for _, value in self.series]
        self.assertAlmostEqual(min(values), 4.975, places=9)
        self.assertAlmostEqual(max(values), 5.025, places=9)

    def test_peak_to_peak_is_output_ripple(self):
        values = [value for _, value in self.series]
        self.assertAlmostEqual(max(values) - min(values), self.c.output_ripple, places=9)

    def test_invalid_arguments(self):
        with self.assertRaises(ValueError):
            output_ripple_series(self.c, cycles=0)
        with self.assertRaises(ValueError):
            output_ripple_series(self.c, points_per_cycle=2)


class TestSvgLinePlot(unittest.TestCase):
    def test_contains_svg_tags(self):
        svg = svg_line_plot([(0.0, 0.0), (1.0, 1.0)], "title", "y")
        self.assertTrue(svg.startswith("<svg"))
        self.assertTrue(svg.rstrip().endswith("</svg>"))
        self.assertIn("<polyline", svg)
        self.assertIn("points=", svg)

    def test_width_and_height(self):
        svg = svg_line_plot([(0.0, 0.0), (1.0, 1.0)], "title", "y", width=800, height=400)
        self.assertIn('width="800"', svg)
        self.assertIn('height="400"', svg)

    def test_flat_series_does_not_crash(self):
        svg = svg_line_plot([(0.0, 1.0), (1.0, 1.0)], "flat", "y")
        self.assertIn("<polyline", svg)

    def test_empty_series_raises(self):
        with self.assertRaises(ValueError):
            svg_line_plot([], "title", "y")

    def test_title_is_escaped(self):
        svg = svg_line_plot([(0.0, 0.0), (1.0, 1.0)], "a<b&c", "y")
        self.assertIn("a&lt;b&amp;c", svg)


class TestConveniencePlotters(unittest.TestCase):
    def test_inductor_current_svg(self):
        svg = inductor_current_svg(_buck())
        self.assertTrue(svg.startswith("<svg"))
        self.assertIn("buck", svg)

    def test_output_ripple_svg(self):
        svg = output_ripple_svg(_buck())
        self.assertTrue(svg.startswith("<svg"))
        self.assertIn("ripple", svg)

    def test_non_buck_topo_plots(self):
        for name, (vin, vout) in {
            "boost": (5.0, 12.0),
            "buck-boost": (12.0, 5.0),
            "flyback": (12.0, 5.0),
        }.items():
            c = Converter(name, vin, vout, 1.0, 300e3, turns_ratio=2.0)
            with self.subTest(name=name):
                self.assertIn("<polyline", inductor_current_svg(c))
                self.assertIn("<polyline", output_ripple_svg(c))


if __name__ == "__main__":
    unittest.main()
