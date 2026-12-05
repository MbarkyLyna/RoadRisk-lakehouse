"""Download new or republished accident files from data.gouv.fr."""

import gzip
import hashlib
import logging
import os
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from roadrisk.config.settings import Settings
from roadrisk.ingestion import manifest

log = logging.getLogger(__name__)


class IngestionError(RuntimeError):
    pass


def fetch(
    client: httpx.Client, url: str, attempts: int, sleep: Callable[[float], None] = time.sleep
) -> bytes:
    """GET with exponential backoff. Client errors other than 429 are not retried."""
    for attempt in range(1, attempts + 1):
        try:
            response = client.get(url)
            response.raise_for_status()
            return response.content
        except httpx.HTTPError as error:
            status = error.response.status_code if isinstance(error, httpx.HTTPStatusError) else 0
            if (400 <= status < 500 and status != 429) or attempt == attempts:
                message = f"GET {url} failed after {attempt} attempt(s): {error}"
                raise IngestionError(message) from error
            log.warning("retrying %s after error: %s", url, error)
            sleep(2**attempt)
    raise IngestionError("attempts must be at least 1")


def needs_download(resource: dict[str, Any], known: list[manifest.LandedFile]) -> bool:
    """New resource, or its publication date moved since the last download."""
    seen = [f for f in known if f.resource_id == resource["id"]]
    return not seen or seen[-1].last_modified != resource.get("last_modified")


def verify_checksum(content: bytes, published: dict[str, str] | None) -> None:
    if not published or not published.get("value"):
        return
    actual = hashlib.new(published["type"], content).hexdigest()
    if actual != published["value"]:
        raise IngestionError(f"{published['type']} mismatch: expected {published['value']}")


def sync(settings: Settings, client: httpx.Client) -> list[manifest.LandedFile]:
    """Bring the landing zone up to date and return the files added by this call."""
    landing = Path(settings.landing_dir)
    known = manifest.load(landing)
    url = f"{settings.datagouv_api}/{settings.accidents_dataset}/"
    metadata = httpx.Response(200, content=fetch(client, url, settings.http_attempts)).json()
    added: list[manifest.LandedFile] = []
    for resource in metadata["resources"]:
        kind = manifest.classify(resource.get("title") or "")
        if kind is None or not needs_download(resource, known):
            continue
        content = fetch(client, resource["url"], settings.http_attempts)
        verify_checksum(content, resource.get("checksum"))
        sha256 = hashlib.sha256(content).hexdigest()
        if any(f.resource_id == resource["id"] and f.sha256 == sha256 for f in known):
            continue  # metadata changed, bytes did not
        table, year = kind
        relative = f"accidents/{table}/{year}/{sha256[:16]}.csv.gz"
        target = landing / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(".tmp")
        temporary.write_bytes(gzip.compress(content, mtime=0))
        os.replace(temporary, target)
        entry = manifest.LandedFile(
            table,
            year,
            resource["id"],
            resource["url"],
            sha256,
            resource.get("last_modified"),
            relative,
            datetime.now(UTC).isoformat(),
        )
        known.append(entry)
        added.append(entry)
        manifest.save(landing, known)
        log.info("landed %s", entry.batch_id)
    return added
