"""Dependency-free SVG plots of the inductor current and the output ripple.

The module builds a time-domain series (a list of ``(t, value)`` pairs) and
renders it as a self-contained SVG ``<polyline>`` with axes and labels.  Two
ready-made plots are provided:

* :func:`inductor_current_svg` -- the triangular inductor current over a couple
  of switching cycles, with the ramp slopes taken from the converter;
* :func:`output_ripple_svg` -- the output-voltage ripple sketch (period
  ``1/fsw``, peak-to-peak amplitude :attr:`Converter.output_ripple`).

Only the Python standard library is used.
"""

from __future__ import annotations

from .topologies import get_topology

__all__ = [
    "inductor_current_series",
    "output_ripple_series",
    "svg_line_plot",
    "inductor_current_svg",
    "output_ripple_svg",
]


def inductor_current_series(converter, cycles=2, points_per_cycle=64):
    """Return the inductor-current waveform as ``[(t, i), ...]``.

    The on-time slope is ``V_on / L``; the off-time slope is derived from
    volt-second balance so that a full cycle returns to its starting value.
    """
    if cycles < 1:
        raise ValueError("cycles must be >= 1")
    if points_per_cycle < 4:
        raise ValueError("points_per_cycle must be >= 4")

    on_voltage = _on_voltage(converter)
    on_slope = on_voltage / converter.inductance
    off_voltage = on_voltage * converter.duty / (1.0 - converter.duty)
    off_slope = -off_voltage / converter.inductance

    period = converter.period
    dt = period / points_per_cycle
    current = converter.inductor_current - 0.5 * converter.inductor_ripple
    series = [(0.0, current)]
    total = cycles * points_per_cycle
    for step in range(total):
        phase = (step % points_per_cycle) / points_per_cycle
        slope = on_slope if phase < converter.duty else off_slope
        current += slope * dt
        series.append(((step + 1) * dt, current))
    return series


def _on_voltage(converter):
    """Return the voltage across the inductor during the on-time (V)."""
    return get_topology(converter.topology).on_voltage(
        converter.vin, converter.vout, converter.turns_ratio
    )


def output_ripple_series(converter, cycles=2, points_per_cycle=64):
    """Return the output-ripple waveform as ``[(t, v), ...]``.

    The ripple is drawn as a triangle whose peak-to-peak amplitude is
    :attr:`Converter.output_ripple`, centred on ``Vout``.
    """
    if cycles < 1:
        raise ValueError("cycles must be >= 1")
    if points_per_cycle < 4:
        raise ValueError("points_per_cycle must be >= 4")

    period = converter.period
    dt = period / points_per_cycle
    amplitude = converter.output_ripple
    series = []
    total = cycles * points_per_cycle
    for step in range(total + 1):
        phase = (step % points_per_cycle) / points_per_cycle
        triangle = 4.0 * abs(phase - 0.5) - 1.0
        series.append((step * dt, converter.vout + 0.5 * amplitude * triangle))
    return series


def _nice_bounds(low, high):
    if math_isclose(low, high):
        low -= 1.0
        high += 1.0
    pad = 0.08 * (high - low)
    return low - pad, high + pad


def math_isclose(a, b, rel_tol=1e-12):
    """Return ``True`` if ``a`` and ``b`` are within ``rel_tol`` of each other."""
    return abs(a - b) <= rel_tol * max(1.0, abs(a), abs(b))


def svg_line_plot(series, title, ylabel, width=640, height=360, xlabel="time"):
    """Render ``series`` (``[(x, y), ...]``) as an SVG line plot and return it."""
    if not series:
        raise ValueError("series must not be empty")

    margin_left = 70
    margin_right = 20
    margin_top = 40
    margin_bottom = 50
    plot_w = width - margin_left - margin_right
    plot_h = height - margin_top - margin_bottom

    xs = [point[0] for point in series]
    ys = [point[1] for point in series]
    x_min, x_max = min(xs), max(xs)
    y_min, y_max = _nice_bounds(min(ys), max(ys))
    if math_isclose(x_min, x_max):
        x_max = x_min + 1.0

    def px(x):
        return margin_left + plot_w * (x - x_min) / (x_max - x_min)

    def py(y):
        return margin_top + plot_h * (y_max - y) / (y_max - y_min)

    points = " ".join("%.3f,%.3f" % (px(x), py(y)) for x, y in series)

    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
        'viewBox="0 0 %d %d">' % (width, height, width, height),
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<text x="%d" y="24" font-family="monospace" font-size="16" '
        'fill="#111111">%s</text>' % (margin_left, _escape(title)),
        '<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="#888888" stroke-width="1"/>'
        % (margin_left, margin_top, margin_left, margin_top + plot_h),
        '<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="#888888" stroke-width="1"/>'
        % (
            margin_left,
            margin_top + plot_h,
            margin_left + plot_w,
            margin_top + plot_h,
        ),
        '<polyline points="%s" fill="none" stroke="#1565c0" stroke-width="2"/>'
        % points,
        '<text x="%d" y="%d" font-family="monospace" font-size="12" '
        'fill="#333333">%s = %.4g</text>'
        % (margin_left, height - 14, _escape(xlabel), x_max),
        '<text x="%d" y="%d" font-family="monospace" font-size="12" '
        'fill="#333333">%s: %.4g .. %.4g</text>'
        % (margin_left + 160, height - 14, _escape(ylabel), y_min, y_max),
        "</svg>",
    ]
    return "\n".join(parts)


def _escape(text):
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def inductor_current_svg(converter, cycles=2, points_per_cycle=64, width=640, height=360):
    """Return an SVG plot of the inductor current for ``converter``."""
    series = inductor_current_series(converter, cycles, points_per_cycle)
    return svg_line_plot(
        series, "inductor current (%s)" % converter.topology, "I_L (A)", width, height
    )


def output_ripple_svg(converter, cycles=2, points_per_cycle=64, width=640, height=360):
    """Return an SVG plot of the output ripple for ``converter``."""
    series = output_ripple_series(converter, cycles, points_per_cycle)
    return svg_line_plot(
        series, "output ripple (%s)" % converter.topology, "Vout (V)", width, height
    )
