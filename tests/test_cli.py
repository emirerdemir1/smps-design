"""Tests for the :mod:`smps_design.cli` command line interface."""

from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from smps_design.cli import main


class _TempOutMixin:
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.out = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def design(self):
        return json.loads((self.out / "design.json").read_text())


class TestBuckCommand(_TempOutMixin, unittest.TestCase):
    def _run(self):
        return main(
            [
                "buck", "--vin", "12", "--vout", "5", "--iout", "3",
                "--fsw", "500e3", "--out", str(self.out),
            ]
        )

    def test_creates_all_files(self):
        rc = self._run()
        self.assertEqual(rc, 0)
        for name in (
            "design.json",
            "inductor.csv",
            "ripple.csv",
            "inductor_current.svg",
            "output_ripple.svg",
        ):
            self.assertTrue((self.out / name).exists(), name)

    def test_design_values(self):
        self._run()
        payload = self.design()
        self.assertEqual(payload["topology"], "buck")
        self.assertAlmostEqual(payload["duty"], 5.0 / 12.0, places=12)
        self.assertAlmostEqual(payload["inductance"], 6.4814814815e-6, delta=1e-12)
        self.assertEqual(payload["mode"], "CCM")

    def test_inductor_csv(self):
        self._run()
        with (self.out / "inductor.csv").open(newline="") as fh:
            rows = list(csv.reader(fh))
        self.assertEqual(rows[0], ["time_s", "current_a"])
        self.assertEqual(len(rows) - 1, 129)

    def test_ripple_csv(self):
        self._run()
        with (self.out / "ripple.csv").open(newline="") as fh:
            rows = list(csv.reader(fh))
        self.assertEqual(rows[0], ["time_s", "voltage_v"])
        self.assertGreater(len(rows) - 1, 1)

    def test_svg_files(self):
        self._run()
        text = (self.out / "inductor_current.svg").read_text()
        self.assertTrue(text.startswith("<svg"))
        self.assertIn("<polyline", text)

    def test_losses_recorded(self):
        self._run()
        losses = self.design()["losses"]
        self.assertAlmostEqual(losses["efficiency"], 0.9231181083, places=6)
        self.assertGreater(losses["total_loss"], 1.0)


class TestOtherTopologies(_TempOutMixin, unittest.TestCase):
    def test_boost(self):
        rc = main(
            ["boost", "--vin", "5", "--vout", "12", "--iout", "1",
             "--fsw", "400e3", "--out", str(self.out)]
        )
        self.assertEqual(rc, 0)
        self.assertAlmostEqual(self.design()["duty"], 7.0 / 12.0, places=12)

    def test_buck_boost(self):
        rc = main(
            ["buck-boost", "--vin", "12", "--vout", "5", "--iout", "1",
             "--fsw", "200e3", "--out", str(self.out)]
        )
        self.assertEqual(rc, 0)
        self.assertAlmostEqual(self.design()["duty"], 5.0 / 17.0, places=12)

    def test_flyback(self):
        rc = main(
            ["flyback", "--vin", "12", "--vout", "5", "--iout", "1",
             "--fsw", "200e3", "--turns-ratio", "2", "--out", str(self.out)]
        )
        self.assertEqual(rc, 0)
        self.assertAlmostEqual(self.design()["duty"], 5.0 / 11.0, places=12)


class TestCompensatorOption(_TempOutMixin, unittest.TestCase):
    def test_compensator_written(self):
        main(
            ["buck", "--vin", "12", "--vout", "5", "--iout", "3",
             "--fsw", "500e3", "--fc", "20000", "--phase-margin", "60",
             "--out", str(self.out)]
        )
        compensator = self.design()["compensator"]
        self.assertIsNotNone(compensator)
        self.assertAlmostEqual(compensator["phase_margin_achieved"], 60.0, delta=1.0)
        self.assertLess(compensator["fz"], compensator["fp"])

    def test_no_compensator_without_fc(self):
        main(
            ["buck", "--vin", "12", "--vout", "5", "--iout", "3",
             "--out", str(self.out)]
        )
        self.assertIsNone(self.design()["compensator"])


class TestValidation(_TempOutMixin, unittest.TestCase):
    def test_buck_above_vin_exits(self):
        with self.assertRaises(SystemExit):
            main(
                ["buck", "--vin", "5", "--vout", "12", "--iout", "1",
                 "--out", str(self.out)]
            )

    def test_bad_ripple_exits(self):
        with self.assertRaises(SystemExit):
            main(
                ["buck", "--vin", "12", "--vout", "5", "--iout", "3",
                 "--ripple", "3", "--out", str(self.out)]
            )

    def test_boost_below_vin_exits(self):
        with self.assertRaises(SystemExit):
            main(
                ["boost", "--vin", "12", "--vout", "5", "--iout", "1",
                 "--out", str(self.out)]
            )


if __name__ == "__main__":
    unittest.main()
