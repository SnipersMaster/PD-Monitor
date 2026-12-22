"""Measures a profile against photos whose true values are known."""

import csv
from collections import defaultdict
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from reading.models import ExtractionProfile
from records.models import FieldDefinition
from records.values import normalise


class Command(BaseCommand):
    help = ("Read labelled photos with one profile and compare. LABELS is a CSV file with the columns photo, field, "
            "number and value: photo is a file name in FOLDER, field a key such as capd_fill_volume, number the "
            "exchange or cycle (0 for the main part), and value what the photo shows (empty when it cannot be read). "
            "Needs requirements-reader.txt. Nothing is stored.")

    def add_arguments(self, parser):
        parser.add_argument("labels", type=Path)
        parser.add_argument("folder", type=Path)
        parser.add_argument("--profile", type=int, required=True, help="number of the profile, from its console address")

    def handle(self, labels, folder, profile, **options):
        try:
            from reader.engine import read_picture
        except ImportError:
            raise CommandError("Install requirements-reader.txt first.")
        profile = ExtractionProfile.objects.filter(pk=profile).first()
        if profile is None:
            raise CommandError("There is no such profile.")
        fields = {f.key: f for f in FieldDefinition.objects.all()}
        truth = defaultdict(dict)
        with labels.open(encoding="utf-8-sig", newline="") as file:
            for row in csv.DictReader(file):
                if row["field"] not in fields:
                    raise CommandError(f"Unknown field: {row['field']}")
                truth[row["photo"]][row["field"], int(row["number"] or 0)] = row["value"].strip()

        counts = defaultdict(lambda: defaultdict(int))
        for photo, values in truth.items():
            result = read_picture((folder / photo).read_bytes(), profile.layout)
            found = {(f["key"], f["number"]): f for f in result["fields"]}
            for (key, number), expected in values.items():
                field, seen = fields[key], found.get((key, number))
                try:
                    value = normalise(field, seen["raw"]) if seen else ""
                except ValueError:
                    value = ""
                asked = not value or seen["confidence"] < profile.min_confidence
                right = value == normalise(field, expected)
                counts[key]["right" if right and not asked else "asked" if asked else "wrong"] += 1
        self.stdout.write(f"{profile.name}, version {profile.version}: {len(truth)} photos\n")
        self.stdout.write(f"{'field':28}{'right':>8}{'asked':>8}{'WRONG':>8}")
        for key, c in sorted(counts.items()):
            self.stdout.write(f"{key:28}{c['right']:8}{c['asked']:8}{c['wrong']:8}")
        wrong = sum(c["wrong"] for c in counts.values())
        everything = sum(sum(c.values()) for c in counts.values())
        self.stdout.write("\nright: read and shown as certain. asked: flagged or empty, so the patient is asked."
                          "\nWRONG: shown as certain but not what the photo shows. This is the dangerous column.")
        self.stdout.write(f"Wrong without a flag: {wrong} of {everything}.")
