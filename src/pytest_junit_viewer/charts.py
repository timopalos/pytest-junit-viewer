"""Inline SVG charts. No external assets.

The drawing uses CSS classes so the page theme colors the series, the target,
the limit band, and out-of-limit points. Microsoft Edge on Windows 10 renders
this inline SVG. The HTML page draws the same kind of chart in the browser.
"""

from __future__ import annotations

from dataclasses import dataclass
import html
import math


@dataclass
class ChartPoint:
    label: str
    measured: float | None
    target: float | None
    minimum: float | None
    maximum: float | None


def svg_chart(points: list[ChartPoint], title: str = "Measured value") -> str:
    width = 800
    height = 280
    pad_l = 56
    pad_r = 16
    pad_t = 32
    pad_b = 48
    label = html.escape(title, quote=True)
    if not points or not any(point.measured is not None for point in points):
        return (
            f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{label}">'
            '<text class="chart-label" x="24" y="40">No measured values for this selection.</text>'
            "</svg>"
        )
    lo, hi = _domain(points)
    xs, y_of = _scales(len(points), lo, hi, width, height, pad_l, pad_r, pad_t, pad_b)
    parts = [
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{label}">',
        f"<title>{label}</title>",
    ]
    for tick in _ticks(lo, hi, 4):
        y = y_of(tick)
        parts.append(
            f'<line class="grid" x1="{pad_l}" y1="{_n(y)}" x2="{width - pad_r}" y2="{_n(y)}"/>'
        )
        parts.append(
            f'<text class="chart-label" x="{pad_l - 8}" y="{_n(y + 4)}" text-anchor="end">'
            f"{html.escape(format_number(tick))}</text>"
        )
    parts.append(_band(points, xs, y_of))
    parts.append(
        _reference(points, xs, y_of, "target", lambda point: point.target, pad_l, width - pad_r)
    )
    measured_values = [point.measured for point in points if point.measured is not None]
    if measured_values:
        mean = sum(measured_values) / len(measured_values)
        y = y_of(mean)
        parts.append(
            f'<line class="mean" x1="{pad_l}" y1="{_n(y)}" x2="{width - pad_r}" y2="{_n(y)}"/>'
        )
        parts.append(
            f'<text class="chart-label" x="{width - pad_r}" y="{_n(y - 6)}" text-anchor="end">'
            f"mean {html.escape(format_number(mean))}</text>"
        )
    parts.append(_polyline(points, xs, y_of, "series", lambda point: point.measured))
    for point, x in zip(points, xs):
        if point.measured is None:
            continue
        outside = _outside(point)
        css = "point outside" if outside else "point"
        y = y_of(point.measured)
        tip = html.escape(_tip(point), quote=True)
        parts.append(
            f'<circle class="{css}" cx="{_n(x)}" cy="{_n(y)}" r="5"><title>{tip}</title></circle>'
        )
    for point, x in zip(points, xs):
        text = html.escape(_short(point.label, 18))
        parts.append(
            f'<text class="chart-label" text-anchor="middle" x="{_n(x)}" y="{height - 18}">{text}</text>'
        )
    parts.append(_legend(pad_l))
    parts.append("</svg>")
    return "".join(parts)


def format_number(value: float) -> str:
    text = f"{value:.4f}".rstrip("0").rstrip(".")
    if text in ("", "-0"):
        return "0"
    return text


def _domain(points: list[ChartPoint]) -> tuple[float, float]:
    values: list[float] = []
    for point in points:
        for value in (point.measured, point.target, point.minimum, point.maximum):
            if value is not None:
                values.append(value)
    lo = min(values)
    hi = max(values)
    if lo == hi:
        lo -= 1
        hi += 1
    pad = (hi - lo) * 0.12
    return lo - pad, hi + pad


def _scales(count, lo, hi, width, height, pad_l, pad_r, pad_t, pad_b):
    inner_w = width - pad_l - pad_r
    inner_h = height - pad_t - pad_b

    def x_at(index: int) -> float:
        if count == 1:
            return pad_l + inner_w / 2
        return pad_l + inner_w * index / (count - 1)

    def y_at(value: float) -> float:
        return pad_t + (hi - value) / (hi - lo) * inner_h

    return [x_at(index) for index in range(count)], y_at


def _ticks(lo: float, hi: float, count: int) -> list[float]:
    span = hi - lo
    if span <= 0 or count < 2:
        return [lo, hi]
    step = _nice_step(span / (count - 1))
    start = math.ceil((lo + step * 1e-9) / step) * step
    places = max(0, math.ceil(-math.log10(step) - 1e-9))
    ticks = []
    value = start
    while value < hi - step * 1e-9 and len(ticks) < 8:
        ticks.append(round(value, places))
        value += step
    return ticks or [lo, hi]


