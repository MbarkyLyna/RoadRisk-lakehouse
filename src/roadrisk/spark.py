"""Spark session with Delta Lake enabled."""

from pathlib import Path

from delta import configure_spark_with_delta_pip
from pyspark.sql import SparkSession

from roadrisk.config.settings import Settings


def build_spark(settings: Settings) -> SparkSession:
    builder = (
        SparkSession.builder.appName("roadrisk")
        .master(settings.spark_master)
        .config("spark.driver.memory", settings.spark_driver_memory)
        .config("spark.sql.shuffle.partitions", settings.spark_shuffle_partitions)
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.ui.enabled", "false")
        .config("spark.ui.showConsoleProgress", "false")
        .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
        .config(
            "spark.sql.catalog.spark_catalog",
            "org.apache.spark.sql.delta.catalog.DeltaCatalog",
        )
    )
    if settings.jars_dir:
        jars = sorted(str(p.resolve()) for p in Path(settings.jars_dir).glob("*.jar"))
        if not jars:
            raise FileNotFoundError(f"no jars in {settings.jars_dir}")
        builder = builder.config("spark.jars", ",".join(jars))
    else:
        builder = configure_spark_with_delta_pip(builder)
    return builder.getOrCreate()
