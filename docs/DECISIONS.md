# Decisions

## 1. Versions
Context: Delta must match Spark. Choice: `pyspark==4.2.0` with `delta-spark==4.4.1`, whose metadata
requires `pyspark>=4.0.1,<=4.2.0` (PyPI, 2026-12-05); 4.3.0 is outside that range. Java 21,
Python 3.13. Consequence: upgrade the two together.

## 2. Bronze batch identity
Context: reruns must not duplicate rows and republished years must be kept. Choice: batch id =
table, year and content hash; one atomic Delta append per file; skip a batch already present.
Consequence: safe for a single writer. Concurrent writers could both pass the check.

## 3. Independent row count
Context: a CSV parser can mis-split quoted or unusual text without an error. Choice: compare Spark's
count with Python's `csv` module before writing. Consequence: each file is parsed twice. On its
first real run the check failed on 2016; the cause was the counter using `splitlines()`, which
breaks on byte 0x85.

## 4. Mirror import
Context: some networks block data.gouv.fr. Choice: `import-drop` fills the landing zone from the
workflow's checkout and verifies every hash. Consequence: two ways into landing, one manifest format.
