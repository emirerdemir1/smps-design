"""A type-II loop compensator with pole/zero placement.

The compensator has one pole at the origin, one zero, and one high-frequency
pole::

    Gc(s) = k * (1 + s/wz) / ( s * (1 + s/wp) )

Given a target crossover frequency ``fc`` and a target phase margin, the zero and
pole are placed symmetrically around ``fc`` (so their phase boost peaks exactly
at ``fc``) and the gain constant ``k`` is chosen so that the loop gain is unity
at ``fc``.  The required boost is::

    boost = phase_margin - 90 - plant_phase(fc)

which is clamped to a physically achievable range.  The plant is any callable
``f -> complex`` giving its frequency response.

Only the Python standard library (``math``, ``dataclasses``) is used.
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass

__all__ = [
    "TypeII",
    "design_type_ii",
    "design_from_plant",
    "loop_response",
    "find_crossover",
    "phase_margin_deg",
]

#: Largest phase boost a single type-II stage can usefully provide (degrees).
MAX_BOOST_DEG = 88.0


@dataclass(frozen=True)
class TypeII:
    """A type-II compensator: gain constant ``k``, zero ``fz``, pole ``fp`` (Hz)."""

    k: float
    fz: float
    fp: float

    def response(self, f):
        """Return the complex frequency response ``Gc(j2*pi*f)``."""
        s = 2j * math.pi * f
        return self.k * (1.0 + s / (2.0 * math.pi * self.fz)) / (
            s * (1.0 + s / (2.0 * math.pi * self.fp))
        )

    def gain(self, f):
        """Return ``|Gc(j2*pi*f)|``."""
        return abs(self.response(f))

    def gain_db(self, f):
        """Return ``20*log10(|Gc|)``, floored at -300 dB."""
        value = self.gain(f)
        if value <= 0.0:
            return -300.0
        return max(20.0 * math.log10(value), -300.0)

    def phase_deg(self, f):
        """Return ``arg(Gc(j2*pi*f))`` in degrees."""
        return math.degrees(cmath.phase(self.response(f)))


def design_type_ii(fc, phase_margin_deg, plant_gain, plant_phase_deg):
    """Design a type-II compensator for a target crossover and phase margin.

    Parameters
    ----------
    fc:
        Target crossover frequency (Hz).
    phase_margin_deg:
        Target phase margin (degrees).
    plant_gain:
        ``|Gp(fc)|`` (linear) of the uncompensated plant.
    plant_phase_deg:
        ``arg(Gp(fc))`` (degrees, typically negative) of the uncompensated plant.

    Returns a :class:`TypeII`.
    """
    if fc <= 0.0:
        raise ValueError("fc must be > 0")
    if plant_gain <= 0.0:
        raise ValueError("plant_gain must be > 0")

    boost = phase_margin_deg - 90.0 - plant_phase_deg
    boost = max(0.0, min(boost, MAX_BOOST_DEG))
    theta = math.radians(boost)
    sine = math.sin(theta)

    fz = fc * math.sqrt((1.0 - sine) / (1.0 + sine))
    fp = fc * math.sqrt((1.0 + sine) / (1.0 - sine))

    omega_c = 2.0 * math.pi * fc
    numerator = omega_c * math.sqrt(1.0 + (fc / fp) ** 2)
    denominator = math.sqrt(1.0 + (fc / fz) ** 2)
    k = (1.0 / plant_gain) * numerator / denominator
    return TypeII(k=k, fz=fz, fp=fp)


def design_from_plant(plant, fc, phase_margin_deg):
    """Design a type-II compensator from a plant callable and target specs.

    ``plant`` is a callable ``f -> complex``.  Its gain and phase at ``fc`` seed
    :func:`design_type_ii`.
    """
    value = plant(fc)
    return design_type_ii(fc, phase_margin_deg, abs(value), math.degrees(cmath.phase(value)))


def loop_response(plant, compensator, f):
    """Return the loop gain ``Gp(f) * Gc(f)`` for a plant and compensator."""
    return plant(f) * compensator.response(f)


def _frequency_scan(plant, compensator, fmin, fmax, points):
    for index in range(points + 1):
        ratio = index / points
        frequency = fmin * (fmax / fmin) ** ratio
        yield frequency, loop_response(plant, compensator, frequency)


def find_crossover(plant, compensator, fmin=1.0, fmax=1e7, points=2000):
    """Return the frequency where the loop gain magnitude crosses unity.

    The magnitude response is scanned logarithmically and the crossing is
    refined by linear interpolation.  ``None`` is returned if it never crosses.
    """
    previous = None
    for frequency, value in _frequency_scan(plant, compensator, fmin, fmax, points):
        magnitude = abs(value)
        if previous is not None:
            prev_frequency, prev_magnitude = previous
            if (prev_magnitude - 1.0) * (magnitude - 1.0) <= 0.0 and prev_magnitude != magnitude:
                fraction = (1.0 - prev_magnitude) / (magnitude - prev_magnitude)
                return prev_frequency + fraction * (frequency - prev_frequency)
        previous = (frequency, magnitude)
    return None


def phase_margin_deg(plant, compensator, fmin=1.0, fmax=1e7, points=2000):
    """Return the achieved phase margin in degrees.

    The crossover is located with :func:`find_crossover`; ``None`` is returned if
    there is no crossing.
    """
    frequency = find_crossover(plant, compensator, fmin, fmax, points)
    if frequency is None:
        return None
    loop = loop_response(plant, compensator, frequency)
    return 180.0 + math.degrees(cmath.phase(loop))
