import asyncio
from datetime import datetime

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from starlette.requests import Request
from starlette.responses import Response

from app.access import accounts, guard
from app.access.accounts import SCREEN_DAYS, SHIFT, AccountError, AccountStore
from app.api import access
from app.main import app
from app.models.base import Base

GOOD = "correct horse battery"


class Clock:
    now = datetime(2026, 6, 1, 12)

    def __call__(self):
        return self.now


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def store(tmp_path, monkeypatch, clock):
    monkeypatch.setattr(accounts, "_N", 2**10)  # quick, for tests only
    engine = create_engine(
        f"sqlite:///{tmp_path / 'a.db'}", connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    made = AccountStore(sessionmaker(engine, expire_on_commit=False), clock)
    monkeypatch.setattr(access, "AccountStore", lambda: made)
    monkeypatch.setattr(guard, "AccountStore", lambda: made)
    monkeypatch.setattr(access, "throttle", guard.Throttle())
    return made


def ask(host="127.0.0.1:8080", client="127.0.0.1", token=None, scheme="http"):
    headers = [(b"host", host.encode())]
    if token:
        headers.append((b"cookie", f"{guard.COOKIE}={token}".encode()))
    return Request(
        {"type": "http", "method": "POST", "path": "/", "headers": headers, "query_string": b"",
         "client": (client, 5000), "scheme": scheme, "server": ("127.0.0.1", 8080)}
    )


def refused(code, work):
    with pytest.raises(HTTPException) as caught:
        asyncio.run(work)
    assert caught.value.status_code == code
    return caught.value.detail


def api_routes():
    """(path, methods, checks) for every route the program really answers."""

    found = [
        (
            route.path.removeprefix("/api/v1"),
            route.methods,
            [item.call for item in route.dependant.dependencies],
        )
        for included in app.routes
        if hasattr(included, "effective_route_contexts")
        for route in included.effective_route_contexts()
    ]
    assert len(found) > 25
    return found


def test_every_route_needs_a_sign_in_except_the_few_that_cannot():
    assert {path for path, _, checks in api_routes() if guard.signed_in not in checks} == {
        "/health", "/access/state", "/access/setup", "/access/sign-in", "/access/sign-out",
    }


def test_changing_things_needs_the_right_role():
    open_to_all = {
        path
        for path, methods, checks in api_routes()
        if methods & {"POST", "PUT", "PATCH", "DELETE"}
        and not any(call.__qualname__.startswith("needs") for call in checks)
    }
    # Testing a plan changes nothing, and everyone may change their own password.
    assert open_to_all == {
        "/plan/test", "/access/setup", "/access/sign-in", "/access/sign-out", "/access/password",
    }


def test_only_the_server_itself_can_make_the_first_administrator(store):
    new = access.NewAccount(username="Boss", name="The Boss", password=GOOD)
    for request in (
        ask(client="10.0.0.9"),
        ask(host="evil.example"),  # another site's name pointed at this computer
        ask(host="wgdss:8443", client="10.0.0.9"),
    ):
        refused(403, access.set_up(request, Response(), new))
    response = Response()
    made = asyncio.run(access.set_up(ask(), response, new))
    assert (made.username, made.role) == ("boss", "admin")
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie and "secure" not in cookie
    refused(422, access.set_up(ask(), Response(), new))
    assert len(store.all()) == 1


def test_the_cookie_is_encrypted_only_over_https(store):
    store.create_first_admin("boss", "Boss", GOOD)
    response = Response()
    body = access.Credentials(username="boss", password=GOOD)
    asyncio.run(access.sign_in(ask(scheme="https"), response, body))
    assert "secure" in response.headers["set-cookie"].lower()


def test_neither_passwords_nor_cookies_are_stored(store, tmp_path):
    store.create_first_admin("boss", "Boss", GOOD)
    token = store.sign_in("boss", GOOD)
    store.session_factory.kw["bind"].dispose()
    data = b"".join(path.read_bytes() for path in tmp_path.iterdir())
    assert GOOD.encode() not in data and token.encode() not in data


def test_guessing_is_slowed_down(store):
    store.create_first_admin("boss", "Boss", GOOD)
    wrong = access.Credentials(username="boss", password="wrong password")
    for _ in range(5):
        refused(401, access.sign_in(ask(), Response(), wrong))
    right = access.Credentials(username="boss", password=GOOD)
    assert "Try again in" in refused(429, access.sign_in(ask(), Response(), right))
    # Someone else's guesses do not lock out a different computer.
    assert asyncio.run(access.sign_in(ask(client="10.0.0.5"), Response(), right)).role == "admin"


def test_a_blocked_computer_is_let_in_again_later():
    now = [0.0]
    throttle = guard.Throttle(clock=lambda: now[0])
    for _ in range(5):
        throttle.failed("pc", "boss")
    assert throttle.wait_minutes("pc", "BOSS ") == 15
    assert throttle.wait_minutes("pc", "other") == 0
    now[0] = 15 * 60
    assert throttle.wait_minutes("pc", "boss") == 0
    for number in range(30):
        throttle.failed("pc", f"user{number}")
    assert throttle.wait_minutes("pc", "new") > 0


def test_after_a_shift_a_screen_can_only_look(store, clock):
    account = store.create_first_admin("boss", "Boss", GOOD)
    token = store.sign_in("boss", GOOD)
    admin = guard.needs("admin")
    assert asyncio.run(admin(store.find(token))).id == account.id
    clock.now += SHIFT
    person = store.find(token)
    assert (person.role, person.allowed) == ("admin", "viewer")
    assert "password again" in refused(403, admin(person))
    assert "Only an engineer" not in refused(403, guard.needs("engineer")(person))
    clock.now += SCREEN_DAYS - SHIFT
    assert store.find(token) is None


def test_a_viewer_cannot_share_plans_or_change_settings(store):
    store.create_first_admin("boss", "Boss", GOOD)
    store.create("wall", "Wall screen", "viewer", GOOD, "Boss")
    person = store.find(store.sign_in("wall", GOOD))
    for role in ("engineer", "admin"):
        assert "Only an" in refused(403, guard.needs(role)(person))


def test_switching_off_or_a_new_password_ends_sign_ins_at_once(store):
    store.create_first_admin("boss", "Boss", GOOD)
    other = store.create("eng", "Engineer", "engineer", GOOD, "Boss")
    first, second = store.sign_in("eng", GOOD), store.sign_in("eng", GOOD)
    kept = store.find(second).token_hash
    store.change(other.id, "Engineer", password="another password", keep=kept)
    assert store.find(first) is None and store.find(second) is not None
    store.change(other.id, "Boss", active=False)
    assert store.find(second) is None
    assert store.sign_in("eng", "another password") is None


def test_there_is_always_an_administrator(store):
    boss = store.create_first_admin("boss", "Boss", GOOD)
    for change in ({"role": "viewer"}, {"active": False}):
        with pytest.raises(AccountError, match="at least one administrator"):
            store.change(boss.id, "Boss", **change)
    assert store.any_admin()


@pytest.mark.parametrize("password", ["short", "aaaaaaaaaaaa", "boss-password-1"])
def test_weak_passwords_are_refused(store, password):
    with pytest.raises(AccountError):
        store.create_first_admin("boss", "Boss", password)
    assert store.all() == []


def test_what_people_change_is_written_down(store):
    boss = store.create_first_admin("boss", "Boss", GOOD)
    store.create("eng", "Engineer", "engineer", GOOD, "Boss")
    store.change(boss.id, "Boss", password="a new password")
    texts = [row.what for row in store.activity()]
    assert texts[:2] == ["Changed the password of boss", "Added eng as engineer"]
    assert not any("a new password" in text for text in texts)


def test_an_open_stream_ends_when_the_sign_in_ends(store):
    account = store.create_first_admin("boss", "Boss", GOOD)
    store.create("two", "Second", "admin", GOOD, "Boss")
    token = store.sign_in("boss", GOOD)

    async def picture():
        for number in range(5):
            if number == 2:
                store.change(account.id, "Second", active=False)
            yield f"{number}"

    async def watch():
        return [text async for text in guard.while_signed_in(picture(), token, 0)]

    assert asyncio.run(watch()) == ["0", "1", "event: signed_out\ndata: {}\n\n"]


def test_a_changed_password_needs_the_old_one(store):
    store.create_first_admin("boss", "Boss", GOOD)
    person = store.find(store.sign_in("boss", GOOD))
    wrong = access.PasswordChange(old="not the password", new="something else")
    refused(403, access.change_password(ask(), person, wrong))
    right = access.PasswordChange(old=GOOD, new="something else")
    asyncio.run(access.change_password(ask(), person, right))
    assert store.sign_in("boss", GOOD) is None
    assert store.sign_in("boss", "something else")
