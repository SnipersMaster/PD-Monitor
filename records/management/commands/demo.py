"""Made-up people and readings, for trying the platform out."""

import os
import random
import uuid
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import DoctorProfile, User
from care import services as care
from care.models import Patient
from records import services as records
from records.models import Submission

PASSWORD = os.environ.get("TRIAL_PASSWORD") or "try the platform"


class Command(BaseCommand):
    help = "Fill an empty local database with made-up accounts, which all share one password"

    def handle(self, **options):
        if not (settings.DEBUG or settings.TRIAL):
            raise CommandError("Only for local work and trials, because the accounts share a password.")
        if User.objects.exists():
            raise CommandError("The database already has accounts.")
        with transaction.atomic():
            self.fill()
        shown = "the one in TRIAL_PASSWORD" if settings.TRIAL else PASSWORD
        self.stdout.write("admin@example.com, doctor@example.com, new-doctor@example.com, patient1@example.com to "
                          f"patient3@example.com, caregiver@example.com. Password: {shown}")

    def user(self, name, role, contact, **fields):
        user = User(name=name, role=role, contact=contact, status="active", contact_verified_at=timezone.now(), **fields)
        user.set_password(PASSWORD)
        user.save()
        return user

    def fill(self):
        numbers, today = random.Random(1), timezone.localdate()
        self.user("Example Administrator", "admin", "admin@example.com")
        doctor = self.user("Dr Example", "doctor", "doctor@example.com")
        DoctorProfile.objects.create(
            user=doctor, legal_name="Dr Example One", registration_number="EX-1", specialty="Nephrology",
            organizations=["Example Hospital", "Example Clinic"], verification="verified",
            license_expires_on=today + timedelta(days=300))
        new = self.user("Dr Second", "doctor", "new-doctor@example.com")
        DoctorProfile.objects.create(user=new, legal_name="Dr Example Two", registration_number="EX-2",
                                     specialty="Nephrology", organizations=["Example Clinic"], verification="pending")
        carer = self.user("Example Caregiver", "caregiver", "caregiver@example.com")
        for number, (name, treatment) in enumerate(
            [("Example Patient One", "capd"), ("Example Patient Two", "apd"), ("مريض تجريبي", "capd")], start=1
        ):
            user = self.user(name, "patient", f"patient{number}@example.com", language="ar" if number == 3 else "en")
            patient = Patient.objects.create(user=user, name=name, birth_date=f"19{50 + number * 8}-03-14",
                                             treatment_type=treatment)
            self.join(patient, doctor, "Example Hospital")
            if number == 1:
                self.join(patient, carer)
            for back in range(24, 0, -1):
                if numbers.random() < 0.85:
                    self.send(patient, carer if number == 1 and back % 5 == 0 else user, treatment,
                              today - timedelta(days=back), numbers)
            for old in Submission.objects.filter(patient=patient, status="submitted").order_by("date")[:number * 5 + 5]:
                records.review(old, doctor)
        records.ask(Submission.objects.filter(status="submitted").order_by("-date").first(), doctor,
                    "The last drain looks low. Was the volume written down correctly?")
        records.add_note(patient, doctor, "Made-up note: check the weight next week.")
        records.add_plan(patient, doctor, treatment_type="capd", text="Four exchanges of 2000 mL a day.",
                         starts_on=today - timedelta(days=60))

    def join(self, patient, member, organization=""):
        link = care.use_invitation(member, care.invite(patient, member.role)[1], organization)
        care.decide(patient, link.pk, True)

    def send(self, patient, sender, treatment, day, numbers):
        submission, _created = records.start(sender, uuid.uuid4(), treatment, patient.pk)
        records.finish_photos(submission)
        values = [("body_weight", 0, f"{70 + numbers.uniform(-1.2, 1.2):.1f}"), ("bp_systolic", 0, numbers.randint(118, 148)),
                  ("bp_diastolic", 0, numbers.randint(70, 92))]
        if treatment == "capd":
            values.append(("capd_date", 0, day))
            for number, hour in enumerate(("07:00", "12:00", "17:00", "22:00"), start=1):
                values += [("capd_fill_time", number, hour), ("capd_fill_volume", number, 2000),
                           ("capd_drain_volume", number, 2000 + numbers.randrange(-60, 420, 10)),
                           ("capd_concentration", number, numbers.choice(["1.5", "2.5"]))]
        else:
            values += [("apd_date", 0, day), ("apd_start", 0, "22:15"), ("apd_end", 0, "06:40"), ("apd_cycles", 0, 5),
                       ("apd_uf_total", 0, numbers.randrange(-150, 1100, 10))]
        records.save_values(submission, [{"key": k, "number": n, "value": str(v)} for k, n, v in values], sender)
        records.confirm(submission, sender, warnings_seen=True)
        moment = timezone.make_aware(timezone.datetime.combine(day, timezone.datetime.min.time())) + timedelta(hours=23)
        Submission.objects.filter(pk=submission.pk).update(confirmed_at=moment, created_at=moment)
