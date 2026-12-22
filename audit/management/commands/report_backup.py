from django.core.management.base import BaseCommand

from audit.log import system_event


class Command(BaseCommand):
    help = "Called by the backup script, so that the console and the alerts know how it went."

    def add_arguments(self, parser):
        parser.add_argument("result", choices=["done", "failed"])
        parser.add_argument("message", nargs="?", default="")

    def handle(self, result, message, **options):
        if result == "done":
            system_event("backup_done", message or "Backup finished.")
        else:
            system_event("backup_failed", message or "Backup failed.", "error")
