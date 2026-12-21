"""App configuration for killtracker."""

from django.apps import AppConfig

from . import __version__


class KillmailsConfig(AppConfig):  # noqa: D101
    name = "killtracker"
    label = "killtracker"
    verbose_name = f"Killtracker v{__version__}"

    def ready(self) -> None:  # noqa: D102
        import killtracker.checks  # noqa: F401
        import killtracker.signals  # noqa: F401
