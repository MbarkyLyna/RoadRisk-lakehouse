"""Compare bronze row counts per file with an independent count of the landed files."""

import gzip
import json
import sys
from pathlib import Path

from roadrisk.bronze.load import count_records, detect_dialect
from roadrisk.config.settings import Settings
from roadrisk.ingestion.manifest import TABLES, load
from roadrisk.spark import build_spark


def main() -> int:
    settings = Settings()
    spark = build_spark(settings)
    landing = Path(settings.landing_dir)
    expected = {}
    for file in load(landing):
        content = gzip.decompress((landing / file.path).read_bytes())
        expected[file.batch_id] = count_records(content, detect_dialect(content))
    actual, totals = {}, {}
    for table in TABLES:
        frame = spark.read.format("delta").load(settings.table_path("bronze", table))
        for row in frame.groupBy("_batch_id").count().collect():
            actual[row["_batch_id"]] = row["count"]
        totals[table] = frame.count()
    wrong = {b: (n, actual.get(b)) for b, n in expected.items() if actual.get(b) != n}
    print(
        json.dumps(
            {
                "batches": len(actual),
                "totals": totals,
                "all": sum(totals.values()),
                "mismatches": wrong,
            }
        )
    )
    return 1 if wrong or set(actual) - set(expected) else 0


if __name__ == "__main__":
    sys.exit(main())
