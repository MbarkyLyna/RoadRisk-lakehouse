"""Unit tests. All inputs here are hand-written fixtures, never source data."""

import hashlib

import httpx
import pytest

from roadrisk.bronze.load import count_records, detect_dialect
from roadrisk.config.settings import Settings
from roadrisk.ingestion import manifest
from roadrisk.ingestion.download import IngestionError, fetch, sync


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Caract_2024.csv", ("caracteristiques", 2024)),
        ("carcteristiques-2021.csv", ("caracteristiques", 2021)),
        ("usagers_2005.csv", ("usagers", 2005)),
        ("vehicules-immatricules-baac-2022.csv", None),
        ("description-des-bases.pdf", None),
    ],
)
def test_classify(title, expected):
    assert manifest.classify(title) == expected


@pytest.mark.parametrize("delimiter", [",", ";", "\t"])
def test_detect_delimiter_and_count(delimiter):
    content = delimiter.join(["a", "b"]).encode() + b"\n1" + delimiter.encode() + b"2\n\n"
    dialect = detect_dialect(content)
    assert dialect.delimiter == delimiter
    assert count_records(content, dialect) == 1


def test_detect_latin1():
    assert detect_dialect("a,b\né,1\n".encode("latin-1")).encoding == "ISO-8859-1"


def test_count_ignores_next_line_character():
    content = b"a,b\n1,x\x85y\n\xe9,2\n"
    assert count_records(content, detect_dialect(content)) == 2


def test_unknown_delimiter_fails():
    with pytest.raises(ValueError, match="delimiter"):
        detect_dialect(b"onlyonecolumn\n1\n")


def server(state):
    def handle(request):
        if request.url.path.endswith("/ds/"):
            resource = {
                "id": "r1",
                "title": "usagers-2019.csv",
                "url": "https://x.test/f",
                "last_modified": state["modified"],
                "checksum": {"type": "sha1", "value": hashlib.sha1(state["body"]).hexdigest()},
            }
            return httpx.Response(200, json={"resources": [resource]})
        return httpx.Response(200, content=state["body"])

    return httpx.Client(transport=httpx.MockTransport(handle))


def test_sync_detects_republication(tmp_path):
    settings = Settings(
        landing_dir=str(tmp_path), datagouv_api="https://x.test", accidents_dataset="ds"
    )
    state = {"modified": "2020-01-01", "body": b"a;b\n1;2\n"}
    with server(state) as client:
        assert len(sync(settings, client)) == 1
        assert sync(settings, client) == []
        state["modified"] = "2021-01-01"  # same bytes: no new batch
        assert sync(settings, client) == []
        state["body"] = b"a;b\n1;3\n"
        state["modified"] = "2022-01-01"
        assert len(sync(settings, client)) == 1
    assert len(manifest.load(tmp_path)) == 2


def test_fetch_retries_then_succeeds():
    calls = []

    def handle(request):
        calls.append(1)
        return httpx.Response(503 if len(calls) < 3 else 200, content=b"ok")

    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        assert fetch(client, "https://x.test", 4, sleep=lambda _: None) == b"ok"
    assert len(calls) == 3


def test_fetch_does_not_retry_404():
    calls = []

    def handle(request):
        calls.append(1)
        return httpx.Response(404)

    with (
        httpx.Client(transport=httpx.MockTransport(handle)) as client,
        pytest.raises(IngestionError),
    ):
        fetch(client, "https://x.test", 4, sleep=lambda _: None)
    assert len(calls) == 1
