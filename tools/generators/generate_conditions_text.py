"""Generate the list of tracker conditions for the documentation."""

from app_utils.scripts import start_django

start_django()


def main():
    from killtracker.models import Tracker

    my_fields = [
        f
        for f in Tracker._meta.get_fields()
        if f.name.split("_")[0] in ["exclude", "require"]
    ]
    for field in my_fields:
        field_name = field.name.replace("_", " ")
        print(f"{field_name}|{field.help_text}")


if __name__ == "__main__":
    main()
