"""Download the real source files from data.gouv.fr and record a manifest (stdlib only)."""

import gzip
import hashlib
import json
import os
import re
import shutil
import sys
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

API = os.environ.get("DATAGOUV_API", "https://www.data.gouv.fr/api/1/datasets")
DATASETS = {
    "accidents": "53698f4ca3a729239d2036df",
    "cog": "code-officiel-geographique-1",
    "population_reference": "populations-de-reference",
    "population_history": "65b1a75854fb88f787f72944",
}
FORMATS = {"csv", "pdf", "zip", "xlsx", "xls"}
# Broken links seen on 2026-12-05 (HTTP 404). They are recorded in the manifest, not fatal.
KNOWN_BROKEN = {
    (
        "accidents",
        "Base de données agrégée des accidents corporels de la circulation sur 6 années de 2006 à 2011",
    ),
    ("population_history", "POPULATION_MUNICIPALE_COMMUNES_FRANCE.xlsx"),
}
# Second copy of the INSEE population file; the host did not resolve on 2026-12-05.
DEAD_HOST = "api-diffusion-catalogue-donnees-externe.insee.fr"
MAX_BYTES = 95 * 1024 * 1024  # GitHub rejects files of 100 MB or more


def retry(action, label, attempts=4):
    for attempt in range(1, attempts + 1):
        try:
            return action()
        except Exception as error:
            if attempt == attempts:
                raise RuntimeError(f"{label}: {error}") from error
            time.sleep(2**attempt)


def get(url, target):
    request = urllib.request.Request(url, headers={"User-Agent": "roadrisk-fetch/1.0"})
    with urllib.request.urlopen(request, timeout=120) as response, open(target, "wb") as out:
        shutil.copyfileobj(response, out)


def digest(path, algorithm):
    with open(path, "rb") as handle:
        return hashlib.file_digest(handle, algorithm).hexdigest()


def main(out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    entries, failures, known = [], [], []
    for name, dataset_id in DATASETS.items():
        meta_path = out / f"{name}.dataset.json"
        try:
            retry(lambda: get(f"{API}/{dataset_id}/", meta_path), name)
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception as error:
            failures.append(str(error))
            continue
        for resource in meta["resources"]:
            fmt = (resource.get("format") or "").lower()
            if not fmt and resource["url"].endswith("_CSV_FR"):  # INSEE API zips declare no format
                fmt = "zip"
            if fmt not in FORMATS:
                continue
            url = resource["url"]
            base = re.sub(r"[^A-Za-z0-9._-]", "_", url.split("?")[0].rstrip("/").split("/")[-1])
            folder = out / name
            folder.mkdir(exist_ok=True)
            raw = folder / f"{resource['id']}__{base[-100:]}"
            try:
                retry(lambda: get(url, raw), f"{name}/{resource.get('title')}")
                published = resource.get("checksum") or {}
                algorithm = (published.get("type") or "").lower()
                matches = None
                if algorithm in hashlib.algorithms_available and published.get("value"):
                    matches = digest(raw, algorithm) == published["value"]
                sha256, size = digest(raw, "sha256"), raw.stat().st_size
                packed = raw.with_name(raw.name + ".gz")
                with open(raw, "rb") as source, gzip.open(packed, "wb") as target:
                    shutil.copyfileobj(source, target)
                raw.unlink()
                if packed.stat().st_size > MAX_BYTES:
                    raise RuntimeError(f"{packed.name} is too large for GitHub")
                entries.append(
                    {
                        "dataset": name,
                        "resource_id": resource["id"],
                        "title": resource.get("title"),
                        "url": url,
                        "format": fmt,
                        "last_modified": resource.get("last_modified"),
                        "published_checksum": published or None,
                        "published_checksum_matches": matches,
                        "sha256": sha256,
                        "bytes": size,
                        "downloaded_at": datetime.now(UTC).isoformat(),
                        "stored_as": packed.relative_to(out).as_posix(),
                        "licence": meta.get("license"),
                    }
                )
                print(f"ok  {name}  {resource.get('title')}  {size} bytes", flush=True)
            except Exception as error:
                raw.unlink(missing_ok=True)
                broken = (name, resource.get("title")) in KNOWN_BROKEN and "404" in str(error)
                broken = broken or (DEAD_HOST in resource["url"] and "not known" in str(error))
                (known if broken else failures).append(f"{name}/{resource.get('title')}: {error}")
    manifest = {"files": entries, "failures": failures, "known_broken": known}
    (out / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"{len(entries)} files downloaded, {len(failures)} failures, {len(known)} known broken")
    for failure in failures:
        print("FAIL", failure)
    for item in known:
        print("KNOWN BROKEN", item)
    return 1 if failures or not entries else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "drop"))
