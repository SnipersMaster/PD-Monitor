"""What each kind of record contains, and the arithmetic on it.

Field keys match the proof of concept web page. No clinical ranges are applied
here: a clinician has not set any, so an unusual value is stored, not refused.
"""

import datetime
import re
from decimal import Decimal

DATE, TIME, NUMBER, SIGNED, TEXT, LOOK = "date", "time", "number", "signed", "text", "look"

FIELDS = {
    "capd": {"date": DATE},
    "apd": {
        "date": DATE,
        "start": TIME,
        "end": TIME,
        "cycles": NUMBER,
        "initial_drain": NUMBER,
        "uf_total": SIGNED,
        "alarms": TEXT,
    },
    "vitals": {
        "date": DATE,
        "time": TIME,
        "sys": NUMBER,
        "dia": NUMBER,
        "pulse": NUMBER,
        "weight": NUMBER,
        "temp": NUMBER,
    },
}

# Each CAPD exchange (bag change) in a day repeats these fields, under its own group number.
EXCHANGE_FIELDS = {
    "fill_time": TIME,
    "drain_time": TIME,
    "fill_volume": NUMBER,
    "drain_volume": NUMBER,
    "uf": SIGNED,
    "concentration": NUMBER,
    "look": LOOK,
}
MAX_EXCHANGES = 8

LOOKS = ("clear", "cloudy", "other")
MAX_TEXT = 200

_WESTERN = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٫−–", "01234567890123456789.--")
_UNIT = re.compile(r"\s*(ml|kg|%|٪|mmhg|°c)$", re.IGNORECASE)
_THOUSANDS = re.compile(r"(?<=[0-9])[,٬](?=[0-9]{3}(?:[^0-9]|$))")


def field_type(kind, group, key):
    """The type of a field, or None when this kind of record has no such field."""
    if group is None:
        return FIELDS[kind].get(key)
    return EXCHANGE_FIELDS.get(key) if kind == "capd" else None


def normalise(type_, text):
    """Return the value in its stored form. '' means empty; ValueError means unusable."""
    text = str(text).strip()
    if not text:
        return ""
    if type_ == TEXT:
        if len(text) > MAX_TEXT:
            raise ValueError(f"Use at most {MAX_TEXT} characters.")
        return text
    if type_ == LOOK:
        if text not in LOOKS:
            raise ValueError(f"Use one of: {', '.join(LOOKS)}.")
        return text

    text = text.translate(_WESTERN)
    if type_ == DATE:
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
            raise ValueError("Use the form YYYY-MM-DD.")
        return datetime.date.fromisoformat(text).isoformat()
    if type_ == TIME:
        match = re.fullmatch(r"([0-9]{1,2}):([0-9]{2})(?::[0-9]{2})?", text)
        if not match or int(match[1]) > 23 or int(match[2]) > 59:
            raise ValueError("Use a 24-hour time, HH:MM.")
        return f"{int(match[1]):02d}:{match[2]}"

    text = _UNIT.sub("", _THOUSANDS.sub("", text))
    if not re.fullmatch(r"[+-]?[0-9]{1,7}(\.[0-9]{1,4})?", text):
        raise ValueError("Use a number.")
    number = Decimal(text)
    if number < 0 and type_ != SIGNED:
        raise ValueError("This cannot be negative.")
    if number == 0:
        return "0"
    text = f"{number:f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def plain(number):
    """A number that JSON shows as 742 or 71.8, not as text."""
    return int(number) if number == int(number) else float(number)


def ultrafiltration(kind, values):
    """Total fluid removed in mL, or None when it cannot be worked out.

    `values` maps (group, key) to a stored value. For CAPD, drain minus fill is
    used where both are known, otherwise the written UF. One exchange that has
    data but no usable UF makes the total unknown rather than too low.
    """
    if kind == "apd":
        value = values.get((None, "uf_total"))
        return plain(Decimal(value)) if value else None
    if kind != "capd":
        return None
    total, counted = Decimal(0), False
    for group in sorted({g for g, _ in values if g is not None}):
        fill, drain, written = (values.get((group, k)) for k in ("fill_volume", "drain_volume", "uf"))
        if not (fill or drain or written):
            continue
        if fill and drain:
            total += Decimal(drain) - Decimal(fill)
        elif written:
            total += Decimal(written)
        else:
            return None
        counted = True
    return plain(total) if counted else None


def mismatches(values):
    """Exchanges whose written UF differs from drain minus fill."""
    found = []
    for group in sorted({g for g, _ in values if g is not None}):
        fill, drain, written = (values.get((group, k)) for k in ("fill_volume", "drain_volume", "uf"))
        if fill and drain and written and Decimal(drain) - Decimal(fill) != Decimal(written):
            calculated = Decimal(drain) - Decimal(fill)
            found.append({"group": group, "calculated": plain(calculated), "written": plain(Decimal(written))})
    return found


def outcome(type_, raw, value):
    """Compare what was read from the photo with what the patient sent.

    Returns 'unchanged', 'corrected', 'missed' (typed in, nothing was read) or None.
    """
    if raw is None:
        return "missed" if value else None
    try:
        read = normalise(type_, raw)
    except ValueError:
        read = None
    return "unchanged" if read == value else "corrected"
