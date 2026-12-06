"""Command line interface for smps-design.

Four subcommands are provided -- ``buck``, ``boost``, ``buck-boost`` and
``flyback``.  Each takes the same operating-point and component arguments,
prints an aligned design report, and writes:

* ``design.json`` -- every computed quantity;
* ``inductor.csv`` -- the inductor-current waveform;
* ``ripple.csv`` -- the output-ripple waveform;
* ``inductor_current.svg`` and ``output_ripple.svg``.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

from .converter import Converter
from .feedback import design_from_plant, phase_margin_deg
from .losses import Components, analyse
from .plot import (
    inductor_current_series,
    inductor_current_svg,
    output_ripple_series,
    output_ripple_svg,
)
from .topologies import TOPOLOGIES

__all__ = ["build_parser", "main"]

_PREFIXES = (
    (1e9, "G"),
    (1e6, "M"),
    (1e3, "k"),
    (1.0, ""),
    (1e-3, "m"),
    (1e-6, "u"),
    (1e-9, "n"),
    (1e-12, "p"),
)


def _si(value, unit="", digits=4):
    """Format ``value`` with an engineering SI prefix, e.g. ``6.481 uH``."""
    if value == 0:
        return "0 %s" % unit
    sign = "-" if value < 0 else ""
    magnitude = abs(value)
    for scale, prefix in _PREFIXES:
        if magnitude >= scale:
            return "%s%.*g %s%s" % (sign, digits, magnitude / scale, prefix, unit)
    return "%s%.*g p%s" % (sign, digits, magnitude / 1e-12, unit)


def _write_json(path, payload):
    with path.open("w") as fh:
        json.dump(payload, fh, indent=2)
        fh.write("\n")


def _write_series(path, header, series):
    with path.open("w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(header)
        for row in series:
            writer.writerow(row)


def _output_lc_plant(converter):
    """Return a normalised second-order output LC plant callable ``f -> complex``.

    ``Gp(s) = 1 / (1 + s/(Q*w0) + (s/w0)^2)`` with ``w0 = 1/sqrt(L*Cout)`` and
    ``Q = 1``.  Handy for a quick type-II compensator placement.
    """
    omega0 = 1.0 / math.sqrt(converter.inductance * converter.output_capacitance)
    quality = 1.0

    def plant(f):
        s = 2j * math.pi * f
        return 1.0 / (1.0 + s / (quality * omega0) + (s / omega0) ** 2)

    return plant


def _run_converter(args):
    try:
        converter = Converter(
            topology=args.topology,
            vin=args.vin,
            vout=args.vout,
            iout=args.iout,
            fsw=args.fsw,
            ripple_ratio=args.ripple,
            vout_ripple=args.vout_ripple,
            esr=args.esr,
            turns_ratio=args.turns_ratio,
        )
    except ValueError as error:
        raise SystemExit("invalid design: %s" % error)
    components = Components(
        rds_on=args.rds_on,
        dcr=args.dcr,
        vf=args.vf,
        qg=args.qg,
        vgs=args.vgs,
        coss=args.coss,
        tr=args.tr,
        tf=args.tf,
        quiescent=args.quiescent,
    )
    losses = analyse(converter, components)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    payload = converter.as_dict()
    payload["losses"] = {
        "switch_conduction": losses.switch_conduction,
        "inductor_copper": losses.inductor_copper,
        "diode_conduction": losses.diode_conduction,
        "gate_drive": losses.gate_drive,
        "coss": losses.coss,
        "transition": losses.transition,
        "quiescent": losses.quiescent,
        "total_loss": losses.total_loss,
        "output_power": losses.output_power,
        "input_power": losses.input_power,
        "efficiency": losses.efficiency,
    }

    compensator = None
    achieved_margin = None
    if args.fc is not None:
        plant = _output_lc_plant(converter)
        compensator = design_from_plant(plant, args.fc, args.phase_margin)
        achieved_margin = phase_margin_deg(plant, compensator)
        payload["compensator"] = {
            "fc": args.fc,
            "phase_margin_target": args.phase_margin,
            "phase_margin_achieved": achieved_margin,
            "fz": compensator.fz,
            "fp": compensator.fp,
            "k": compensator.k,
        }
    else:
        payload["compensator"] = None
    _write_json(out_dir / "design.json", payload)

    inductor = inductor_current_series(converter)
    _write_series(
        out_dir / "inductor.csv", ["time_s", "current_a"], inductor
    )
    ripple = output_ripple_series(converter)
    _write_series(out_dir / "ripple.csv", ["time_s", "voltage_v"], ripple)
    with (out_dir / "inductor_current.svg").open("w") as fh:
        fh.write(inductor_current_svg(converter) + "\n")
    with (out_dir / "output_ripple.svg").open("w") as fh:
        fh.write(output_ripple_svg(converter) + "\n")

    print("smps-design %s" % converter.topology)
    print("  vin            : %s" % _si(converter.vin, "V"))
    print("  vout           : %s" % _si(converter.vout, "V"))
    print("  iout           : %s" % _si(converter.iout, "A"))
    print("  fsw            : %s" % _si(converter.fsw, "Hz"))
    print("  duty (D)       : %.4f" % converter.duty)
    print("  mode           : %s" % converter.mode)
    print("  inductor L     : %s" % _si(converter.inductance, "H"))
    print(
        "  I_L ripple     : %s (%.1f %%)"
        % (_si(converter.inductor_ripple, "A"), 100.0 * converter.ripple_ratio)
    )
    print("  I_L average    : %s" % _si(converter.inductor_current, "A"))
    print("  Cout           : %s" % _si(converter.output_capacitance, "F"))
    print(
        "  Vout ripple    : %s (cap %s, esr %s)"
        % (
            _si(converter.output_ripple, "V"),
            _si(converter.capacitive_ripple, "V"),
            _si(converter.esr_ripple, "V"),
        )
    )
    print("  I peak switch  : %s" % _si(converter.peak_switch_current, "A"))
    print("  I peak diode   : %s" % _si(converter.peak_diode_current, "A"))
    print("  I rms switch   : %s" % _si(converter.rms_switch_current, "A"))
    print("  I rms diode    : %s" % _si(converter.rms_diode_current, "A"))
    print("  I rms inductor : %s" % _si(converter.rms_inductor_current, "A"))
    print("  I ccm boundary : %s" % _si(converter.ccm_boundary_current, "A"))
    print("  losses         :")
    print("    switch cond  : %s" % _si(losses.switch_conduction, "W"))
    print("    inductor dcr : %s" % _si(losses.inductor_copper, "W"))
    print("    diode cond   : %s" % _si(losses.diode_conduction, "W"))
    print("    gate drive   : %s" % _si(losses.gate_drive, "W"))
    print("    coss         : %s" % _si(losses.coss, "W"))
    print("    transition   : %s" % _si(losses.transition, "W"))
    print("    total        : %s" % _si(losses.total_loss, "W"))
    print("  efficiency     : %.2f %%" % (100.0 * losses.efficiency))
    if compensator is not None:
        print("  compensator    :")
        print("    crossover    : %s" % _si(args.fc, "Hz"))
        print("    zero  fz     : %s" % _si(compensator.fz, "Hz"))
        print("    pole  fp     : %s" % _si(compensator.fp, "Hz"))
        print("    gain  k      : %s" % _si(compensator.k, ""))
        if achieved_margin is None:
            print("    phase margin : n/a")
        else:
            print("    phase margin : %.1f deg" % achieved_margin)
    print("  wrote          : %s" % (out_dir / "design.json"))
    print("  wrote          : %s" % (out_dir / "inductor.csv"))
    print("  wrote          : %s" % (out_dir / "ripple.csv"))
    print("  wrote          : %s" % (out_dir / "inductor_current.svg"))
    print("  wrote          : %s" % (out_dir / "output_ripple.svg"))
    return 0


def _add_common_arguments(parser):
    parser.add_argument("--vin", type=float, required=True, help="input voltage (V)")
    parser.add_argument("--vout", type=float, required=True, help="output voltage (V)")
    parser.add_argument("--iout", type=float, required=True, help="output current (A)")
    parser.add_argument("--fsw", type=float, default=500e3, help="switching frequency (Hz)")
    parser.add_argument("--ripple", type=float, default=0.3, help="inductor ripple ratio")
    parser.add_argument(
        "--vout-ripple", dest="vout_ripple", type=float, default=None,
        help="output ripple target (V); defaults to 1%% of vout",
    )
    parser.add_argument("--esr", type=float, default=0.0, help="output cap ESR (ohm)")
    parser.add_argument("--turns-ratio", dest="turns_ratio", type=float, default=1.0,
                        help="Np/Ns for the flyback")
    parser.add_argument("--rds-on", dest="rds_on", type=float, default=0.02, help="switch Rds(on)")
    parser.add_argument("--dcr", type=float, default=0.01, help="inductor DCR (ohm)")
    parser.add_argument("--vf", type=float, default=0.5, help="diode forward voltage (V)")
    parser.add_argument("--qg", type=float, default=10e-9, help="gate charge (C)")
    parser.add_argument("--vgs", type=float, default=5.0, help="gate drive voltage (V)")
    parser.add_argument("--coss", type=float, default=100e-12, help="switch Coss (F)")
    parser.add_argument("--tr", type=float, default=10e-9, help="rise time (s)")
    parser.add_argument("--tf", type=float, default=10e-9, help="fall time (s)")
    parser.add_argument("--quiescent", type=float, default=0.0, help="quiescent loss (W)")
    parser.add_argument("--fc", type=float, default=None, help="target crossover (Hz)")
    parser.add_argument("--phase-margin", dest="phase_margin", type=float, default=60.0,
                        help="target phase margin (deg)")
    parser.add_argument("--out", default="out", help="output directory")


def build_parser():
    """Build and return the argument parser for the ``smps-design`` CLI."""
    parser = argparse.ArgumentParser(
        prog="smps-design",
        description="Switch-mode power supply design calculator, from scratch.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("buck", "boost", "buck-boost", "flyback"):
        topo = TOPOLOGIES[name]
        sp = sub.add_parser(name, help=topo.description)
        _add_common_arguments(sp)
        sp.set_defaults(func=_run_converter, topology=name)
    return parser


def main(argv=None):
    """Entry point.  ``argv`` defaults to ``sys.argv[1:]`` when ``None``."""
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)
