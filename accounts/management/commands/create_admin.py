import getpass

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from accounts import services
from accounts.contacts import clean_contact
from accounts.models import User
from config.errors import Problem


class Command(BaseCommand):
    help = "Create an administrator or operator. They set up two-step sign-in the first time they sign in."

    def add_arguments(self, parser):
        parser.add_argument("contact")
        parser.add_argument("name")
        parser.add_argument("--operator", action="store_true", help="system health only, no accounts")

    def handle(self, contact, name, operator, **options):
        contact = clean_contact(contact)
        if services.open_account(contact):
            raise CommandError("This contact already has an account.")
        password = getpass.getpass("Password: ")
        if password != getpass.getpass("Again: "):
            raise CommandError("The passwords differ.")
        try:
            services.check_new_password(password)
        except Problem as error:
            raise CommandError(str(error.detail))
        user = User(
            contact=contact, name=name, role=User.Role.OPERATOR if operator else User.Role.ADMIN,
            status=User.Status.ACTIVE, contact_verified_at=timezone.now(),
        )
        user.set_password(password)
        user.save()
        services.log_event(user, "created")
        self.stdout.write(f"Created {user.role} {contact}. Sign in at /console/.")
