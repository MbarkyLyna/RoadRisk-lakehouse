"""Load the landing zone from a data-drop checkout, for networks that block data.gouv.fr."""

import gzip
import hashlib
import json
import shutil
from pathlib import Path

from roadrisk.ingestion import manifest


def import_drop(drop: Path, landing: Path) -> list[manifest.LandedFile]:
    known = manifest.load(landing)
    batches = {f.batch_id for f in known}
    added: list[manifest.LandedFile] = []
    for item in json.loads((drop / "manifest.json").read_text("utf-8"))["files"]:
        kind = manifest.classify(item["title"] or "")
        if item["dataset"] != "accidents" or kind is None:
            continue
        table, year = kind
        source = drop / item["stored_as"]
        if hashlib.sha256(gzip.decompress(source.read_bytes())).hexdigest() != item["sha256"]:
            raise ValueError(f"checksum mismatch for {source}")
        relative = f"accidents/{table}/{year}/{item['sha256'][:16]}.csv.gz"
        entry = manifest.LandedFile(
            table,
            year,
            item["resource_id"],
            item["url"],
            item["sha256"],
            item["last_modified"],
            relative,
            item["downloaded_at"],
        )
        if entry.batch_id in batches:
            continue
        target = landing / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        known.append(entry)
        added.append(entry)
        manifest.save(landing, known)
    return added
