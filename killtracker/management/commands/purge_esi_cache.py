"""Purge the django-esi cache."""

import logging
import sys

from django.core.cache import cache
from django.core.management.base import BaseCommand

logger = logging.getLogger(__name__)


class Command(BaseCommand):  # noqa: D101
    help = "Deletes all cache keys from django-esi."

    def handle(self, *args, **options):  # noqa: D102
        answer = input(
            "Are you sure you want to purge all cache keys from django-esi (y/N)?"
        )
        if answer.lower() != "y":
            self.stdout.write("Aborted by user request.")
            sys.exit(1)

        self.stdout.write("Deleting cache keys...")
        total = cache.delete_pattern("esi_*", itersize=100_000)
        self.stdout.write(f"Deleted {total} keys")
