from datetime import datetime

import pytest
import requests

from app.core.config import Settings
from app.telemetry.client import ScadaApiClient, ScadaApiError

START, END = datetime(2026, 6, 1, 12), datetime(2026, 6, 1, 13)


def config(**values):
    base = dict(SCADA_API_URL="https://scada.example/readings", SCADA_API_AUTH_MODE="none")
    return Settings(_env_file=None, **{**base, **values})


class FakeResponse:
    def __init__(self, body: bytes, status: int = 200):
        self.body, self.status_code, self.headers = body, status, {}

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def iter_content(self, _size):
        yield self.body


class FakeSession:
    def __init__(self, *responses):
        self.responses, self.calls, self.trust_env = list(responses), [], True

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def fetch(session, **values):
    return ScadaApiClient(config(**values), session).fetch(["A"], START, END)


def test_reads_pages_and_normalises_times():
    session = FakeSession(
        FakeResponse(b'{"readings":[{"tag":"A","timestamp":"2026-06-01T08:00:00","value":"10.5",'
                     b'"quality":"Good","unit":"MW"}],"next_cursor":"2"}'),
        FakeResponse(b'{"readings":[{"tag":"A","timestamp":"2026-06-01T12:01:00Z","value":11},'
                     b'{"tag":"A","timestamp":1780315320,"value":12},'
                     b'{"tag":"A","timestamp":1780315380000,"value":null}]}'),
    )
    batch = fetch(session)
    # Local 08:00 in Trinidad is 12:00 UTC.
    assert [item.observed_at.minute for item in batch.readings] == [0, 1, 2, 3]
    assert {item.observed_at.hour for item in batch.readings} == {12}
    assert [item.value for item in batch.readings] == [10.5, 11, 12, None]
    assert session.calls[1][1]["params"]["cursor"] == "2"


def test_malformed_records_are_counted_not_hidden():
    body = (b'{"readings":["x",{"tag":"A"},{"tag":"","timestamp":"2026-06-01T12:00:00Z"},'
            b'{"tag":"A","timestamp":"yesterday"},'
            b'{"tag":"A","timestamp":"2026-06-01T12:00:00Z","value":"NaN"}]}')
    batch = fetch(FakeSession(FakeResponse(body)))
    assert batch.malformed == 4
    assert batch.readings[0].value is None
    assert batch.readings[0].raw_value == "NaN"


def test_layout_can_be_remapped():
    session = FakeSession(FakeResponse(b'{"data":{"rows":[{"name":"A","t":"2026-06-01T12:00:00Z","v":{"num":7}}]}}'))
    batch = fetch(
        session,
        SCADA_API_RECORDS_PATH="data.rows",
        SCADA_API_FIELD_TAG="name",
        SCADA_API_FIELD_TIME="t",
        SCADA_API_FIELD_VALUE="v.num",
        SCADA_API_NEXT_CURSOR_PATH="",
    )
    assert batch.readings[0].value == 7


@pytest.mark.parametrize(
    "response",
    [
        FakeResponse(b"", 302),
        FakeResponse(b"", 401),
        FakeResponse(b"<html>"),
        FakeResponse(b'{"other":[]}'),
        requests.ConnectionError("https://scada.example/readings?key=SECRET"),
    ],
)
def test_failures_are_reported_without_leaking_details(response):
    with pytest.raises(ScadaApiError) as error:
        fetch(FakeSession(response), SCADA_API_AUTH_MODE="bearer", SCADA_API_TOKEN="SECRET")
    assert "SECRET" not in str(error.value)
    assert error.value.__cause__ is None


def test_repeated_cursor_cannot_loop_forever():
    page = b'{"readings":[],"next_cursor":"1"}'
    with pytest.raises(ScadaApiError, match="repeated"):
        fetch(FakeSession(FakeResponse(page), FakeResponse(page)))


def test_redirects_proxies_and_tls_are_locked_down():
    session = FakeSession(FakeResponse(b'{"readings":[]}'))
    fetch(session, SCADA_API_AUTH_MODE="bearer", SCADA_API_TOKEN="t")
    options = session.calls[0][1]
    assert options["allow_redirects"] is False
    assert options["verify"] is True
    assert options["headers"]["Authorization"] == "Bearer t"
    assert session.trust_env is False


@pytest.mark.parametrize(
    "values",
    [
        {"SCADA_API_URL": ""},
        {"SCADA_API_URL": "http://scada.example/x"},
        {"SCADA_API_URL": "https://user:pass@scada.example/x"},
        {"SCADA_API_AUTH_MODE": "bearer"},
        {"SCADA_API_AUTH_MODE": "magic"},
        {"SCADA_API_CA_CERT_PATH": "missing.pem"},
    ],
)
def test_unsafe_or_incomplete_settings_are_refused(values):
    with pytest.raises(ScadaApiError):
        ScadaApiClient(config(**values))


def test_client_has_no_way_to_write():
    names = {name.lower() for name in dir(ScadaApiClient)}
    assert not names & {"post", "put", "patch", "delete", "write", "command", "acknowledge"}
