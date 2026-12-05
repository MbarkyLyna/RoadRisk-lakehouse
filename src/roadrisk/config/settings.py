"""Typed configuration, read from ROADRISK_* environment variables."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ROADRISK_", env_file=".env", extra="ignore")

    landing_dir: str = "data/landing"
    # Any Spark-readable root: a local path, abfss:// or s3a://
    lake_root: str = "data/lake"
    # Directory of Delta jars. Empty means resolve them from Maven.
    jars_dir: str = ""
    datagouv_api: str = "https://www.data.gouv.fr/api/1/datasets"
    accidents_dataset: str = "53698f4ca3a729239d2036df"
    http_timeout_seconds: float = 120.0
    http_attempts: int = 4
    spark_master: str = "local[*]"
    spark_driver_memory: str = "3g"
    spark_shuffle_partitions: int = 8

    def table_path(self, layer: str, table: str) -> str:
        return f"{self.lake_root.rstrip('/')}/{layer}/{table}"
