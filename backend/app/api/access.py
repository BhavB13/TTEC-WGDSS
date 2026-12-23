"""Signing in, the first administrator, and accounts."""

from __future__ import annotations

import asyncio
from datetime import datetime

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from app.access.accounts import SCREEN_DAYS, AccountError, AccountStore, Person
from app.access.guard import COOKIE, Admin, SignedIn, Throttle, on_this_computer
from app.telemetry.clock import to_local

public = APIRouter(prefix="/access")
router = APIRouter(prefix="/access")
throttle = Throttle()
# Each password check takes 64 MB, so only a few run at a time.
_checks = asyncio.Semaphore(3)


class Me(BaseModel):
    username: str
    name: str
    role: str
    allowed: str = Field(description="Falls back to viewer until the password is given again")


class AccessState(BaseModel):
    setup_needed: bool
    # The first administrator can only be made on the server itself.
    setup_here: bool
    person: Me | None


class Credentials(BaseModel):
    username: str = Field(max_length=100)
    password: str = Field(max_length=200)


class NewAccount(Credentials):
    name: str = Field(max_length=100)


class NewPerson(NewAccount):
    role: str


class AccountChange(BaseModel):
    role: str | None = None
    active: bool | None = None
    password: str | None = Field(None, max_length=200)


class PasswordChange(BaseModel):
    old: str = Field(max_length=200)
    new: str = Field(max_length=200)


class AccountView(BaseModel):
    id: int
    username: str
    name: str
    role: str
    active: bool


class ActivityView(BaseModel):
    at: datetime
    who: str
    what: str


def _me(person: Person) -> Me:
    return Me(
        username=person.username, name=person.name, role=person.role, allowed=person.allowed
    )


@public.get("/state", response_model=AccessState)
async def get_state(request: Request) -> AccessState:
    token, store = request.cookies.get(COOKIE), AccountStore()
    person = await asyncio.to_thread(store.find, token) if token else None
    empty = person is None and not await asyncio.to_thread(store.all)
    return AccessState(
        setup_needed=empty,
        setup_here=empty and on_this_computer(request),
        person=_me(person) if person else None,
    )


@public.post("/setup", response_model=Me)
async def set_up(request: Request, response: Response, account: NewAccount) -> Me:
    """Make the first administrator and sign them in."""

    if not on_this_computer(request):
        raise HTTPException(403, "Set up WGDSS on the computer it is installed on")
    async with _checks:
        await _do(
            AccountStore().create_first_admin, account.username, account.name, account.password
        )
    return await _sign_in(request, response, account)


@public.post("/sign-in", response_model=Me)
async def sign_in(request: Request, response: Response, account: Credentials) -> Me:
    return await _sign_in(request, response, account)


async def _sign_in(request: Request, response: Response, account: Credentials) -> Me:
    computer, store = request.client.host if request.client else "", AccountStore()
    async with _checks:
        await _check_wait(computer, account.username)
        token = await asyncio.to_thread(store.sign_in, account.username, account.password)
        if token is None:
            throttle.failed(computer, account.username)
            raise HTTPException(401, "The user name or password is wrong")
    throttle.worked(computer, account.username)
    old = request.cookies.get(COOKIE)
    if old:
        await asyncio.to_thread(store.sign_out, old)
    response.set_cookie(
        COOKIE,
        token,
        max_age=int(SCREEN_DAYS.total_seconds()),
        httponly=True,
        samesite="strict",
        secure=request.url.scheme == "https",
    )
    return _me(await asyncio.to_thread(store.find, token))


async def _check_wait(computer: str, username: str) -> None:
    minutes = throttle.wait_minutes(computer, username)
    if minutes:
        raise HTTPException(429, f"Too many wrong passwords. Try again in {minutes} min")


@public.post("/sign-out", status_code=204)
async def sign_out(request: Request, response: Response) -> None:
    token = request.cookies.get(COOKIE)
    if token:
        await asyncio.to_thread(AccountStore().sign_out, token)
    response.delete_cookie(COOKIE)


@router.post("/password", status_code=204)
async def change_password(request: Request, person: SignedIn, change: PasswordChange) -> None:
    computer, store = request.client.host if request.client else "", AccountStore()
    async with _checks:
        await _check_wait(computer, person.username)
        if not await asyncio.to_thread(store.right_password, person.id, change.old):
            throttle.failed(computer, person.username)
            raise HTTPException(403, "Your current password is wrong")
        await _do(
            store.change, person.id, person.name, password=change.new, keep=person.token_hash
        )


@router.get("/accounts", response_model=list[AccountView])
async def get_accounts(person: Admin) -> list[AccountView]:
    return [
        AccountView.model_validate(item, from_attributes=True)
        for item in await asyncio.to_thread(AccountStore().all)
    ]


@router.post("/accounts", response_model=AccountView)
async def add_account(person: Admin, new: NewPerson) -> AccountView:
    async with _checks:
        made = await _do(
            AccountStore().create, new.username, new.name, new.role, new.password, person.name
        )
    return AccountView.model_validate(made, from_attributes=True)


@router.patch("/accounts/{account_id}", response_model=AccountView)
async def change_account(person: Admin, account_id: int, change: AccountChange) -> AccountView:
    async with _checks:
        changed = await _do(
            AccountStore().change,
            account_id,
            person.name,
            role=change.role,
            active=change.active,
            password=change.password,
            keep=person.token_hash if account_id == person.id else None,
        )
    return AccountView.model_validate(changed, from_attributes=True)


@router.get("/activity", response_model=list[ActivityView])
async def get_activity(person: Admin) -> list[ActivityView]:
    return [
        ActivityView(at=to_local(row.at), who=row.who, what=row.what)
        for row in await asyncio.to_thread(AccountStore().activity)
    ]


async def _do(action, *args, **kwargs):
    try:
        return await asyncio.to_thread(action, *args, **kwargs)
    except AccountError as exc:
        raise HTTPException(422, str(exc)) from exc
