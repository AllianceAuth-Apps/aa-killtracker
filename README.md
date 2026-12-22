<div align="center">

<h1>Killtracker</h1>

[![release](https://img.shields.io/pypi/v/aa-killtracker?label=release)](https://pypi.org/project/aa-killtracker/)
[![python](https://img.shields.io/pypi/pyversions/aa-killtracker)](https://pypi.org/project/aa-killtracker/)
[![alliance auth](https://img.shields.io/badge/alliance_auth-4.x_%7C_5.x-blue)](https://gitlab.com/allianceauth/allianceauth)
[![CI/CD](https://github.com/AllianceAuth-Apps/aa-killtracker/actions/workflows/ci-cd.yaml/badge.svg)](https://github.com/AllianceAuth-Apps/aa-killtracker/actions/workflows/ci-cd.yaml)
[![codecov](https://codecov.io/github/AllianceAuth-Apps/aa-killtracker/graph/badge.svg?token=gERQsrIq4L)](https://codecov.io/github/AllianceAuth-Apps/aa-killtracker)

Track the killmails that matter to you on Discord.<br>
Built for Alliance Auth.

**[Installation](#installation)** · **[User Guide](#user-guide)** · **[Discord](https://discord.gg/zmh52wnfvM)**

</div>

## Features

- **Killmail feed**: Get killmails posted on your Discord server shortly after they appear on zKillboard
- **Multiple trackers**: Run several trackers side by side, each with its own filters, channel, name and color
- **Versatile filters**: Choose from dozens of filters to define which killmails a tracker posts, e.g. by location, organization, ship type or value
- **Battle insights**: See the distance from your staging system, the main group of the attackers and their main ship class, and highlight fleet kills
- **Killmail storage**: Optionally store all received killmails in the database, e.g. for your own analytics

> [!NOTE]
> Killtracker is an app for [Alliance Auth](https://gitlab.com/allianceauth/allianceauth), the popular community platform for managing EVE Online groups. You need a running Alliance Auth installation to use it.

<div align="center">

**Killmail on Discord**

<img src="https://raw.githubusercontent.com/AllianceAuth-Apps/aa-killtracker/main/assets/discord_killmail.png" alt="Killmail posted by Killtracker on Discord">

</div>

## Limitations

- **Scope**: Killtracker can only show killmails that have been posted on zKillboard. Killmails that nobody has shared there will not appear.
- **Speed**: Killtracker can only be as fast as zKillboard. Killmails that are posted late there also arrive late on Discord.

## Installation

### Step 1 - Check prerequisites

Killtracker needs the app [django-eveuniverse](https://github.com/AllianceAuth-Apps/django-eveuniverse) to function. Please make sure it is installed before continuing.

Killtracker also needs Redis 6.2 or newer.

> [!TIP]
> Killtracker generates a lot of tasks. For the best performance we recommend thread-based celery workers. See [this guide](https://aa-memberaudit.readthedocs.io/en/latest/operations.html#configuring-celery-workers) for details.

### Step 2 - Install app

Make sure you are in the virtual environment (venv) of your Alliance Auth installation. Then install the newest release from PyPI:

```bash
pip install aa-killtracker
```

### Step 3 - Configure settings

Add `'killtracker'` to `INSTALLED_APPS`.

Add the following lines to your `local.py` to enable the periodic task:

```python
CELERYBEAT_SCHEDULE["killtracker_run_killtracker"] = {
    "task": "killtracker.tasks.run_killtracker",
    "schedule": 60,  # 1 minute
}
```

You can add additional settings if you want to change any defaults. See [Settings](#settings) for the full list.

### Step 4 - Finalize installation

Run migrations & copy static files:

```bash
python manage.py migrate
python manage.py collectstatic --noinput
```

Restart your supervisor services for Auth.

### Step 5 - Load solar systems and types from ESI

Load the EVE Online map and the types once, so you can select them for trackers. You can skip the map if you have loaded it before for another app.

```bash
python manage.py eveuniverse_load_data map
python manage.py killtracker_load_eve
```

Please wait until the loading is complete before creating trackers.

> [!TIP]
> You can monitor the progress on the Auth dashboard. As long as the task queue shows more than 0 tasks, the process is most likely still ongoing.

### Step 6 - Set up trackers

Finally, add a webhook and create your first tracker on the admin site. See the [User Guide](#user-guide) for details.

Congratulations! You are now ready to use Killtracker!

## Updating

```bash
pip install -U aa-killtracker

python manage.py migrate

python manage.py collectstatic --noinput
```

Finally restart your AA supervisor services.

## User Guide

You set up everything on the admin site under **Killtracker**.

### Webhooks

Killtracker posts killmails through Discord webhooks. Add a webhook for each Discord channel under **Killtracker / Webhooks**, with a name and the webhook URL from Discord. You can use the same webhook for several trackers, but a separate channel for each tracker is usually easier to follow.

These actions are available for webhooks:

- **Send test message to selected webhooks**: Check that a webhook works
- **Purge queued messages of selected webhooks**: Delete all messages that are still waiting to be sent

### Trackers

A tracker defines which killmails are posted and in which channel. Create your trackers under **Killtracker / Trackers** and select a webhook for each one. A tracker starts working as soon as you save it, unless you turn off "Is enabled".

You choose the killmails with filters. There are two kinds:

- **Require**: Only post killmails that match the filter. For example, "Require min attackers" = 10 only posts killmails with at least 10 attackers.
- **Exclude**: Never post killmails that match the filter. For example, "Exclude high sec" never posts killmails from high sec.

A killmail must pass all filters of a tracker to be posted. When you select several entries in the same filter, e.g. three regions, one matching entry is enough. A tracker without any filters posts every killmail.

> [!TIP]
> Don't select your alliance as both attacker and victim in the same tracker. It would only post killmails where your alliance shot its own members. Create one tracker for your kills and another one for your losses instead.

Here are some examples:

Goal | Filters
-- | --
Large groups roaming near your staging system | Origin solar system = your staging system, Require max jumps = 10, Require min attackers = 20
Capitals active within jump range | Origin solar system = your staging system, Require max distance = 6, Require attackers ship groups = Carrier, Dreadnought, Force Auxiliary
Losses of your alliance | Require victim alliances = your alliance
Expensive kills | Require min value = 10000
Test your setup | No filters

### Filters

#### Location

Name | Description
-- | --
Require max jumps | Killmail is no more than this number of jumps away from the origin solar system
Require max distance | Killmail is no more than this number of light years away from the origin solar system
Require regions | Killmail occurred in one of these regions
Require constellations | Killmail occurred in one of these constellations
Require solar systems | Killmail occurred in one of these solar systems
Exclude high sec | Killmail occurred in high sec
Exclude low sec | Killmail occurred in low sec
Exclude null sec | Killmail occurred in null sec
Exclude w space | Killmail occurred in wormhole space

"Require max jumps" and "Require max distance" need an origin solar system. Killmails in wormhole space never match them, unless they occurred in the origin solar system.

#### Attackers

Name | Description
-- | --
Require attacker alliances | At least one attacker belongs to one of these alliances
Exclude attacker alliances | At least one attacker belongs to one of these alliances
Require attacker corporations | At least one attacker belongs to one of these corporations
Exclude attacker corporations | At least one attacker belongs to one of these corporations
Require attacker factions | At least one attacker belongs to one of these factions
Exclude attacker factions | At least one attacker belongs to one of these factions
Require attacker states | At least one attacker belongs to a user with one of these Auth states
Exclude attacker states | At least one attacker belongs to a user with one of these Auth states
Require attacker organizations final blow | One of the required attacker alliances or corporations has the final blow
Require attackers ship groups | At least one attacker is flying a ship from one of these groups
Require attackers ship types | At least one attacker is flying one of these ship types
Require attackers weapon groups | At least one attacker is using a weapon from one of these groups
Require attackers weapon types | At least one attacker is using one of these weapon types
Require min attackers | Killmail has at least this number of attackers
Require max attackers | Killmail has no more than this number of attackers

#### Victim

Name | Description
-- | --
Require victim alliances | Victim belongs to one of these alliances
Exclude victim alliances | Victim belongs to one of these alliances
Require victim corporations | Victim belongs to one of these corporations
Exclude victim corporations | Victim belongs to one of these corporations
Require victim factions | Victim belongs to one of these factions
Exclude victim factions | Victim belongs to one of these factions
Require victim states | Victim belongs to a user with one of these Auth states
Exclude victim states | Victim belongs to a user with one of these Auth states
Require victim ship groups | Victim lost a ship from one of these groups
Require victim ship types | Victim lost one of these ship types

The ship filters are not limited to ships. You can also select structures, customs offices, deployables, fighters, excavator drones and NPCs, where they can appear as attacker or victim.

#### Killmail

Name | Description
-- | --
Require min value | Killmail is worth at least this value in million ISK
Require npc kills | Killmail is an NPC kill
Exclude npc kills | Killmail is an NPC kill
Require war kills | Killmail is a war kill
Exclude war kills | Killmail is a war kill

### Messages and pings

You can customize the messages of each tracker:

- **Origin solar system**: Show the distance from this system in light years and jumps, e.g. from your staging system
- **Identify fleets**: Show killmails as fleet kills, with the name and logo of the main group of the attackers instead of the victim's ship
- **Color**: Color of the message on Discord. Black means no color.
- **Is posting name**: Show the name of the tracker above the message
- **Channel pings**: Ping the members of the channel
- **Group pings**: Ping the members of specific Auth groups. This needs the Discord service of Alliance Auth.

### Testing a tracker

You can check what a tracker does with a specific killmail:

1. Select one or more trackers under **Killtracker / Trackers**
2. Run the action "Run test killmail with selected trackers"
3. Enter the ID of a killmail. It is the number in the killmail's URL on zKillboard.

The killmail is posted if it passes the filters of the tracker, no matter how old it is.

## Settings

Here is a list of available settings for this app. They can be configured by adding them to your AA settings file (`local.py`).

Note that all settings are optional and the app will use the documented default settings if they are not used.

Name | Description | Default
-- | -- | --
`KILLTRACKER_KILLMAIL_MAX_AGE_FOR_TRACKER` | Maximum age of a killmail in minutes. Older killmails are not posted. This prevents outdated messages, because killmails sometimes appear late on zKillboard. | `60`
`KILLTRACKER_PURGE_KILLMAILS_AFTER_DAYS` | Number of days after which stored killmails are deleted. Set to `0` to keep all killmails. Only relevant if storing killmails is enabled. | `30`
`KILLTRACKER_STORING_KILLMAILS_ENABLED` | Whether all received killmails are stored in the database, e.g. for your own analytics. Killtracker itself does not use the stored killmails. | `False`
`KILLTRACKER_WEBHOOK_SET_AVATAR` | Whether messages set the name and avatar of the webhook. When `False`, the webhook uses the name and avatar set on Discord. | `True`

## Management Commands

The following management commands are available to perform administrative tasks:

Name | Description
-- | --
`killtracker_load_eve` | Load the ship, structure, weapon and other types from ESI that this app needs.
`purge_esi_cache` | Delete all cached ESI responses of django-esi. This affects all apps.

> [!TIP]
> Run any command with `-h` to see all options.

## Support & Contribution

For bugs and feature requests, please open an [issue](https://github.com/AllianceAuth-Apps/aa-killtracker/issues). For questions, join our [Discord](https://discord.gg/zmh52wnfvM) server.

Contributions are welcome! Please discuss your idea on Discord first.

## Credits

Killtracker gets its killmails from [zKillboard](https://zkillboard.com/). Thanks to Squizz Caphinator for running this service for the community.

"EVE", "EVE Online", "CCP", and all related logos and images are trademarks or registered trademarks of CCP hf.
