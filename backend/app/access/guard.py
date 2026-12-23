"""Decides who may call what. Every route needs a sign-in unless listed in the router."""

from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import Depends, HTTPException, Request

from app.access.accounts import ADMIN, ENGINEER, ROLES, AccountStore, Person

COOKIE = "wgdss_session"
RECHECK_SECONDS = 30


async def signed_in(request: Request) -> Person:
    token = request.cookies.get(COOKIE)
    person = await asyncio.to_thread(AccountStore().find, token) if token else None
    if person is None:
        raise HTTPException(401, "Sign in to WGDSS first")
    return person


def needs(role: str):
    async def check(person: Annotated[Person, Depends(signed_in)]) -> Person:
        if ROLES.index(person.role) < ROLES.index(role):
            raise HTTPException(403, f"Only an {role} can do that")
        if ROLES.index(person.allowed) < ROLES.index(role):
            raise HTTPException(403, "Enter your password again to do that")
        return person

    return check


SignedIn = Annotated[Person, Depends(signed_in)]
Engineer = Annotated[Person, Depends(needs(ENGINEER))]
Admin = Annotated[Person, Depends(needs(ADMIN))]


def on_this_computer(request: Request) -> bool:
    """Whether the browser runs on the server itself.

    The Host check stops another web site from pointing its own name here.
    """
    host = urlsplit(f"//{request.headers.get('host', '')}").hostname
    client = request.client.host if request.client else ""
    return client in ("127.0.0.1", "::1") and host in ("127.0.0.1", "localhost", "::1")


async def while_signed_in(
    messages: AsyncIterator[str], token: str, recheck_seconds: float = RECHECK_SECONDS
) -> AsyncIterator[str]:
    """Ends an open stream soon after its sign-in ends."""

    checked = time.monotonic()
    async for message in messages:
        if time.monotonic() - checked >= recheck_seconds:
            if await asyncio.to_thread(AccountStore().find, token) is None:
                yield "event: signed_out\ndata: {}\n\n"
                return
            checked = time.monotonic()
        yield message


class Throttle:
    """Slows down password guessing from one computer."""

    WINDOW = 15 * 60

    def __init__(self, per_name: int = 5, per_computer: int = 30, clock=time.monotonic) -> None:
        self.limits = {"name": per_name, "computer": per_computer}
        self.clock = clock
        self._failed: dict[tuple[str, ...], list[float]] = {}

    def _keys(self, computer: str, username: str):
        yield "name", ("name", computer, username.strip().lower())
        yield "computer", ("computer", computer)

    def wait_minutes(self, computer: str, username: str) -> int:
        now, wait = self.clock(), 0.0
        for kind, key in self._keys(computer, username):
            recent = [at for at in self._failed.get(key, ()) if now - at < self.WINDOW]
            if len(recent) >= self.limits[kind]:
                wait = max(wait, recent[-self.limits[kind]] + self.WINDOW - now)
        return int(-(-wait // 60))

    def failed(self, computer: str, username: str) -> None:
        now = self.clock()
        if len(self._failed) > 10_000:
            self._failed = {
                key: times for key, times in self._failed.items() if now - times[-1] < self.WINDOW
            }
        for _, key in self._keys(computer, username):
            self._failed[key] = [*self._failed.get(key, [])[-99:], now]

    def worked(self, computer: str, username: str) -> None:
        self._failed.pop(("name", computer, username.strip().lower()), None)
