"""Turning written values into their stored form, and the arithmetic on them."""

import datetime
import re
from decimal import Decimal

from django.utils.translation import gettext as _

from .models import FieldDefinition

T = FieldDefinition.Type
MAX_TEXT = 200

_WESTERN = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٫−–", "01234567890123456789.--")
_UNIT = re.compile(r"\s*(ml|مل|kg|كجم|%|٪|mmhg|°\s*c|bpm)$", re.IGNORECASE)
_THOUSANDS = re.compile(r"(?<=[0-9])[,٬](?=[0-9]{3}(?:[^0-9]|$))")


def western(text):
    return str(text).translate(_WESTERN).strip()


def normalise(field, text):
    """The stored form of a value. '' stays ''. ValueError explains why it cannot be used."""
    text = "" if text is None else str(text).strip()
    if not text:
        return ""
    if len(text) > MAX_TEXT:
        raise ValueError(_("This is too long."))
    if field.type == T.TEXT:
        return text
    if field.type == T.CHOICE:
        if text not in [choice[0] for choice in field.choices]:
            raise ValueError(_("Choose one of the listed values."))
        return text
    return {T.DATE: _date, T.TIME: _time, T.DURATION: _duration}.get(field.type, _number)(field, western(text))


def _date(field, text):
    match = re.fullmatch(r"([0-9]{4})[-/. ]+([0-9]{1,2})[-/. ]+([0-9]{1,2})", text)
    try:
        if match:
            return datetime.date(*map(int, match.groups())).isoformat()
        match = re.fullmatch(r"([0-9]{1,2})[-/. ]+([0-9]{1,2})[-/. ]+([0-9]{4})", text)  # day first, as in Oman
        if match:
            day, month, year = map(int, match.groups())
            return datetime.date(year, month, day).isoformat()
    except ValueError:
        pass
    raise ValueError(_("This is not a valid date."))


def _time(field, text):
    match = re.fullmatch(r"([0-9]{1,2})[:.]([0-9]{2})(?::[0-9]{2})?", text)
    if not match or int(match[1]) > 23 or int(match[2]) > 59:
        raise ValueError(_("Use a 24-hour time, such as 07:30."))
    return f"{int(match[1]):02d}:{match[2]}"


def _duration(field, text):
    match = re.fullmatch(r"([0-9]{1,2}):([0-5][0-9])", text)
    if match:
        return str(int(match[1]) * 60 + int(match[2]))
    if re.fullmatch(r"[0-9]{1,4}", text):
        return str(int(text))
    raise ValueError(_("Use hours and minutes, such as 1:30."))


def _number(field, text):
    text = _UNIT.sub("", _THOUSANDS.sub("", text)).strip()
    if not re.fullmatch(r"[+-]?[0-9]{1,6}(\.[0-9]{1,3})?", text):
        raise ValueError(_("This is not a number."))
    number = Decimal(text)
    if field.type != T.DECIMAL and number != number.to_integral_value():
        raise ValueError(_("Use a whole number."))
    if number < 0 and field.type != T.SIGNED:
        raise ValueError(_("This cannot be negative."))
    if number == 0:
        return "0"
    text = f"{number:f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def capd_ultrafiltration(exchanges):
    """Net fluid removed over a day, in mL: drain minus fill, or the written figure where one of
    them is missing. One exchange that cannot be worked out makes the whole day unknown, not too low.
    `exchanges` is a list of {key: value}."""
    total, counted = 0, False
    for values in exchanges:
        fill, drain, written = (values.get(k) for k in ("capd_fill_volume", "capd_drain_volume", "capd_uf"))
        if fill and drain:
            total += int(drain) - int(fill)
        elif written:
            total += int(written)
        elif fill or drain:
            return None
        else:
            continue
        counted = True
    return total if counted else None


def uf_mismatches(groups, fill_key, drain_key, uf_key):
    """Groups where the written ultrafiltration differs from drain minus fill: (number, worked out, written)."""
    found = []
    for number, values in groups.items():
        fill, drain, written = values.get(fill_key), values.get(drain_key), values.get(uf_key)
        if fill and drain and written and int(drain) - int(fill) != int(written):
            found.append((number, int(drain) - int(fill), int(written)))
    return found
