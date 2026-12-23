import pytest
import requests

from app.core.config import settings
from app.services import map_service
from app.services.map_service import MapService, MapUnavailable


class Answer:
    def __init__(self, content=b"picture", status=200, kind="image/png", body=None):
        self.content, self.status_code, self.headers = content, status, {"Content-Type": kind}
        self.body = body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError("https://example/?apikey=secret")

    def json(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.closed = True

    def iter_content(self, size):
        for start in range(0, len(self.content), size):
            self.sent = start + size
            yield self.content[start : start + size]


class Net:
    def __init__(self):
        self.answer, self.calls, self.now = Answer(), [], 0.0

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


@pytest.fixture
def net():
    return Net()


@pytest.fixture
def maps(net):
    return MapService(net.get, lambda: net.now)


def test_every_screen_shares_one_download(maps, net):
    for _ in range(3):
        assert maps.tile("cloud", 6, 21, 30)[1] == b"picture"
    assert len(net.calls) == 1
    assert net.calls[0][0].endswith("/6/30/21.png")  # NASA puts the row first
    net.now = 601
    maps.tile("cloud", 6, 21, 30)
    assert len(net.calls) == 2


@pytest.mark.parametrize(
    "tile", [("other", 1, 0, 0), ("cloud", 7, 0, 0), ("street", 2, 4, 0), ("street", 2, 0, -1)]
)
def test_only_known_pictures_can_be_asked_for(maps, net, tile):
    with pytest.raises(KeyError):
        maps.tile(*tile)
    assert net.calls == []


def test_an_outage_keeps_the_base_map_but_never_old_cloud(maps, net):
    maps.tile("street", 1, 0, 0)
    maps.tile("cloud", 1, 0, 0)
    net.answer, net.now = requests.ConnectionError(), 8 * 86_400
    assert maps.tile("street", 1, 0, 0)[1] == b"picture"
    with pytest.raises(MapUnavailable):
        maps.tile("cloud", 1, 0, 0)
    before = len(net.calls)
    with pytest.raises(MapUnavailable):  # and it does not try again for every picture
        maps.tile("cloud", 1, 1, 0)
    assert len(net.calls) == before


def test_pages_and_oversized_files_are_not_passed_on(maps, net):
    for answer in (Answer(kind="text/html"), Answer(status=404), Answer(content=b"x" * 2_000_001)):
        net.answer = answer
        with pytest.raises(MapUnavailable):
            maps.tile("rain", 1, 0, 0)


def test_a_huge_answer_is_dropped_while_it_arrives(maps, net):
    net.answer = Answer(content=b"x" * 50_000_000)
    with pytest.raises(MapUnavailable):
        maps.tile("rain", 1, 0, 0)
    assert net.answer.sent < 2_100_000 and net.answer.closed


def test_memory_is_limited(maps, monkeypatch):
    monkeypatch.setattr(map_service, "CACHE_BYTES", 20)
    for x in range(4):
        maps.tile("street", 2, x, 0)
    assert len(maps._tiles) == 2 and maps._size == 14


def test_wind_is_shared_and_never_logs_the_key(maps, net, monkeypatch, caplog):
    monkeypatch.setattr(settings, "OPEN_METEO_API_KEY", "secret")
    net.answer = Answer(status=500)
    with pytest.raises(MapUnavailable):
        maps.wind()
    assert "secret" not in caplog.text
    net.now = 31
    place = {"latitude": 10.0, "longitude": -61.0}
    good = {"wind_speed_10m": 12, "wind_direction_10m": 80}
    empty = {"wind_speed_10m": None, "wind_direction_10m": None}
    net.answer = Answer(body=[{**place, "current": good}, {**place, "current": empty}])
    assert maps.wind() == [{**place, "speed_kmh": 12.0, "from_degrees": 80.0}]
    calls = len(net.calls)
    maps.wind()
    assert len(net.calls) == calls and net.calls[-1][1]["params"]["apikey"] == "secret"
