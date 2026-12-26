from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from audit.log import record
from records.models import Photo, RetentionPolicy, Submission
from records.services import discard, remove_files


class Command(BaseCommand):
    help = ("Delete what is older than its approved period. Shows what it would do unless --delete is given. "
            "Periods are empty until the responsible organization approves them, and then nothing is deleted.")

    def add_arguments(self, parser):
        parser.add_argument("--delete", action="store_true")

    def handle(self, delete, **options):
        days = dict(RetentionPolicy.objects.values_list("data", "days"))
        now = timezone.now()
        photos = Photo.objects.none()
        if days.get("photos"):
            photos = Photo.objects.filter(
                submission__confirmed_at__lt=now - timedelta(days=days["photos"]), deleted_at=None,
                submission__patient__legal_hold=False,
            )
        drafts = Submission.objects.none()
        if days.get("drafts"):
            drafts = Submission.objects.filter(
                status__in=Submission.DRAFT, created_at__lt=now - timedelta(days=days["drafts"]), patient__legal_hold=False
            )
        verb = "Deleting" if delete else "Would delete"
        self.stdout.write(f"{verb} {photos.count()} photos and {drafts.count()} unsent submissions.")
        if not delete:
            return
        for photo in photos.select_related("submission__patient").iterator():
            with transaction.atomic():
                remove_files([photo])
                Photo.objects.filter(pk=photo.pk).update(deleted_at=now)
                record("retention_delete", resource=photo, patient=photo.submission.patient)
        for submission in drafts:
            discard(submission)
