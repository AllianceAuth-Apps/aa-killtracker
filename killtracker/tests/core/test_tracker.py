from unittest.mock import patch

import dhooks_lite

from eveuniverse.models import EveEntity, EveSolarSystem
from eveuniverse.tests.testdata.factories_2 import EveTypeFactory

from allianceauth.eveonline.evelinks import zkillboard
from app_utils.testing import NoSocketsTestCase

from killtracker.core.trackers import (
    _create_embed,
    create_discord_message_from_killmail,
)
from killtracker.core.zkb import TrackerInfo, _EntityCount
from killtracker.models import Tracker
from killtracker.tests.testdata.factories import (
    EveEntityInventoryTypeFactory,
    KillmailAttackerFactory,
    KillmailFactory,
    KillmailVictimFactory,
    TrackerFactory,
)


class TestCreateEmbed(NoSocketsTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()

    def test_should_create_normal_embed(self):
        # given
        tracker = TrackerFactory()
        km = KillmailFactory()
        # when
        embed = _create_embed(tracker, km)
        # then
        self.assertIsInstance(embed, dhooks_lite.Embed)

    def test_should_create_normal_for_killmail_without_value(self):
        # given
        tracker = TrackerFactory()
        km = KillmailFactory(zkb__total_value=None)
        # when
        embed = _create_embed(tracker, km)
        # then
        self.assertIsInstance(embed, dhooks_lite.Embed)

    def test_should_create_embed_without_victim_alliance(self):
        # given
        tracker = TrackerFactory()
        km = KillmailFactory(victim__alliance_id=None)
        # when
        embed = _create_embed(tracker, km)
        # then
        self.assertIsInstance(embed, dhooks_lite.Embed)

    def test_should_create_embed_without_victim_alliance_and_corporation(self):
        # given
        tracker = TrackerFactory()
        km = KillmailFactory(victim__alliance_id=None, victim__corporation_id=None)
        # when
        embed = _create_embed(tracker, km)
        # then
        self.assertIsInstance(embed, dhooks_lite.Embed)

    def test_should_create_embed_without_final_attacker(self):
        # given
        tracker = TrackerFactory()
        km = KillmailFactory()
        km.attackers.remove(km.attacker_final_blow())
        # when
        embed = _create_embed(tracker, km)
        # then
        self.assertIsInstance(embed, dhooks_lite.Embed)

    def test_should_create_embed_with_minimum_tracker_info(self):
        # given
        tracker = TrackerFactory()
        km = KillmailFactory().clone_with_tracker_info(tracker.pk)
        # when
        embed = _create_embed(tracker, km)
        # then
        self.assertIsInstance(embed, dhooks_lite.Embed)

    def test_should_create_embed_with_full_tracker_info(self):
        # given
        tracker = TrackerFactory()
        ship_type = EveEntityInventoryTypeFactory()
        km = KillmailFactory().clone_with_tracker_info(
            tracker.pk, jumps=3, distance=3.5, matching_ship_type_ids=[ship_type.id]
        )
        # when
        embed = _create_embed(tracker, km)
        # then
        self.assertIsInstance(embed, dhooks_lite.Embed)


@patch.object(EveEntity.objects, "update_from_esi_by_id", lambda ids: 0)
class TestCreateEmbedTrackedShipTypes(NoSocketsTestCase):
    """Entity names from ESI are patched to stay unresolved, as in issue #31."""

    def test_should_show_names_from_eve_types(self):
        # given
        tracker = TrackerFactory()
        laelaps = EveTypeFactory(name="Laelaps")
        bestla = EveTypeFactory(name="Bestla")
        km = KillmailFactory().clone_with_tracker_info(
            tracker.pk, matching_ship_type_ids=[laelaps.id, bestla.id]
        )
        # when
        embed = _create_embed(tracker, km)
        # then
        self.assertIn(
            "Tracked ship types involved: **Bestla**, **Laelaps**", embed.description
        )

    def test_should_drop_types_without_name(self):
        # given
        tracker = TrackerFactory()
        laelaps = EveTypeFactory(name="Laelaps")
        km = KillmailFactory().clone_with_tracker_info(
            tracker.pk, matching_ship_type_ids=[laelaps.id, 987654321]
        )
        # when
        embed = _create_embed(tracker, km)
        # then
        self.assertIn("Tracked ship types involved: **Laelaps**", embed.description)
        self.assertNotIn("****", embed.description)

    def test_should_fall_back_to_entity_name_when_eve_type_is_missing(self):
        # given
        tracker = TrackerFactory()
        ship_type = EveEntityInventoryTypeFactory(name="Bestla")
        km = KillmailFactory(
            attackers=[KillmailAttackerFactory(ship_type_id=ship_type.id)]
        ).clone_with_tracker_info(tracker.pk, matching_ship_type_ids=[ship_type.id])
        # when
        embed = _create_embed(tracker, km)
        # then
        self.assertIn("Tracked ship types involved: **Bestla**", embed.description)

    def test_should_limit_shown_ship_types(self):
        # given
        tracker = TrackerFactory()
        ship_types = [EveTypeFactory(name=f"Ship {i}") for i in range(9)]
        km = KillmailFactory().clone_with_tracker_info(
            tracker.pk, matching_ship_type_ids=[obj.id for obj in ship_types]
        )
        # when
        embed = _create_embed(tracker, km)
        # then
        shown = "**, **".join(f"Ship {i}" for i in range(7))
        self.assertIn(
            f"Tracked ship types involved: **{shown}** and 2 more", embed.description
        )

    def test_should_show_all_ship_types_up_to_the_limit(self):
        # given
        tracker = TrackerFactory()
        ship_types = [EveTypeFactory(name=f"Ship {i}") for i in range(7)]
        km = KillmailFactory().clone_with_tracker_info(
            tracker.pk, matching_ship_type_ids=[obj.id for obj in ship_types]
        )
        # when
        embed = _create_embed(tracker, km)
        # then
        shown = "**, **".join(f"Ship {i}" for i in range(7))
        self.assertIn(f"Tracked ship types involved: **{shown}**", embed.description)
        self.assertNotRegex(embed.description, r"and \d+ more")

    def test_should_omit_line_when_no_type_has_a_name(self):
        # given
        tracker = TrackerFactory()
        km = KillmailFactory().clone_with_tracker_info(
            tracker.pk, matching_ship_type_ids=[987654321]
        )
        # when
        embed = _create_embed(tracker, km)
        # then
        self.assertNotIn("Tracked ship types", embed.description)


@patch.object(EveEntity.objects, "update_from_esi_by_id", lambda ids: 0)
class TestCreateEmbedUnresolvedNames(NoSocketsTestCase):
    """Entity names from ESI are patched to stay unresolved, as in issue #31."""

    @staticmethod
    def _unresolve_names(km):
        EveEntity.objects.filter(id__in=km.entity_ids()).update(name="")

    def test_should_show_placeholders_for_victim(self):
        # given
        tracker = TrackerFactory()
        km = KillmailFactory()
        self._unresolve_names(km)
        # when
        embed = _create_embed(tracker, km)
        # then
        character_url = zkillboard.character_url(km.victim.character_id)
        corporation_url = zkillboard.corporation_url(km.victim.corporation_id)
        self.assertIn(
            f"[Unknown character]({character_url}) "
            f"([Unknown corporation]({corporation_url})) "
            "lost their **Unknown**",
            embed.description,
        )
        self.assertEqual(embed.author.name, "Unknown alliance")

    def test_should_show_placeholders_for_final_attacker(self):
        # given
        tracker = TrackerFactory()
        km = KillmailFactory()
        self._unresolve_names(km)
        # when
        embed = _create_embed(tracker, km)
        # then
        attacker = km.attacker_final_blow()
        character_url = zkillboard.character_url(attacker.character_id)
        corporation_url = zkillboard.corporation_url(attacker.corporation_id)
        self.assertIn(
            f"Final blow by [Unknown character]({character_url}) "
            f"([Unknown corporation]({corporation_url})) "
            "in a **Unknown**",
            embed.description,
        )

    def test_should_show_placeholder_for_final_attacker_faction(self):
        # given
        tracker = TrackerFactory()
        km = KillmailFactory(is_npc=True)
        self._unresolve_names(km)
        # when
        embed = _create_embed(tracker, km)
        # then
        self.assertIn("Final blow by **Unknown faction**", embed.description)

    def test_should_show_placeholder_for_main_group(self):
        # given
        tracker = TrackerFactory()
        km = KillmailFactory()
        alliance_id = km.attackers[0].alliance_id
        km = km.clone_with_tracker_info(tracker.pk)
        km.tracker_info.main_org = _EntityCount(
            id=alliance_id, category=_EntityCount.CATEGORY_ALLIANCE, count=3
        )
        self._unresolve_names(km)
        # when
        embed = _create_embed(tracker, km)
        # then
        alliance_url = zkillboard.alliance_url(alliance_id)
        self.assertIn(
            f"Main group: [Unknown alliance]({alliance_url}) (3)", embed.description
        )

    def test_should_show_solar_system_name_and_placeholder_in_title(self):
        # given
        tracker = TrackerFactory()
        km = KillmailFactory()
        self._unresolve_names(km)
        # when
        embed = _create_embed(tracker, km)
        # then
        solar_system = EveSolarSystem.objects.get(id=km.solar_system_id)
        self.assertEqual(embed.title, f"{solar_system.name} | Unknown | Killmail")

    def test_should_show_ship_type_names_from_eve_types(self):
        # given
        tracker = TrackerFactory()
        km = KillmailFactory()
        victim_type = EveTypeFactory(id=km.victim.ship_type_id, name="Moa")
        attacker_type = EveTypeFactory(
            id=km.attacker_final_blow().ship_type_id, name="Laelaps"
        )
        self._unresolve_names(km)
        # when
        embed = _create_embed(tracker, km)
        # then
        self.assertIn(f"lost their **{victim_type.name}**", embed.description)
        self.assertIn(f"in a **{attacker_type.name}**", embed.description)
        self.assertIn(f"| {victim_type.name} | Killmail", embed.title)


class TestDiscordMessageFromKillmail(NoSocketsTestCase):
    def test_should_generate_without_tracker_info(self):
        # given
        tracker = TrackerFactory()
        km = KillmailFactory()

        # when
        message = create_discord_message_from_killmail(tracker, km)

        # then
        self.assertIsInstance(message.embeds[0], dhooks_lite.Embed)

    def test_can_add_intro_text(self):
        # given
        km = KillmailFactory()
        tracker = TrackerFactory(name="My Tracker")

        # when
        message = create_discord_message_from_killmail(tracker, km, intro_text="Alpha")

        # then
        self.assertIn("Alpha", message.content)

    def test_send_as_fleetkill(self):
        # given
        tracker = TrackerFactory(name="My Tracker", identify_fleets=True)
        km = KillmailFactory(
            attacker_count=10,
            tracker_info=TrackerInfo(
                tracker_pk=tracker.pk,
                main_org=_EntityCount(
                    id=42, name="Alpha", category=_EntityCount.CATEGORY_ALLIANCE
                ),
            ),
        )

        # when
        message = create_discord_message_from_killmail(tracker, km)

        # then
        self.assertIn("Fleetkill", message.embeds[0].title)

    def test_can_ping_everybody(self):
        # given
        tracker = TrackerFactory(ping_type=Tracker.ChannelPingType.EVERYBODY)
        km = KillmailFactory()

        # when
        message = create_discord_message_from_killmail(tracker, km)

        # then
        self.assertIn("@everybody", message.content)

    def test_can_ping_here(self):
        # given
        tracker = TrackerFactory(ping_type=Tracker.ChannelPingType.HERE)
        km = KillmailFactory()

        # when
        message = create_discord_message_from_killmail(tracker, km)

        # then
        self.assertIn("@here", message.content)

    def test_can_ping_nobody(self):
        # given
        tracker = TrackerFactory(ping_type=Tracker.ChannelPingType.NONE)
        km = KillmailFactory()

        # when
        message = create_discord_message_from_killmail(tracker, km)

        # then
        self.assertNotIn("@here", message.content)
        self.assertNotIn("@everybody", message.content)

    def test_can_disable_posting_tracker_name(self):
        # given
        tracker = TrackerFactory(is_posting_name=False)
        km = KillmailFactory()

        # when
        message = create_discord_message_from_killmail(tracker, km)

        # then
        self.assertNotIn(tracker.name, message.content)

    def test_can_generate_message_for_npc_killmail(self):
        # given
        tracker = TrackerFactory()
        km = KillmailFactory(is_npc=True)

        # when
        message = create_discord_message_from_killmail(tracker, km)

        # then
        self.assertIsInstance(message.embeds[0], dhooks_lite.Embed)

    def test_can_handle_victim_without_character(self):
        # given
        tracker = TrackerFactory()
        km = KillmailFactory(victim=KillmailVictimFactory(character_id=None))

        # when
        message = create_discord_message_from_killmail(tracker, km)

        # then
        self.assertIsInstance(message.embeds[0], dhooks_lite.Embed)

    def test_can_handle_victim_without_corporation(self):
        # given
        tracker = TrackerFactory()
        km = KillmailFactory(victim=KillmailVictimFactory(corporation_id=None))

        # when
        message = create_discord_message_from_killmail(tracker, km)

        # then
        self.assertIsInstance(message.embeds[0], dhooks_lite.Embed)

    def test_can_handle_final_attacker_with_no_character(self):
        # given
        tracker = TrackerFactory()
        km = KillmailFactory(
            attackers=[KillmailAttackerFactory(is_final_blow=True, character_id=None)]
        )

        # when
        message = create_discord_message_from_killmail(tracker, km)

        # then
        self.assertIsInstance(message.embeds[0], dhooks_lite.Embed)


# --
