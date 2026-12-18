from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand
from django.db import transaction


class Command(BaseCommand):
    help = "Create the Moderators group and grant its standard moderation permissions."

    @transaction.atomic
    def handle(self, *args, **options):
        group, _ = Group.objects.get_or_create(name="Moderators")
        permissions = {
            "accounts": ["view_user"],
            "publications": ["view_work", "view_workversion"],
            "reviews": ["view_review"],
            "translations": ["view_translation"],
            "moderation": [
                "view_report", "view_moderationaction", "hide_work", "hide_review",
                "block_user", "review_report",
            ],
        }
        for label, codenames in permissions.items():
            group.permissions.add(*Permission.objects.filter(
                content_type__app_label=label, codename__in=codenames,
            ))
        self.stdout.write(self.style.SUCCESS("Moderators group permissions configured."))
