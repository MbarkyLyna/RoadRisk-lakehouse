"""Bronze: every column kept as the received string, append-only, one batch per file version."""

import csv
import gzip
import io
import logging
from dataclasses import dataclass
from pathlib import Path

from delta.tables import DeltaTable
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from roadrisk.config.settings import Settings
from roadrisk.ingestion.manifest import LandedFile, load

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class CsvDialect:
    encoding: str
    delimiter: str


def detect_dialect(content: bytes) -> CsvDialect:
    """Encoding and delimiter differ between years, so they are detected per file."""
    try:
        content.decode("utf-8")
        encoding = "UTF-8"
    except UnicodeDecodeError:
        encoding = "ISO-8859-1"
    header = content.split(b"\n", 1)[0].decode("utf-8-sig", errors="replace")
    delimiter = max(";,\t", key=header.count)
    if not header.count(delimiter):
        raise ValueError(f"no known delimiter in header: {header!r}")
    return CsvDialect(encoding, delimiter)


def count_records(content: bytes, dialect: CsvDialect) -> int:
    """Record count from Python's csv module, used as an independent check on Spark."""
    text = content.decode(dialect.encoding).removeprefix("\ufeff")
    # StringIO, not splitlines(): the latter also breaks on U+0085, present in Latin-1 files.
    rows = csv.reader(io.StringIO(text, newline=""), delimiter=dialect.delimiter)
    return sum(1 for row in rows if row) - 1


def add_metadata(frame: DataFrame, file: LandedFile) -> DataFrame:
    return frame.select(
        "*",
        F.lit(file.url).alias("_source_url"),
        F.lit(file.sha256).alias("_source_checksum"),
        F.lit(file.last_modified).cast("string").alias("_source_last_modified"),
        F.current_timestamp().alias("_ingested_at"),
        F.lit(file.batch_id).alias("_batch_id"),
        F.lit(file.path).alias("_source_file"),
        F.lit(file.year).alias("_source_year"),
    )


def is_loaded(spark: SparkSession, path: str, batch_id: str) -> bool:
    if not DeltaTable.isDeltaTable(spark, path):
        return False
    table = spark.read.format("delta").load(path)
    return not table.filter(F.col("_batch_id") == batch_id).isEmpty()


def load_file(spark: SparkSession, settings: Settings, file: LandedFile) -> int:
    """Append one file as one atomic Delta commit. Returns rows written (0 if already loaded)."""
    path = settings.table_path("bronze", file.table)
    if is_loaded(spark, path, file.batch_id):
        return 0
    source = Path(settings.landing_dir) / file.path
    content = gzip.decompress(source.read_bytes())
    dialect = detect_dialect(content)
    expected = count_records(content, dialect)
    frame = (
        spark.read.option("header", True)
        .option("sep", dialect.delimiter)
        .option("encoding", dialect.encoding)
        .option("quote", '"')
        .option("escape", '"')
        .option("multiLine", True)
        .option("mode", "FAILFAST")
        .csv(str(source.resolve()))
    )
    frame = add_metadata(frame, file).persist()
    try:
        rows = frame.count()
        if rows != expected:
            raise ValueError(f"{file.batch_id}: Spark read {rows} rows, csv module {expected}")
        (
            frame.write.format("delta")
            .mode("append")
            .option("mergeSchema", True)
            .partitionBy("_source_year")
            .save(path)
        )
    finally:
        frame.unpersist()
    log.info("bronze %s: %d rows", file.batch_id, rows)
    return rows


def load_bronze(spark: SparkSession, settings: Settings) -> dict[str, int]:
    files = sorted(load(Path(settings.landing_dir)), key=lambda f: (f.table, f.year))
    return {f.batch_id: load_file(spark, settings, f) for f in files}
