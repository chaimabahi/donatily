import os

from django.core.management.base import BaseCommand

from apps.accounts.models import User


class Command(BaseCommand):
    help = "Initialize only the platform administrator account (leaving all other tables empty)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--email",
            default=os.getenv("ADMIN_EMAIL", "admin@gmail.com"),
            help="Administrator email address (default: admin@gmail.com).",
        )
        parser.add_argument(
            "--password",
            default=os.getenv("ADMIN_PASSWORD", "adminadmin"),
            help="Administrator password (default: adminadmin).",
        )

    def handle(self, *args, **options):
        email = options["email"].strip().lower()
        password = options["password"]

        admin_user, created = User.objects.get_or_create(
            email=email,
            defaults={
                "first_name": "Admin",
                "last_name": "Donatily",
                "role": User.Role.ADMIN,
                "phone": "",
                "is_staff": True,
                "is_superuser": True,
                "is_verified": True,
                "is_active": True,
            },
        )
        admin_user.role = User.Role.ADMIN
        admin_user.is_staff = True
        admin_user.is_superuser = True
        admin_user.is_verified = True
        admin_user.is_active = True
        admin_user.set_password(password)
        admin_user.save()

        action = "Created" if created else "Updated"
        self.stdout.write(self.style.SUCCESS(f"{action} admin account: {email}"))
