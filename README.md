# smps-design

[![tests](https://github.com/emirerdemir1/smps-design/actions/workflows/tests.yml/badge.svg)](https://github.com/emirerdemir1/smps-design/actions/workflows/tests.yml)

**Dependency-free switch-mode power-supply design, written from scratch.**

`smps-design` is a small, pure-Python toolkit for designing buck, boost,
buck-boost and flyback converters. Given an operating point it computes the duty
cycle, the inductor, the output capacitor, the switch/diode/inductor current
stresses, a first-order loss and efficiency estimate, a type-II loop
compensator, and SVG waveform plots. Everything is implemented by hand using
only the Python standard library — no NumPy, no SciPy, no Matplotlib. It is
useful as a reference implementation, a teaching aid, and a lightweight
command-line tool for quick design trades.

- Pure standard library: `math`, `cmath`, `json`, `csv`, `argparse`, `pathlib`, `dataclasses`.
- Python 3.9+ compatible.
- Buck, boost, buck-boost and flyback topologies with CCM/DCM checks.
- Inductor, output capacitor (with ESR), and peak/RMS current calculations.
- Conduction and switching loss accounting with an efficiency figure.
- A type-II compensator placed from a target crossover and phase margin.
- Dependency-free SVG plots of the inductor current and the output ripple.
- A CLI (`buck`, `boost`, `buck-boost`, `flyback`) that writes CSV, JSON and SVG.

## Modules

| Module | Contents |
| --- | --- |
| `smps_design/topologies.py` | `Topology`, `TOPOLOGIES`, `get_topology`, `duty_buck`, `duty_boost`, `duty_buck_boost`, `duty_flyback` |
| `smps_design/converter.py` | `Converter`, `boundary_current` |
| `smps_design/losses.py` | `Components`, `conduction_losses`, `switching_losses`, `analyse`, `efficiency` |
| `smps_design/feedback.py` | `TypeII`, `design_type_ii`, `design_from_plant`, `find_crossover`, `phase_margin_deg` |
| `smps_design/plot.py` | `inductor_current_series`, `output_ripple_series`, `svg_line_plot`, `inductor_current_svg`, `output_ripple_svg` |
| `smps_design/cli.py` | `build_parser`, `main` — the `buck`, `boost`, `buck-boost` and `flyback` subcommands |
| `smps_design/__main__.py` | Enables `python -m smps_design` |

## Design equations

For the buck converter the core relations are::

    D   = Vout / Vin
    dI  = ripple * I_L                       (inductor current ripple)
    L   = (Vin - Vout) * D / (fsw * dI)
    Cout = dI / (8 * fsw * dVcap)            (capacitive ripple)
    dVesr = dI * ESR                         (resistive ripple)
    I_boundary = dI / 2                      (CCM/DCM boundary)

The boost uses ``D = 1 - Vin/Vout`` with ``L = Vin * D / (fsw * dI)``, the
buck-boost uses ``D = Vout / (Vin + Vout)``, and the flyback uses
``D = N*Vout / (N*Vout + Vin)`` with ``N = Np/Ns``. The switch/diode/inductor
RMS currents use the standard ``I*sqrt(D)`` / ``I*sqrt(1-D)`` approximations,
and the losses are ``I^2*R`` for conduction, ``Vf*I_avg`` for the diode, plus
gate-drive, ``Coss`` and transition switching terms.

## Installation

```bash
pip install .
```

or, for development, simply run from the repository root without installing:

```bash
python -m smps_design --help
```

## Command line usage

### `buck` — a 12 V to 5 V, 3 A converter at 500 kHz

```bash
python -m smps_design buck --vin 12 --vout 5 --iout 3 --fsw 500e3 --ripple 0.3 --vout-ripple 0.05 --esr 0.01 --fc 20000 --out out/buck
```

Real output:

```text
smps-design buck
  vin            : 12 V
  vout           : 5 V
  iout           : 3 A
  fsw            : 500 kHz
  duty (D)       : 0.4167
  mode           : CCM
  inductor L     : 6.481 uH
  I_L ripple     : 900 mA (30.0 %)
  I_L average    : 3 A
  Cout           : 5.488 uF
  Vout ripple    : 50 mV (cap 41 mV, esr 9 mV)
  I peak switch  : 3.45 A
  I peak diode   : 3.45 A
  I rms switch   : 1.936 A
  I rms diode    : 2.291 A
  I rms inductor : 3.011 A
  I ccm boundary : 450 mA
  losses         :
    switch cond  : 75 mW
    inductor dcr : 90.67 mW
    diode cond   : 875 mW
    gate drive   : 25 mW
    coss         : 3.6 mW
    transition   : 180 mW
    total        : 1.249 W
  efficiency     : 92.31 %
  compensator    :
    crossover    : 20 kHz
    zero  fz     : 11.62 kHz
    pole  fp     : 34.42 kHz
    gain  k      : 63.4 k
    phase margin : 60.0 deg
  wrote          : out\buck\design.json
  wrote          : out\buck\inductor.csv
  wrote          : out\buck\ripple.csv
  wrote          : out\buck\inductor_current.svg
  wrote          : out\buck\output_ripple.svg
```

The generated `design.json`:

```json
{
  "topology": "buck",
  "vin": 12.0,
  "vout": 5.0,
  "iout": 3.0,
  "fsw": 500000.0,
  "ripple_ratio": 0.3,
  "vout_ripple": 0.05,
  "esr": 0.01,
  "turns_ratio": 1.0,
  "duty": 0.4166666666666667,
  "mode": "CCM",
  "inductor_current": 3.0,
  "inductor_ripple": 0.8999999999999999,
  "inductance": 6.481481481481483e-06,
  "output_capacitance": 5.48780487804878e-06,
  "capacitive_ripple": 0.041,
  "esr_ripple": 0.009,
  "output_ripple": 0.05,
  "peak_inductor_current": 3.45,
  "peak_switch_current": 3.45,
  "peak_diode_current": 3.45,
  "rms_switch_current": 1.9364916731037085,
  "rms_diode_current": 2.29128784747792,
  "rms_inductor_current": 3.0112289849827096,
  "rms_input_cap_current": 1.4790199457749038,
  "diode_average_current": 1.7499999999999998,
  "ccm_boundary_current": 0.44999999999999996
}
```

The first few lines of `inductor.csv` (`time_s,current_a`):

```text
time_s,current_a
0.0,2.55
3.125e-08,2.5837499999999998
6.25e-08,2.6174999999999997
```

The first few lines of `ripple.csv` (`time_s,voltage_v`):

```text
time_s,voltage_v
0.0,5.025
3.125e-08,5.0234375
```

`inductor_current.svg` and `output_ripple.svg` are self-contained SVG files
(a single `<polyline>` each) ready to open in a browser.

### `boost` — a 5 V to 12 V, 1 A converter at 400 kHz

```bash
python -m smps_design boost --vin 5 --vout 12 --iout 1 --fsw 400e3 --out out/boost
```

Real output:

```text
smps-design boost
  vin            : 5 V
  vout           : 12 V
  iout           : 1 A
  fsw            : 400 kHz
  duty (D)       : 0.5833
  mode           : CCM
  inductor L     : 10.13 uH
  I_L ripple     : 720 mA (30.0 %)
  I_L average    : 2.4 A
  Cout           : 12.15 uF
  Vout ripple    : 120 mV (cap 120 mV, esr 0 V)
  I peak switch  : 2.76 A
  I peak diode   : 2.76 A
  I rms switch   : 1.833 A
  I rms diode    : 1.549 A
  I rms inductor : 2.409 A
  I ccm boundary : 150 mA
  losses         :
    switch cond  : 67.2 mW
    inductor dcr : 58.03 mW
    diode cond   : 500 mW
    gate drive   : 20 mW
    coss         : 500 uW
    transition   : 48 mW
    total        : 693.7 mW
  efficiency     : 94.53 %
  wrote          : out\boost\design.json
  wrote          : out\boost\inductor.csv
  wrote          : out\boost\ripple.csv
  wrote          : out\boost\inductor_current.svg
  wrote          : out\boost\output_ripple.svg
```

The inverting buck-boost and the flyback share the same arguments. The flyback
also takes `--turns-ratio` (the ratio `Np/Ns`):

```bash
python -m smps_design buck-boost --vin 12 --vout 5 --iout 1 --fsw 200e3 --out out/bb
python -m smps_design flyback --vin 12 --vout 5 --iout 1 --fsw 200e3 --turns-ratio 2 --out out/flyback
```

Component parasitics can be overridden with `--rds-on`, `--dcr`, `--vf`,
`--qg`, `--vgs`, `--coss`, `--tr`, `--tf` and `--quiescent`. Passing `--fc`
also designs a type-II compensator for the output LC filter and reports the
achieved phase margin.

## Worked example

Take `Vin = 12 V`, `Vout = 5 V`, `Iout = 3 A`, `fsw = 500 kHz`, 30% inductor
ripple, a 50 mV output-ripple target and a 10 mΩ output-capacitor ESR.

- Duty cycle: `D = Vout / Vin = 5 / 12 = 0.4167`.
- Inductor current: `I_L = Iout = 3 A`, so the ripple is `dI = 0.30 * 3 = 0.9 A`.
- Inductor: `L = (Vin - Vout) * D / (fsw * dI) = 7 * 0.4167 / (500e3 * 0.9) = 6.48 uH`.
- ESR ripple: `dVesr = dI * ESR = 0.9 * 0.01 = 9 mV`; the rest of the budget is
  capacitive, `dVcap = 50 - 9 = 41 mV`, so
  `Cout = dI / (8 * fsw * dVcap) = 0.9 / (8 * 500e3 * 0.041) = 5.49 uF`.
- CCM/DCM boundary: `I_boundary = dI / 2 = 0.45 A`, so a 3 A load is CCM.
- Peak current: `I_peak = I_L + dI / 2 = 3.45 A`; RMS switch/diode currents are
  `3 * sqrt(5/12) = 1.936 A` and `3 * sqrt(7/12) = 2.291 A`.
- Efficiency: the conduction and switching losses sum to `1.249 W` against
  `Pout = 15 W`, giving `15 / 16.249 = 92.31%`.

## Library usage

```python
from smps_design.converter import Converter
from smps_design.losses import Components, analyse

c = Converter("buck", 12.0, 5.0, 3.0, 500e3, ripple_ratio=0.3)
print(c.duty)              # -> 0.4166666666666667
print(c.inductance)        # -> 6.481481481481483e-06
print(c.mode)              # -> CCM

report = analyse(c, Components())
print(report.efficiency)   # -> 0.9231181083463723
```

## Tests

The test suite covers the topology equations, the `Converter` design record
(including a full worked example checked line by line), loss and efficiency
accounting, the type-II compensator, the SVG plots, and the CLI. Run it with:

```bash
python -m unittest discover -s tests -t .
```

Expected result:

```text
Ran 150 tests in ...s

OK
```

On Windows PowerShell, `unittest` writes its progress to stderr, so the shell
may report a non-zero exit code even when the run ends with `OK`; trust the
`OK` line.

## License

MIT License. See [LICENSE](LICENSE).

Copyright (c) 2026 Emir Erdemir.

## Related repositories

- [signal-lab](https://github.com/emirerdemir1/signal-lab)
- [rlc-response](https://github.com/emirerdemir1/rlc-response)
- [filter-design](https://github.com/emirerdemir1/filter-design)
