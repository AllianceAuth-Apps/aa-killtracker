"""Generate Discord messages from tracked killmails."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import dhooks_lite
import requests

from eveuniverse.helpers import EveEntityNameResolver
from eveuniverse.models import EveEntity, EveSolarSystem, EveType

from allianceauth.eveonline.evelinks import dotlan, eveimageserver, zkillboard
from allianceauth.services.hooks import get_extension_logger
from app_utils.django import app_labels
from app_utils.urls import static_file_absolute_url
from app_utils.views import humanize_value

from killtracker.core.discord import DiscordMessage
from killtracker.core.zkb import ZKB_KILLMAIL_BASEURL, Killmail, TrackerInfo

if TYPE_CHECKING:
    from killtracker.models import Tracker

_ICON_SIZE = 128
_MAX_TRACKED_SHIP_TYPES = 7  # keeps the embed short and within Discord's limits

logger = get_extension_logger(__name__)


def _name_or_unknown(
    resolver: EveEntityNameResolver, entity_id: int, placeholder: str = "Unknown"
) -> str:
    """Return a placeholder for names that could not be resolved from ESI."""
    return resolver.to_name(entity_id) or placeholder


def _ship_type_name(resolver: EveEntityNameResolver, type_id: int) -> str:
    """Return the name of a ship type.

    Prefers the locally stored EveType name,
    because EveEntity names can fail to resolve from ESI.
    """
    name = EveType.objects.filter(id=type_id).values_list("name", flat=True).first()
    return name or _name_or_unknown(resolver, type_id)


def create_discord_message_from_killmail(
    tracker: Tracker, killmail: Killmail, intro_text: str | None = None
) -> DiscordMessage:
    """Creates a Discord message from a Killmail and returns it."""
    m = DiscordMessage(
        killmail_id=killmail.id,
        content=_create_content(tracker, intro_text),
        embeds=[_create_embed(tracker, killmail)],
    )
    return m


@dataclass(frozen=True)
class _MainOrgInfo:
    """Infos about a main organization."""

    icon_url: str = ""
    name: str = ""
    show_as_fleet_kill: bool = False
    text: str = ""

    def __post_init__(self):
        if self.icon_url == "":
            icon_url = eveimageserver.alliance_logo_url(1, size=_ICON_SIZE)
            object.__setattr__(self, "icon_url", icon_url)


@dataclass(frozen=True)
class _FinalAttackerInfo:
    """Infos about the final attacker on a killmail."""

    name: str = ""
    ship_type: str = ""


@dataclass(frozen=True)
class _VictimInfo:
    """Infos about the victim of a killmail."""

    name: str
    organization: str
    org_url: str
    org_icon_url: str
    ship_type: str
    ship_type_icon_url: str


def _create_content(tracker: Tracker, intro_text: str | None = None) -> str:
    """Create content for Discord message for a killmail."""

    from killtracker.models import Tracker

    intro_parts = []

    if tracker.ping_type == Tracker.ChannelPingType.EVERYBODY:
        intro_parts.append("@everybody")
    elif tracker.ping_type == Tracker.ChannelPingType.HERE:
        intro_parts.append("@here")

    if tracker.ping_groups.exists():
        if "discord" in app_labels():
            DiscordUser = _import_discord_user()  # noqa: N806
            for group in tracker.ping_groups.all():
                try:
                    role = DiscordUser.objects.group_to_role(group)  # type: ignore
                except requests.exceptions.HTTPError:
                    logger.warning(
                        "Failed to get Discord roles. Can not ping groups.",
                        exc_info=True,
                    )
                else:
                    if role:
                        intro_parts.append(f"<@&{role['id']}>")

        else:
            logger.warning(
                "Discord service needs to be installed in order "
                "to use groups ping features."
            )

    if tracker.is_posting_name:
        intro_parts.append(f"Tracker **{tracker.name}**:")

    intro_parts_2 = []
    if intro_text:
        intro_parts_2.append(intro_text)
    if intro_parts:
        intro_parts_2.append(" ".join(intro_parts))

    return "\n".join(intro_parts_2)


def _import_discord_user():
    from allianceauth.services.modules.discord.models import DiscordUser

    return DiscordUser


def _create_embed(tracker: Tracker, km: Killmail) -> dhooks_lite.Embed:
    """Create Discord embed for a killmail."""

    resolver: EveEntityNameResolver = EveEntity.objects.bulk_resolve_names(  # type: ignore
        ids=km.entity_ids()
    )

    # self info
    distance_text = ""
    main_org = _MainOrgInfo()
    main_ship_group_text = ""
    tracked_ship_types_text = ""
    if km.tracker_info:
        distance_text = _calc_distance(tracker, km.tracker_info)
        main_org = _calc_main_group(tracker, km.tracker_info, resolver)
        main_ship_group_text = _calc_main_ship_group(km.tracker_info)
        tracked_ship_types_text = _calc_tracked_ship_types(km.tracker_info, resolver)

    solar_system = _fetch_solar_system(km)
    victim = _calc_victim(tracker, km, resolver)
    description = _calc_description(
        tracker, km, resolver, main_org, victim, solar_system=solar_system
    )
    description = (
        f"{description}{main_ship_group_text}{tracked_ship_types_text}{distance_text}"
    )

    title = _calc_title(main_org, victim, solar_system)
    thumbnail_url = _calc_thumbnail_url(victim, main_org)

    author = _calc_author(victim)
    zkb_icon_url = static_file_absolute_url("killtracker/zkb_icon.png")
    embed_color = int(tracker.color[1:], 16) if tracker and tracker.color else None

    embed = dhooks_lite.Embed(
        author=author,
        description=description,
        title=title,
        url=f"{ZKB_KILLMAIL_BASEURL}{km.id}/",
        thumbnail=dhooks_lite.Thumbnail(url=thumbnail_url),
        footer=dhooks_lite.Footer(text="zKillboard", icon_url=zkb_icon_url),
        timestamp=km.time,
        color=embed_color,
    )
    return embed


def _calc_author(victim: _VictimInfo):
    # TODO This is a workaround for Embed.Author.name. Address in dhooks_lite
    return (
        dhooks_lite.Author(
            name=victim.organization if victim.organization else "?",
            url=victim.org_url,
            icon_url=victim.org_icon_url,
        )
        if victim.organization and victim.org_url and victim.org_icon_url
        else None
    )


def _calc_description(
    tracker: Tracker,
    km: Killmail,
    resolver: EveEntityNameResolver,
    main_org: _MainOrgInfo,
    victim: _VictimInfo,
    *,
    solar_system: EveSolarSystem | None,
):
    solar_system_text = _calc_solar_system(tracker, solar_system)
    total_value = humanize_value(km.zkb.total_value) if km.zkb.total_value else "?"
    final_attacker = _calc_final_attacker(tracker, km, resolver)
    war_kill = " This is a war kill." if km.is_war_kill() else ""

    description = (
        f"{victim.name} lost their **{victim.ship_type}** "
        f"in {solar_system_text} "
        f"worth **{total_value}** ISK.{war_kill}\n"
        f"Final blow by {final_attacker.name} "
        f"in a **{final_attacker.ship_type}**.\n"
        f"Attackers: **{len(km.attackers):,}**{main_org.text}"
    )

    return description


def _calc_victim(
    tracker: Tracker, killmail: Killmail, resolver: EveEntityNameResolver
) -> _VictimInfo:
    if killmail.victim.alliance_id:
        victim_organization = _name_or_unknown(
            resolver, killmail.victim.alliance_id, "Unknown alliance"
        )
        victim_org_url = zkillboard.alliance_url(killmail.victim.alliance_id)
        victim_org_icon_url = eveimageserver.alliance_logo_url(
            killmail.victim.alliance_id, size=_ICON_SIZE
        )
    elif killmail.victim.corporation_id:
        victim_organization = _name_or_unknown(
            resolver, killmail.victim.corporation_id, "Unknown corporation"
        )
        victim_org_url = zkillboard.corporation_url(killmail.victim.corporation_id)
        victim_org_icon_url = eveimageserver.corporation_logo_url(
            killmail.victim.corporation_id, size=_ICON_SIZE
        )
    else:
        victim_organization = ""
        victim_org_url = ""
        victim_org_icon_url = ""

    if killmail.victim.corporation_id:
        victim_corporation_zkb_link = _corporation_zkb_link(
            tracker, killmail.victim.corporation_id, resolver
        )
    else:
        victim_corporation_zkb_link = ""

    if killmail.victim.character_id:
        victim_character_zkb_link = _character_zkb_link(
            tracker, killmail.victim.character_id, resolver
        )
        victim_str = f"{victim_character_zkb_link} ({victim_corporation_zkb_link})"
    elif killmail.victim.corporation_id:
        victim_str = victim_corporation_zkb_link
    else:
        victim_str = ""

    try:
        ship_type_id = killmail.victim.ship_type_id
    except AttributeError:
        ship_type_id = None

    ship_type = _ship_type_name(resolver, ship_type_id) if ship_type_id else ""

    ship_type_icon_url = (
        eveimageserver.type_icon_url(ship_type_id, size=_ICON_SIZE)
        if ship_type_id
        else ""
    )

    return _VictimInfo(
        organization=victim_organization,
        org_url=victim_org_url,
        org_icon_url=victim_org_icon_url,
        name=victim_str,
        ship_type=ship_type,
        ship_type_icon_url=ship_type_icon_url,
    )


def _calc_final_attacker(
    tracker: Tracker, killmail: Killmail, resolver: EveEntityNameResolver
) -> _FinalAttackerInfo:
    for attacker in killmail.attackers:
        if attacker.is_final_blow:
            final_attacker = attacker
            break
    else:
        final_attacker = None

    if not final_attacker:
        return _FinalAttackerInfo()

    if final_attacker.corporation_id:
        final_attacker_corporation_zkb_link = _corporation_zkb_link(
            tracker, final_attacker.corporation_id, resolver
        )
    else:
        final_attacker_corporation_zkb_link = ""

    if final_attacker.character_id and final_attacker.corporation_id:
        final_attacker_character_zkb_link = _character_zkb_link(
            tracker, final_attacker.character_id, resolver
        )
        final_attacker_str = (
            f"{final_attacker_character_zkb_link} "
            f"({final_attacker_corporation_zkb_link})"
        )
    elif final_attacker.corporation_id:
        final_attacker_str = f"{final_attacker_corporation_zkb_link}"
    elif final_attacker.faction_id:
        faction_name = _name_or_unknown(
            resolver, final_attacker.faction_id, "Unknown faction"
        )
        final_attacker_str = f"**{faction_name}**"
    else:
        final_attacker_str = "(Unknown final_attacker)"

    try:
        ship_type_id = final_attacker.ship_type_id
    except AttributeError:
        ship_type_id = None

    ship_type = _ship_type_name(resolver, ship_type_id) if ship_type_id else ""

    return _FinalAttackerInfo(name=final_attacker_str, ship_type=ship_type)


def _fetch_solar_system(killmail: Killmail) -> EveSolarSystem | None:
    if not killmail.solar_system_id:
        return None

    solar_system, _ = EveSolarSystem.objects.get_or_create_esi(  # type: ignore
        id=killmail.solar_system_id
    )
    return solar_system


def _calc_solar_system(tracker: Tracker, solar_system: EveSolarSystem | None):
    if not solar_system:
        return ""

    solar_system_link = tracker.webhook.create_message_link(
        name=solar_system.name, url=dotlan.solar_system_url(solar_system.name)
    )
    region_name = solar_system.eve_constellation.eve_region.name
    return f"{solar_system_link} ({region_name})"


def _calc_distance(tracker: Tracker, tracker_info: TrackerInfo):
    if not tracker.origin_solar_system:
        return ""

    origin_solar_system_link = tracker.webhook.create_message_link(
        name=tracker.origin_solar_system.name,
        url=dotlan.solar_system_url(tracker.origin_solar_system.name),
    )
    if tracker_info.distance is not None:
        distance_str = f"{tracker_info.distance:,.1f}"
    else:
        distance_str = "?"

    if tracker_info.jumps is not None:
        jumps_str = tracker_info.jumps
    else:
        jumps_str = "?"

    return (
        f"\nDistance from {origin_solar_system_link}: "
        f"{distance_str} LY | {jumps_str} jumps"
    )


def _calc_main_group(
    tracker: Tracker,
    tracker_info: TrackerInfo,
    resolver: EveEntityNameResolver,
):
    main_org_entity = tracker_info.main_org
    if main_org_entity:
        if main_org_entity.is_corporation:
            main_org_name = _name_or_unknown(
                resolver, main_org_entity.id, "Unknown corporation"
            )
            main_org_link = _corporation_zkb_link(tracker, main_org_entity.id, resolver)
            main_org_icon_url = eveimageserver.corporation_logo_url(
                main_org_entity.id, size=_ICON_SIZE
            )
        else:
            main_org_name = _name_or_unknown(
                resolver, main_org_entity.id, "Unknown alliance"
            )
            main_org_link = _alliance_zkb_link(tracker, main_org_entity.id, resolver)
            main_org_icon_url = eveimageserver.alliance_logo_url(
                main_org_entity.id, size=_ICON_SIZE
            )
        main_org_text = f" | Main group: {main_org_link} ({main_org_entity.count})"
        show_as_fleet_kill = tracker.identify_fleets
    else:
        show_as_fleet_kill = False
        main_org_text = main_org_name = main_org_icon_url = ""

    return _MainOrgInfo(
        text=main_org_text,
        name=main_org_name,
        icon_url=main_org_icon_url,
        show_as_fleet_kill=show_as_fleet_kill,
    )


def _calc_main_ship_group(tracker_info: TrackerInfo) -> str:
    main_ship_group = tracker_info.main_ship_group
    if not main_ship_group:
        return ""

    return f"\nMain ship class: **{main_ship_group.name}**"


def _calc_tracked_ship_types(
    tracker_info: TrackerInfo, resolver: EveEntityNameResolver
) -> str:
    matching_ship_type_ids = tracker_info.matching_ship_type_ids
    if not matching_ship_type_ids:
        return ""

    type_names = dict(
        EveType.objects.filter(id__in=matching_ship_type_ids).values_list("id", "name")
    )
    names = {
        type_names.get(type_id) or resolver.to_name(type_id)
        for type_id in matching_ship_type_ids
    }
    names.discard("")
    if not names:
        return ""

    sorted_names = sorted(names)
    shown_names = sorted_names[:_MAX_TRACKED_SHIP_TYPES]
    ship_types_text = "**, **".join(shown_names)
    more_count = len(sorted_names) - len(shown_names)
    more_text = f" and {more_count} more" if more_count else ""
    return f"\nTracked ship types involved: **{ship_types_text}**{more_text}"


def _calc_thumbnail_url(victim: _VictimInfo, main_org: _MainOrgInfo):
    if main_org.show_as_fleet_kill:
        return main_org.icon_url

    return victim.ship_type_icon_url


def _calc_title(
    main_org: _MainOrgInfo,
    victim: _VictimInfo,
    solar_system: EveSolarSystem | None,
):
    solar_system_name = solar_system.name if solar_system else ""

    if main_org.show_as_fleet_kill:
        return f"{solar_system_name} | {main_org.name} | Fleetkill"

    return f"{solar_system_name} | {victim.ship_type} | Killmail"


def _character_zkb_link(
    tracker: Tracker, entity_id: int, resolver: EveEntityNameResolver
) -> str:
    return tracker.webhook.create_message_link(
        name=_name_or_unknown(resolver, entity_id, "Unknown character"),
        url=zkillboard.character_url(entity_id),
    )


def _corporation_zkb_link(
    tracker: Tracker, entity_id: int, resolver: EveEntityNameResolver
) -> str:
    return tracker.webhook.create_message_link(
        name=_name_or_unknown(resolver, entity_id, "Unknown corporation"),
        url=zkillboard.corporation_url(entity_id),
    )


def _alliance_zkb_link(
    tracker: Tracker, entity_id: int, resolver: EveEntityNameResolver
) -> str:
    return tracker.webhook.create_message_link(
        name=_name_or_unknown(resolver, entity_id, "Unknown alliance"),
        url=zkillboard.alliance_url(entity_id),
    )
