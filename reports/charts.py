"""Small charts drawn as SVG on the server. One measure per chart, so none needs a second axis or a legend."""

from datetime import datetime
from math import floor, log10

from django.utils import timezone
from django.utils.formats import date_format
from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe
from django.utils.translation import gettext as _

WIDTH, HEIGHT = 720, 220
LEFT, RIGHT, TOP, BOTTOM = 52, 12, 12, 28


def nice_step(span, count=4):
    raw = span / count or 1
    size = 10 ** floor(log10(raw))
    return next(size * m for m in (1, 2, 2.5, 5, 10) if size * m >= raw)


def scale(values, zero):
    low, high = min(values), max(values)
    if zero:
        low, high = min(low, 0), max(high, 0)
    if low == high:
        low, high = low - 1, high + 1
    step = nice_step(high - low)
    first = floor(low / step) * step
    ticks = [first]
    while ticks[-1] < high:
        ticks.append(round(ticks[-1] + step, 6))
    return ticks


def as_time(moment):
    if isinstance(moment, datetime):
        return timezone.localtime(moment).replace(tzinfo=None)
    return datetime.combine(moment, datetime.min.time())


def text(value):
    return f"{value:g}"


def chart(points, kind, label, unit):
    """`points`: [(when, low, high)]. `kind`: "bars" from zero, "line", or "ranges" from low to high."""
    if not points:
        return ""
    times = [as_time(p[0]) for p in points]
    first, last = min(times), max(times)
    span = (last - first).total_seconds() or 1
    inner = WIDTH - LEFT - RIGHT - 24
    ticks = scale([v for p in points for v in p[1:] if v is not None], zero=kind == "bars")
    low, high = ticks[0], ticks[-1]

    def x(moment):
        share = (moment - first).total_seconds() / span if first != last else 0.5
        return round(LEFT + 12 + share * inner, 1)

    def y(value):
        return round(TOP + (high - value) / (high - low) * (HEIGHT - TOP - BOTTOM), 1)

    grid = format_html_join("", '<line x1="{}" x2="{}" y1="{}" y2="{}" class="{}"/><text x="{}" y="{}" class="y">{}</text>', (
        (LEFT, WIDTH - RIGHT, y(t), y(t), "axis" if t == 0 else "grid", LEFT - 6, y(t) + 4, text(t)) for t in ticks))
    shown = sorted({times[round(i * (len(times) - 1) / 4)] for i in range(5)})
    labels, edge = [], -100
    for moment in shown:
        if x(moment) - edge > 90:
            edge = x(moment)
            labels.append((min(max(edge, LEFT + 20), WIDTH - RIGHT - 24), HEIGHT - 8, date_format(moment, "j M")))
    days = format_html_join("", '<text x="{}" y="{}" class="x">{}</text>', labels)

    width = max(3, min(24, inner / max(len(points), 1) * 0.6))
    marks, hits, path = [], [], []
    for (when, value, top), moment in zip(points, times):
        at = x(moment)
        if kind == "bars":
            marks.append(bar(at, width, y(0), y(value)))
        elif kind == "ranges":
            marks.append(format_html('<line x1="{0}" x2="{0}" y1="{1}" y2="{2}" class="range"/>'
                                     '<circle cx="{0}" cy="{1}" r="4"/><circle cx="{0}" cy="{2}" r="4" class="open"/>',
                                     at, y(top), y(value)))
        else:
            path.append(f"{at},{y(value)}")
            marks.append(format_html('<circle cx="{}" cy="{}" r="4"/>', at, y(value)))
        said = f"{text(top)}/{text(value)}" if kind == "ranges" else text(value)
        day = date_format(moment, "j M Y H:i" if isinstance(when, datetime) else "j M Y")
        hits.append(format_html('<rect x="{}" y="{}" width="{}" height="{}" class="hit" tabindex="0" data-tip="{}">'
                                "<title>{}</title></rect>", at - max(width, 16) / 2, TOP, max(width, 16),
                                HEIGHT - TOP - BOTTOM, f"{day}: {said} {unit}", f"{day}: {said} {unit}"))
    line = format_html('<polyline points="{}" class="line"/>', " ".join(path)) if path else ""
    return format_html('<svg viewBox="0 0 {} {}" class="chart" role="group" aria-label="{}" direction="ltr">{}{}{}{}{}</svg>',
                       WIDTH, HEIGHT, label, grid, days, line, mark_safe("".join(marks)), mark_safe("".join(hits)))


def bar(x, width, base, end):
    """Rounded only at the end that carries the value."""
    if base == end:
        end = base - 2  # a measured zero is not the same as a missing day
    left, right, r = round(x - width / 2, 1), round(x + width / 2, 1), min(4, width / 2, abs(base - end))
    inward = r if end < base else -r
    return format_html('<path d="M{0},{2}V{4}Q{0},{3} {5},{3}H{6}Q{1},{3} {1},{4}V{2}Z"/>',
                       left, right, base, end, end + inward, left + r, right - r)


def trend_charts(found):
    out = []
    for key, title, unit, kind, hint, points in (
        ("ultrafiltration", _("Fluid removed each day"), "mL", "bars", "",
         [(p["date"], p["ml"], None) for p in found["ultrafiltration"]]),
        ("blood_pressure", _("Blood pressure"), "mmHg", "ranges",
         _("Filled dot: upper value. Open dot: lower value."),
         [(p["at"], p["diastolic"], p["systolic"]) for p in found["blood_pressure"]]),
        ("weight", _("Weight"), "kg", "line", "", [(p["at"], p["value"], None) for p in found["weight"]]),
        ("temperature", _("Temperature"), "°C", "line", "", [(p["at"], p["value"], None) for p in found["temperature"]]),
    ):
        rows = [(p[0], f"{text(p[2])}/{text(p[1])}" if p[2] is not None else text(p[1])) for p in reversed(points)]
        out.append({"key": key, "title": title, "unit": unit, "hint": hint, "svg": chart(points, kind, title, unit), "rows": rows})
    return out
