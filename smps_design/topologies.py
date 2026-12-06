"""Core design equations and metadata for switch-mode power-supply topologies.

Each topology is described by a :class:`Topology` record holding a short
description and the formulas that turn a design point into component values and
current stresses.  The formulas are the standard first-order, ideal (lossless)
CCM relations; losses are handled separately in :mod:`smps_design.losses`.

Every topology function shares the same signature so that
:class:`smps_design.converter.Converter` can call any of them uniformly:

* ``duty(vin, vout, turns_ratio)``;
* ``inductor_current(vin, vout, iout, turns_ratio)`` -- average inductor (or
  magnetising) current;
* ``on_voltage(vin, vout, turns_ratio)`` -- voltage across the inductor during
  the on-time, used for the ripple-based inductor value;
* ``ccm_ratio(duty, turns_ratio)`` -- ``iout / inductor_current`` at the
  CCM/DCM boundary;
* ``output_capacitance(duty, iout, delta_i, delta_v_cap, fsw)``;
* ``esr_ripple(delta_i, iout, esr)``;
* ``peak_switch`` / ``peak_diode`` / ``rms_switch`` / ``rms_diode`` /
  ``rms_inductor`` / ``rms_input_cap`` / ``diode_average``.

The registry :data:`TOPOLOGIES` maps the short CLI names to these records.

Only the Python standard library (``math``, ``dataclasses``) is used.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable

__all__ = [
    "Topology",
    "TOPOLOGIES",
    "get_topology",
    "duty_buck",
    "duty_boost",
    "duty_buck_boost",
    "duty_flyback",
    "DEFAULT_TOPOLOGY",
]

#: Topology used when none is given.
DEFAULT_TOPOLOGY = "buck"


def duty_buck(vin, vout, turns_ratio=1.0):
    """Buck duty cycle ``D = Vout / Vin``."""
    return vout / vin


def duty_boost(vin, vout, turns_ratio=1.0):
    """Boost duty cycle ``D = 1 - Vin / Vout``."""
    return 1.0 - vin / vout


def duty_buck_boost(vin, vout, turns_ratio=1.0):
    """Buck-boost duty cycle ``D = Vout / (Vin + Vout)`` (magnitudes)."""
    return vout / (vin + vout)


def duty_flyback(vin, vout, turns_ratio=1.0):
    """Flyback duty cycle ``D = N*Vout / (N*Vout + Vin)`` with ``N = Np/Ns``."""
    return turns_ratio * vout / (turns_ratio * vout + vin)


def _buck_inductor_current(vin, vout, iout, turns_ratio=1.0):
    return iout


def _boost_inductor_current(vin, vout, iout, turns_ratio=1.0):
    return iout * vout / vin


def _buck_boost_inductor_current(vin, vout, iout, turns_ratio=1.0):
    return iout * vout / vin


def _flyback_inductor_current(vin, vout, iout, turns_ratio=1.0):
    duty = duty_flyback(vin, vout, turns_ratio)
    return iout * (1.0 / turns_ratio) / (1.0 - duty)


def _on_voltage_buck(vin, vout, turns_ratio=1.0):
    return vin - vout


def _on_voltage_vin(vin, vout, turns_ratio=1.0):
    return vin


def _ccm_ratio_buck(duty, turns_ratio=1.0):
    return 1.0


def _ccm_ratio_generic(duty, turns_ratio=1.0):
    return 1.0 - duty


def _ccm_ratio_flyback(duty, turns_ratio=1.0):
    return (1.0 - duty) / turns_ratio


def _cout_buck(duty, iout, delta_i, delta_v_cap, fsw):
    return delta_i / (8.0 * fsw * delta_v_cap)


def _cout_boost_like(duty, iout, delta_i, delta_v_cap, fsw):
    return iout * duty / (fsw * delta_v_cap)


def _esr_ripple_buck(delta_i, iout, esr):
    return delta_i * esr


def _esr_ripple_boost_like(delta_i, iout, esr):
    return iout * esr


def _peak_switch(inductor_current, delta_i, turns_ratio=1.0):
    return inductor_current + 0.5 * delta_i


def _peak_diode_generic(inductor_current, delta_i, turns_ratio=1.0):
    return inductor_current + 0.5 * delta_i


def _peak_diode_flyback(inductor_current, delta_i, turns_ratio=1.0):
    return (inductor_current + 0.5 * delta_i) / turns_ratio


def _rms_switch(inductor_current, duty, turns_ratio=1.0):
    return inductor_current * math.sqrt(duty)


def _rms_diode_generic(inductor_current, duty, turns_ratio=1.0):
    return inductor_current * math.sqrt(1.0 - duty)


def _rms_diode_flyback(inductor_current, duty, turns_ratio=1.0):
    return inductor_current * math.sqrt(1.0 - duty) / turns_ratio


def _rms_inductor(inductor_current, delta_i, turns_ratio=1.0):
    return math.sqrt(inductor_current ** 2 + delta_i ** 2 / 12.0)


def _rms_input_cap_pulsed(inductor_current, delta_i, duty):
    return inductor_current * math.sqrt(duty * (1.0 - duty))


def _rms_input_cap_continuous(inductor_current, delta_i, duty):
    return delta_i / math.sqrt(12.0)


def _diode_average_buck(iout, duty):
    return iout * (1.0 - duty)


def _diode_average_generic(iout, duty):
    return iout


@dataclass(frozen=True)
class Topology:
    """Metadata and design formulas for one converter topology.

    The callable fields all share the uniform signatures documented in the
    module docstring; the unused arguments of a given topology are simply
    ignored so the :class:`~smps_design.converter.Converter` can treat every
    topology identically.
    """

    name: str
    description: str
    isolated: bool
    inverting: bool
    duty: Callable
    inductor_current: Callable
    on_voltage: Callable
    ccm_ratio: Callable
    output_capacitance: Callable
    esr_ripple: Callable
    peak_switch: Callable
    peak_diode: Callable
    rms_switch: Callable
    rms_diode: Callable
    rms_inductor: Callable
    rms_input_cap: Callable
    diode_average: Callable


#: Registry of topologies keyed by the short CLI names.
TOPOLOGIES = {
    "buck": Topology(
        name="buck",
        description="Step-down converter; switch and diode chop the input.",
        isolated=False,
        inverting=False,
        duty=duty_buck,
        inductor_current=_buck_inductor_current,
        on_voltage=_on_voltage_buck,
        ccm_ratio=_ccm_ratio_buck,
        output_capacitance=_cout_buck,
        esr_ripple=_esr_ripple_buck,
        peak_switch=_peak_switch,
        peak_diode=_peak_diode_generic,
        rms_switch=_rms_switch,
        rms_diode=_rms_diode_generic,
        rms_inductor=_rms_inductor,
        rms_input_cap=_rms_input_cap_pulsed,
        diode_average=_diode_average_buck,
    ),
    "boost": Topology(
        name="boost",
        description="Step-up converter; inductor current feeds the switch.",
        isolated=False,
        inverting=False,
        duty=duty_boost,
        inductor_current=_boost_inductor_current,
        on_voltage=_on_voltage_vin,
        ccm_ratio=_ccm_ratio_generic,
        output_capacitance=_cout_boost_like,
        esr_ripple=_esr_ripple_boost_like,
        peak_switch=_peak_switch,
        peak_diode=_peak_diode_generic,
        rms_switch=_rms_switch,
        rms_diode=_rms_diode_generic,
        rms_inductor=_rms_inductor,
        rms_input_cap=_rms_input_cap_continuous,
        diode_average=_diode_average_generic,
    ),
    "buck-boost": Topology(
        name="buck-boost",
        description="Inverting converter; output magnitude may exceed the input.",
        isolated=False,
        inverting=True,
        duty=duty_buck_boost,
        inductor_current=_buck_boost_inductor_current,
        on_voltage=_on_voltage_vin,
        ccm_ratio=_ccm_ratio_generic,
        output_capacitance=_cout_boost_like,
        esr_ripple=_esr_ripple_boost_like,
        peak_switch=_peak_switch,
        peak_diode=_peak_diode_generic,
        rms_switch=_rms_switch,
        rms_diode=_rms_diode_generic,
        rms_inductor=_rms_inductor,
        rms_input_cap=_rms_input_cap_pulsed,
        diode_average=_diode_average_generic,
    ),
    "flyback": Topology(
        name="flyback",
        description="Isolated buck-boost; the energy is stored in a coupled inductor.",
        isolated=True,
        inverting=True,
        duty=duty_flyback,
        inductor_current=_flyback_inductor_current,
        on_voltage=_on_voltage_vin,
        ccm_ratio=_ccm_ratio_flyback,
        output_capacitance=_cout_boost_like,
        esr_ripple=_esr_ripple_boost_like,
        peak_switch=_peak_switch,
        peak_diode=_peak_diode_flyback,
        rms_switch=_rms_switch,
        rms_diode=_rms_diode_flyback,
        rms_inductor=_rms_inductor,
        rms_input_cap=_rms_input_cap_pulsed,
        diode_average=_diode_average_generic,
    ),
}


def get_topology(name):
    """Return the :class:`Topology` called ``name``.

    Raises :class:`ValueError` for an unknown name.
    """
    key = str(name).lower()
    try:
        return TOPOLOGIES[key]
    except KeyError:
        available = ", ".join(sorted(TOPOLOGIES))
        raise ValueError(
            "unknown topology %r (choose from: %s)" % (name, available)
        )
