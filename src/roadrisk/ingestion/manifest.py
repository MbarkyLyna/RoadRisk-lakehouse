"""Landing-zone manifest: one entry per (resource, checksum) ever downloaded."""

import json
import os
import re
from dataclasses import asdict, dataclass
from pathlib import Path

TABLES = ("caracteristiques", "lieux", "vehicules", "usagers")

# "carcteristiques" is a real typo in the published 2021 and 2022 titles.
_TITLE = re.compile(
    r"^(?P<table>caract|caracteristiques|carcteristiques|lieux|vehicules|usagers)"
    r"[-_](?P<year>20\d\d)\.csv$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class LandedFile:
    table: str
    year: int
    resource_id: str
    url: str
    sha256: str
    last_modified: str | None
    path: str  # relative to the landing directory, gzip-compressed
    downloaded_at: str

    @property
    def batch_id(self) -> str:
        return f"{self.table}-{self.year}-{self.sha256[:16]}"


def classify(title: str) -> tuple[str, int] | None:
    """Map a resource title to (table, year); None for anything that is not a core table."""
    match = _TITLE.match(title.strip())
    if not match:
        return None
    table = match["table"].lower()
    if table.startswith("car"):
        table = "caracteristiques"
    return table, int(match["year"])


def load(landing: Path) -> list[LandedFile]:
    path = landing / "manifest.json"
    if not path.exists():
        return []
    return [LandedFile(**entry) for entry in json.loads(path.read_text("utf-8"))]


def save(landing: Path, files: list[LandedFile]) -> None:
    """Write atomically so that a killed run never leaves a half-written manifest."""
    landing.mkdir(parents=True, exist_ok=True)
    temporary = landing / "manifest.json.tmp"
    temporary.write_text(json.dumps([asdict(f) for f in files], indent=2), "utf-8")
    os.replace(temporary, landing / "manifest.json")
