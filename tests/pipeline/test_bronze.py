"""Bronze behaviour on hand-written fixtures: idempotent reruns and revisions."""

import gzip
import os

import pytest

from roadrisk.bronze.load import load_bronze
from roadrisk.config.settings import Settings
from roadrisk.ingestion import manifest
from roadrisk.spark import build_spark


@pytest.fixture(scope="module")
def spark():
    session = build_spark(
        Settings(
            spark_master="local[2]",
            spark_driver_memory="1g",
            jars_dir=os.environ.get("ROADRISK_JARS_DIR", ""),
        )
    )
    yield session
    session.stop()


def land(root, body, sha):
    path = f"accidents/usagers/2019/{sha}.csv.gz"
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(gzip.compress(body))
    files = manifest.load(root)
    files.append(manifest.LandedFile("usagers", 2019, "r1", "https://x.test", sha, None, path, "t"))
    manifest.save(root, files)


def test_rerun_is_a_noop_and_revision_appends(spark, tmp_path):
    settings = Settings(landing_dir=str(tmp_path / "landing"), lake_root=str(tmp_path / "lake"))
    landing = tmp_path / "landing"
    land(landing, b'Num_Acc;grav\n"001";"2"\n', "a" * 64)
    assert sum(load_bronze(spark, settings).values()) == 1
    assert sum(load_bronze(spark, settings).values()) == 0
    land(landing, b'Num_Acc;grav\n"001";"4"\n', "b" * 64)
    assert sum(load_bronze(spark, settings).values()) == 1
    table = spark.read.format("delta").load(settings.table_path("bronze", "usagers"))
    assert sorted(r.grav for r in table.collect()) == ["2", "4"]
    assert {r.Num_Acc for r in table.collect()} == {"001"}
