"""App configuration for killtracker."""

from django.apps import AppConfig


class KillmailsConfig(AppConfig):  # noqa: D101
    name = "killtracker"
    label = "killtracker"
    verbose_name = "Killtracker"

    def ready(self) -> None:  # noqa: D102
        import killtracker.checks  # noqa: F401
        import killtracker.signals  # noqa: F401