def _nice_step(raw: float) -> float:
    magnitude = 10 ** math.floor(math.log10(raw))
    residual = raw / magnitude
    if residual <= 1:
        nice = 1
    elif residual <= 2:
        nice = 2
    elif residual <= 5:
        nice = 5
    else:
        nice = 10
    return nice * magnitude


def _band(points: list[ChartPoint], xs: list[float], y_of) -> str:
    chunks: list[str] = []
    segment: list[tuple[float, ChartPoint]] = []

    def flush() -> None:
        if len(segment) == 1:
            x, point = segment[0]
            if point.minimum is not None and point.maximum is not None:
                y_max = y_of(point.maximum)
                y_min = y_of(point.minimum)
                top = min(y_max, y_min)
                chunks.append(
                    f'<rect class="band" x="{_n(x - 16)}" y="{_n(top)}" '
                    f'width="32" height="{_n(abs(y_min - y_max))}"/>'
                )
            segment.clear()
            return
        if len(segment) < 2:
            segment.clear()
            return
        forward = " ".join(
            f"{_n(x)},{_n(y_of(point.maximum))}" for x, point in segment if point.maximum is not None
        )
        backward = " ".join(
            f"{_n(x)},{_n(y_of(point.minimum))}"
            for x, point in reversed(segment)
            if point.minimum is not None
        )
        chunks.append(f'<polygon class="band" points="{forward} {backward}"/>')
        segment.clear()

    for x, point in zip(xs, points):
        if point.minimum is None or point.maximum is None:
            flush()
            continue
        segment.append((x, point))
    flush()
    return "".join(chunks)


def _reference(points, xs, y_of, css: str, value_of, x0: float, x1: float) -> str:
    values = [value_of(point) for point in points if value_of(point) is not None]
    if not values:
        return ""
    if max(values) - min(values) <= 1e-9:
        y = y_of(values[0])
        return f'<line class="{css}" x1="{_n(x0)}" y1="{_n(y)}" x2="{_n(x1)}" y2="{_n(y)}"/>'
    return _polyline(points, xs, y_of, css, value_of)


def _polyline(points, xs, y_of, css: str, value_of) -> str:
    chunks: list[str] = []
    current: list[str] = []

    def flush() -> None:
        if len(current) >= 2:
            chunks.append(f'<polyline class="{css}" points="{" ".join(current)}"/>')
        current.clear()

    for x, point in zip(xs, points):
        value = value_of(point)
        if value is None:
            flush()
            continue
        current.append(f"{_n(x)},{_n(y_of(value))}")
    flush()
    return "".join(chunks)


def _outside(point: ChartPoint) -> bool:
    if point.measured is None:
        return False
    if point.minimum is not None and point.measured < point.minimum:
        return True
    if point.maximum is not None and point.measured > point.maximum:
        return True
    return False


def _tip(point: ChartPoint) -> str:
    bits = [point.label, f"measured {format_number(point.measured or 0)}"]
    if point.target is not None:
        bits.append(f"target {format_number(point.target)}")
    if point.minimum is not None:
        bits.append(f"min {format_number(point.minimum)}")
    if point.maximum is not None:
        bits.append(f"max {format_number(point.maximum)}")
    if _outside(point):
        bits.append("outside limits")
    return ", ".join(bits)


def _short(label: str, limit: int = 22) -> str:
    label = " ".join(label.split())
    if len(label) <= limit:
        return label
    return label[: limit - 1] + "…"


def _legend(x: float) -> str:
    y = 16
    items = (
        ("series", "Measured"),
        ("target", "Target"),
        ("band", "Limits"),
        ("mean", "Mean"),
    )
    parts = []
    cursor = x
    for css, name in items:
        if css == "band":
            parts.append(
                f'<rect class="band" x="{_n(cursor)}" y="{y - 6}" width="18" height="12"/>'
            )
        else:
            parts.append(
                f'<line class="{css}" x1="{_n(cursor)}" y1="{y}" x2="{_n(cursor + 18)}" y2="{y}"/>'
            )
        parts.append(
            f'<text class="chart-label" x="{_n(cursor + 22)}" y="{y + 4}">{html.escape(name)}</text>'
        )
        cursor += 22 + 8 * len(name)
    return "".join(parts)


def _n(value: float) -> str:
    return f"{value:.2f}"
