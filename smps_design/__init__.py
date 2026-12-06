"""smps-design: switch-mode power-supply design from scratch.

A small, standard-library-only toolkit for buck, boost, buck-boost and flyback
converter design: duty cycle, inductor and output capacitor selection, current
stresses, loss and efficiency estimates, a type-II compensator, and SVG
waveform plots.

Author: Emir Erdemir
"""

from __future__ import annotations

from . import converter, feedback, losses, plot, topologies

__all__ = ["converter", "feedback", "losses", "plot", "topologies"]
__version__ = "0.1.0"
