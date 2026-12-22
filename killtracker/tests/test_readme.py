import re
from pathlib import Path
from unittest import TestCase

from packaging.requirements import Requirement

REPO_ROOT = Path(__file__).resolve().parents[2]


def supported_aa_majors() -> list[int]:
    """Return the Alliance Auth major versions the requirement in pyproject allows."""
    # tomllib needs Python 3.11, so on 3.10 we pull the requirement out with a regex.
    pyproject = (REPO_ROOT / "pyproject.toml").read_text()
    match = re.search(r'"(allianceauth[<>=!~][^"]*)"', pyproject)
    req = Requirement(match.group(1))
    return [
        major
        for major in range(1, 20)
        if any(req.specifier.contains(f"{major}.{minor}") for minor in (0, 99))
    ]


def badge_aa_majors() -> list[int]:
    readme = (REPO_ROOT / "README.md").read_text()
    match = re.search(r"img\.shields\.io/badge/alliance_auth-([^-]+)-", readme)
    return [int(v) for v in re.findall(r"(\d+)\.x", match.group(1))]


class TestReadmeBadges(TestCase):
    def test_alliance_auth_badge_matches_pyproject(self):
        # given
        expected = supported_aa_majors()
        # when
        result = badge_aa_majors()
        # then
        self.assertEqual(result, expected)
