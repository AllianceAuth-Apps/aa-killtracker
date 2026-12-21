"""Preload EVE data from ESI."""

import logging

from django.core.management import call_command
from django.core.management.base import BaseCommand

from killtracker import __title__
from killtracker.constants import EveCategoryId, EveGroupId

logger = logging.getLogger(__name__)


class Command(BaseCommand):  # noqa: D101
    help = "Preloads data required for this app from ESI"

    def handle(self, *args, **options):  # noqa: D102
        call_command(
            "eveuniverse_load_types",
            __title__,
            "--category_id",
            str(EveCategoryId.DEPLOYABLE.value),
            "--category_id",
            str(EveCategoryId.ENTITY.value),
            "--category_id",
            str(EveCategoryId.SHIP.value),
            "--category_id",
            str(EveCategoryId.STRUCTURE.value),
            "--category_id",
            str(EveCategoryId.FIGHTER.value),
            "--category_id_with_dogma",
            str(EveCategoryId.MODULE.value),
            "--group_id",
            str(EveGroupId.ORBITAL_INFRASTRUCTURE.value),
            "--group_id",
            str(EveGroupId.MINING_DRONE.value),
        )
