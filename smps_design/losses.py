"""Loss accounting and efficiency for a designed converter.

Conduction losses use the RMS currents from :class:`smps_design.converter.Converter`:

* switch conduction ``P = I_rms_sw^2 * Rds_on``;
* inductor copper ``P = I_rms_L^2 * DCR``;
* diode conduction ``P = Vf * I_diode_avg``.

Switching losses use the gate charge, the switch output capacitance, and the
transition times:

* gate drive ``P = Qg * Vgs * fsw``;
* output capacitance ``P = 0.5 * Coss * Vin^2 * fsw``;
* crossover ``P = 0.5 * Vin * I_L * (tr + tf) * fsw``.

Efficiency is ``Pout / (Pout + P_loss)`` with ``Pout = Vout * Iout``.

Only the Python standard library (``dataclasses``) is used.
"""

from __future__ import annotations

from dataclasses import dataclass

__all__ = [
    "Components",
    "ConductionLosses",
    "SwitchingLosses",
    "LossBreakdown",
    "conduction_losses",
    "switching_losses",
    "analyse",
    "efficiency",
]


@dataclass(frozen=True)
class Components:
    """Parasitic and drive parameters of the power stage.

    Defaults are typical of a small integrated converter.
    """

    rds_on: float = 0.02
    dcr: float = 0.01
    vf: float = 0.5
    qg: float = 10e-9
    vgs: float = 5.0
    coss: float = 100e-12
    tr: float = 10e-9
    tf: float = 10e-9
    quiescent: float = 0.0


@dataclass(frozen=True)
class ConductionLosses:
    """Conduction loss breakdown (W)."""

    switch: float
    inductor: float
    diode: float
    total: float


@dataclass(frozen=True)
class SwitchingLosses:
    """Switching loss breakdown (W)."""

    gate: float
    coss: float
    transition: float
    total: float


@dataclass(frozen=True)
class LossBreakdown:
    """Full loss and efficiency report for a converter."""

    switch_conduction: float
    inductor_copper: float
    diode_conduction: float
    gate_drive: float
    coss: float
    transition: float
    quiescent: float
    total_loss: float
    output_power: float
    input_power: float
    efficiency: float


def conduction_losses(converter, components):
    """Return the :class:`ConductionLosses` for ``converter``.

    ``components`` may be a :class:`Components` or any object exposing
    ``rds_on``, ``dcr`` and ``vf``.
    """
    switch = converter.rms_switch_current ** 2 * components.rds_on
    inductor = converter.rms_inductor_current ** 2 * components.dcr
    diode = components.vf * converter.diode_average_current
    total = switch + inductor + diode
    return ConductionLosses(
        switch=switch, inductor=inductor, diode=diode, total=total
    )


def switching_losses(converter, components):
    """Return the :class:`SwitchingLosses` for ``converter``.

    ``components`` may be a :class:`Components` or any object exposing ``qg``,
    ``vgs``, ``coss``, ``tr`` and ``tf``.
    """
    gate = components.qg * components.vgs * converter.fsw
    coss = 0.5 * components.coss * converter.vin ** 2 * converter.fsw
    transition = (
        0.5
        * converter.vin
        * converter.inductor_current
        * (components.tr + components.tf)
        * converter.fsw
    )
    total = gate + coss + transition
    return SwitchingLosses(gate=gate, coss=coss, transition=transition, total=total)


def analyse(converter, components):
    """Return the complete :class:`LossBreakdown` for ``converter``."""
    conduction = conduction_losses(converter, components)
    switching = switching_losses(converter, components)
    quiescent = getattr(components, "quiescent", 0.0)
    total = conduction.total + switching.total + quiescent
    output_power = converter.vout * converter.iout
    input_power = output_power + total
    efficiency = output_power / input_power if input_power > 0.0 else 0.0
    return LossBreakdown(
        switch_conduction=conduction.switch,
        inductor_copper=conduction.inductor,
        diode_conduction=conduction.diode,
        gate_drive=switching.gate,
        coss=switching.coss,
        transition=switching.transition,
        quiescent=quiescent,
        total_loss=total,
        output_power=output_power,
        input_power=input_power,
        efficiency=efficiency,
    )


def efficiency(converter, components):
    """Return the conversion efficiency as a fraction in ``[0, 1]``."""
    return analyse(converter, components).efficiency
