"""Finds the fields on a photo, given the text lines the engine read and where they stand.

A layout (ExtractionProfile.layout) is a JSON object with any of these parts:

  "labels":   {field: [label, ...]}      the value stands right of the label, or under it
  "patterns": {field: [regex, ...]}      searched in every line; the first group is the value
  "largest":  field                      the tallest number on the picture, as on a scale
  "table":    {"row": [label, ...], "columns": {field: [label, ...]}}
                                         one numbered group per line under the header
  "words":    {field: {value: [word, ...]}}   turns written words into a fixed choice

It never works a value out and never fills one in. A table cell that is empty in a line that is
otherwise filled comes back as "" so that the person is asked about it.
"""

import math
import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from statistics import median

WESTERN = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٫", "01234567890123456789.")
NUMBER = re.compile(r"[+-]?[0-9][0-9.,]*")


@dataclass
class Line:
    text: str
    confidence: float
    x: float  # centre, after straightening
    y: float
    left: float
    right: float
    height: float


def straighten(lines):
    """Turn the picture level, judging by the slope of the longer lines."""
    slopes = []
    for line in lines:
        (x0, y0), (x1, y1) = line["box"][0], line["box"][1]
        if x1 - x0 > 60:
            slopes.append(math.atan2(y1 - y0, x1 - x0))
    turn = -median(slopes) if slopes else 0
    cos, sin = math.cos(turn), math.sin(turn)
    out = []
    for line in lines:
        points = [(x * cos - y * sin, x * sin + y * cos) for x, y in line["box"]]
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        out.append(Line(line["text"].translate(WESTERN).strip(), line["confidence"], sum(xs) / 4, sum(ys) / 4,
                        min(xs), max(xs), (ys[3] + ys[2] - ys[0] - ys[1]) / 2))
    return out


def plain(text):
    return re.sub(r"[^\w]+", " ", text.lower()).strip()


def likeness(text, labels):
    return max((SequenceMatcher(None, plain(text), plain(label)).ratio() for label in labels), default=0.0)


def find_label(lines, labels, least=0.8):
    best = max(lines, key=lambda line: likeness(line.text, labels), default=None)
    return best if best and likeness(best.text, labels) >= least else None


def read_labels(lines, wanted):
    all_labels = [label for labels in wanted.values() for label in labels]
    values = [line for line in lines if likeness(line.text, all_labels) < 0.8]
    for field, labels in wanted.items():
        label = find_label(lines, labels)
        if label is None:
            continue
        beside = [v for v in values if v.left > label.x and abs(v.y - label.y) < max(v.height, label.height) * 0.75]
        under = [v for v in values if 0 < v.y - label.y < label.height * 3 and v.left < label.right and v.right > label.left]
        # On a line of its own the nearest height wins; units printed under a label are not values.
        choice = min(beside, key=lambda v: (abs(v.y - label.y), v.left), default=None) or min(
            (v for v in under if NUMBER.search(v.text)), key=lambda v: v.y, default=None
        )
        yield field, 0, choice.text if choice else "", choice.confidence if choice else 0.0


def read_patterns(lines, wanted):
    for field, patterns in wanted.items():
        for pattern in patterns:
            found = [(line, m) for line in lines if (m := re.search(pattern, line.text, re.IGNORECASE))]
            if found:
                line, match = found[0]
                yield field, 0, match[1], line.confidence
                break


def read_largest(lines, field):
    numbers = [line for line in lines if NUMBER.search(line.text)]
    if numbers:
        line = max(numbers, key=lambda n: n.height)
        yield field, 0, NUMBER.search(line.text)[0], line.confidence


def read_table(lines, table):
    heads = {field: head for field, labels in table["columns"].items() if (head := find_label(lines, labels))}
    if len(heads) < 2:
        return
    row_head = find_label(lines, table["row"]) if table.get("row") else None
    centres = {field: head.x for field, head in heads.items()}
    if row_head:
        centres[None] = row_head.x
    order = sorted(centres.values())
    reach = min(b - a for a, b in zip(order, order[1:])) * 0.6
    header_end = max(head.y for head in heads.values()) + median(head.height for head in heads.values()) * 1.6

    cells = []
    for line in lines:
        if line.y <= header_end:
            continue
        field, distance = min(((f, abs(line.x - x)) for f, x in centres.items()), key=lambda pair: pair[1])
        if distance <= reach:
            cells.append((field, line))
    marks = sorted((line for field, line in cells if field is None), key=lambda line: line.y)
    if len(marks) < 2:  # no printed line numbers: group the cells by height
        marks = []
        for line in sorted((line for _field, line in cells), key=lambda line: line.y):
            if not marks or line.y - marks[-1].y > line.height * 0.8:
                marks.append(line)
    rows = [{} for _mark in marks]
    for field, line in cells:
        if field is not None:
            nearest = min(range(len(marks)), key=lambda i: abs(marks[i].y - line.y))
            kept = rows[nearest].get(field)
            if kept is None or line.confidence > kept.confidence:
                rows[nearest][field] = line
    # One stray mark in an empty line is not an exchange.
    filled = [row for row in rows if len(row) >= 2]
    used = {field for row in filled for field in row}
    for number, row in enumerate(filled, 1):
        for field in heads:
            if field in used:
                cell = row.get(field)
                yield field, number, cell.text if cell else "", cell.confidence if cell else 0.0


def extract(lines, layout):
    """lines: [{"text", "confidence", "box": four corners}]. Returns [{"key", "number", "raw", "confidence"}]."""
    level = straighten(lines)
    found = {}
    parts = [
        read_patterns(level, layout.get("patterns", {})),
        read_labels(level, layout.get("labels", {})),
        read_largest(level, layout["largest"]) if "largest" in layout else (),
        read_table(level, layout["table"]) if "table" in layout else (),
    ]
    for part in parts:
        for field, number, raw, confidence in part:
            words = layout.get("words", {}).get(field)
            if words and raw:
                match = max(words, key=lambda value: likeness(raw, words[value]))
                raw = match if likeness(raw, words[match]) >= 0.75 else ""
            if (field, number) not in found or (raw and not found[field, number][0]):
                found[field, number] = raw[:200], round(float(confidence), 3)
    return [{"key": k, "number": n, "raw": raw, "confidence": c} for (k, n), (raw, c) in found.items()]
