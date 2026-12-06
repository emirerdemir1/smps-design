"""A :class:`Converter` design record tying the topology equations together.

The :class:`Converter` dataclass takes the operating point (``vin``, ``vout``,
``iout``, ``fsw``) plus the ripple targets, picks the matching
:class:`~smps_design.topologies.Topology`, and computes:

* the duty cycle ``D``;
* the inductor value ``L`` from the chosen inductor-current ripple;
* the output capacitor ``Cout`` from the output-voltage ripple (accounting for
  the capacitor ESR);
* the peak and RMS switch, diode and inductor currents;
* the CCM/DCM boundary current and the resulting conduction mode.

Only the Python standard library (``dataclasses``) is used.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .topologies import get_topology

__all__ = ["Converter", "boundary_current"]


@dataclass
class Converter:
    """A switch-mode converter design point and its first-order component values.

    Parameters
    ----------
    topology:
        One of ``"buck"``, ``"boost"``, ``"buck-boost"`` or ``"flyback"``.
    vin, vout, iout, fsw:
        Input voltage (V), output voltage magnitude (V), output current (A), and
        switching frequency (Hz).
    ripple_ratio:
        Inductor-current ripple ``delta_I / I_L`` (default ``0.3``, i.e. 30%).
    vout_ripple:
        Peak-to-peak output ripple target (V).  Defaults to 1% of ``vout``.
    esr:
        Output-capacitor ESR (ohm); included in the ripple budget.
    turns_ratio:
        ``Np / Ns`` for the flyback (ignored by the others).
    """

    topology: str
    vin: float
    vout: float
    iout: float
    fsw: float
    ripple_ratio: float = 0.3
    vout_ripple: float = None
    esr: float = 0.0
    turns_ratio: float = 1.0

    # --- derived values -----------------------------------------------------------------

    duty: float = field(init=False)
    inductor_current: float = field(init=False)
    inductor_ripple: float = field(init=False)
    inductance: float = field(init=False)
    output_capacitance: float = field(init=False)
    capacitive_ripple: float = field(init=False)
    esr_ripple: float = field(init=False)
    peak_inductor_current: float = field(init=False)
    peak_switch_current: float = field(init=False)
    peak_diode_current: float = field(init=False)
    rms_switch_current: float = field(init=False)
    rms_diode_current: float = field(init=False)
    rms_inductor_current: float = field(init=False)
    rms_input_cap_current: float = field(init=False)
    diode_average_current: float = field(init=False)
    ccm_boundary_current: float = field(init=False)
    continuous: bool = field(init=False)

    def __post_init__(self):
        self.topology = str(self.topology).lower()
        topology = get_topology(self.topology)
        self._validate_inputs()

        if self.vout_ripple is None:
            self.vout_ripple = 0.01 * self.vout
        if self.vout_ripple <= 0.0:
            raise ValueError("vout_ripple must be > 0")

        self.duty = topology.duty(self.vin, self.vout, self.turns_ratio)
        if not 0.0 < self.duty < 1.0:
            raise ValueError(
                "duty cycle %.4f is out of range for %s" % (self.duty, self.topology)
            )

        self.inductor_current = topology.inductor_current(
            self.vin, self.vout, self.iout, self.turns_ratio
        )
        self.inductor_ripple = self.ripple_ratio * self.inductor_current

        on_voltage = topology.on_voltage(self.vin, self.vout, self.turns_ratio)
        self.inductance = on_voltage * self.duty / (self.fsw * self.inductor_ripple)

        self.esr_ripple = topology.esr_ripple(self.inductor_ripple, self.iout, self.esr)
        self.capacitive_ripple = self.vout_ripple - self.esr_ripple
        if self.capacitive_ripple <= 0.0:
            raise ValueError(
                "ESR ripple %.4g V consumes the whole ripple budget %.4g V"
                % (self.esr_ripple, self.vout_ripple)
            )
        self.output_capacitance = topology.output_capacitance(
            self.duty,
            self.iout,
            self.inductor_ripple,
            self.capacitive_ripple,
            self.fsw,
        )

        self.peak_inductor_current = self.inductor_current + 0.5 * self.inductor_ripple
        self.peak_switch_current = topology.peak_switch(
            self.inductor_current, self.inductor_ripple, self.turns_ratio
        )
        self.peak_diode_current = topology.peak_diode(
            self.inductor_current, self.inductor_ripple, self.turns_ratio
        )
        self.rms_switch_current = topology.rms_switch(
            self.inductor_current, self.duty, self.turns_ratio
        )
        self.rms_diode_current = topology.rms_diode(
            self.inductor_current, self.duty, self.turns_ratio
        )
        self.rms_inductor_current = topology.rms_inductor(
            self.inductor_current, self.inductor_ripple, self.turns_ratio
        )
        self.rms_input_cap_current = topology.rms_input_cap(
            self.inductor_current, self.inductor_ripple, self.duty
        )
        self.diode_average_current = topology.diode_average(self.iout, self.duty)

        ccm_ratio = topology.ccm_ratio(self.duty, self.turns_ratio)
        self.ccm_boundary_current = 0.5 * self.inductor_ripple * ccm_ratio
        self.continuous = self.iout >= self.ccm_boundary_current

    def _validate_inputs(self):
        if self.vin <= 0.0:
            raise ValueError("vin must be > 0")
        if self.vout <= 0.0:
            raise ValueError("vout must be > 0")
        if self.iout <= 0.0:
            raise ValueError("iout must be > 0")
        if self.fsw <= 0.0:
            raise ValueError("fsw must be > 0")
        if not 0.0 < self.ripple_ratio < 2.0:
            raise ValueError("ripple_ratio must satisfy 0 < r < 2")
        if self.turns_ratio <= 0.0:
            raise ValueError("turns_ratio must be > 0")
        if self.topology == "buck" and self.vout >= self.vin:
            raise ValueError("buck requires vout < vin")
        if self.topology == "boost" and self.vout <= self.vin:
            raise ValueError("boost requires vout > vin")

    @property
    def mode(self):
        """Return ``"CCM"`` or ``"DCM"``."""
        return "CCM" if self.continuous else "DCM"

    @property
    def output_ripple(self):
        """Return the total peak-to-peak output ripple (V)."""
        return self.capacitive_ripple + self.esr_ripple

    @property
    def period(self):
        """Return the switching period in seconds."""
        return 1.0 / self.fsw

    def as_dict(self):
        """Return a JSON-friendly dictionary of every computed quantity."""
        return {
            "topology": self.topology,
            "vin": self.vin,
            "vout": self.vout,
            "iout": self.iout,
            "fsw": self.fsw,
            "ripple_ratio": self.ripple_ratio,
            "vout_ripple": self.vout_ripple,
            "esr": self.esr,
            "turns_ratio": self.turns_ratio,
            "duty": self.duty,
            "mode": self.mode,
            "inductor_current": self.inductor_current,
            "inductor_ripple": self.inductor_ripple,
            "inductance": self.inductance,
            "output_capacitance": self.output_capacitance,
            "capacitive_ripple": self.capacitive_ripple,
            "esr_ripple": self.esr_ripple,
            "output_ripple": self.output_ripple,
            "peak_inductor_current": self.peak_inductor_current,
            "peak_switch_current": self.peak_switch_current,
            "peak_diode_current": self.peak_diode_current,
            "rms_switch_current": self.rms_switch_current,
            "rms_diode_current": self.rms_diode_current,
            "rms_inductor_current": self.rms_inductor_current,
            "rms_input_cap_current": self.rms_input_cap_current,
            "diode_average_current": self.diode_average_current,
            "ccm_boundary_current": self.ccm_boundary_current,
        }


def boundary_current(vin, vout, fsw, inductance, topology="buck", turns_ratio=1.0):
    """Return the CCM/DCM boundary output current for a fixed ``inductance``.

    ``I_boundary = (delta_I / 2) * (iout / I_L)`` with
    ``delta_I = V_on * D / (fsw * L)``.  A load above the boundary is CCM; a
    load below it is DCM.
    """
    topo = get_topology(topology)
    duty = topo.duty(vin, vout, turns_ratio)
    delta_i = topo.on_voltage(vin, vout, turns_ratio) * duty / (fsw * inductance)
    return 0.5 * delta_i * topo.ccm_ratio(duty, turns_ratio)
