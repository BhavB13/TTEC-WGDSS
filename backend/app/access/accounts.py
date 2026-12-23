"""People, passwords and signed-in browsers."""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import delete, func, select

from app.database.session import SessionLocal
from app.models.accounts import Account, Activity, SignIn
from app.telemetry.clock import utc_now

VIEWER, ENGINEER, ADMIN = ROLES = ("viewer", "engineer", "admin")
# A screen may show the picture for a month. Sharing plans and changing settings
# need the password again after one long shift, so an unattended screen cannot.
SCREEN_DAYS = timedelta(days=30)
SHIFT = timedelta(hours=14)
MIN_PASSWORD = 10
MAX_PASSWORD = 200

# scrypt work factors: about 64 MB and a tenth of a second for each try.
_N, _R, _P = 2**16, 8, 1


class AccountError(ValueError):
    """The request cannot be done. The message is for the person asking."""


@dataclass(frozen=True)
class Person:
    id: int
    username: str
    name: str
    role: str
    # What this browser may do now: only viewing once the shift is over.
    allowed: str
    token_hash: str

    @property
    def password_needed(self) -> bool:
        return self.allowed != self.role


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return "$".join(
        ("scrypt", str(_N), str(_R), str(_P), _text(salt), _text(_derive(password, salt, _N, _R, _P)))
    )


def password_matches(password: str, stored: str) -> bool:
    _, n, r, p, salt, key = stored.split("$")
    found = _derive(password, base64.b64decode(salt), int(n), int(r), int(p))
    return hmac.compare_digest(found, base64.b64decode(key))


def _derive(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(
        password.encode(), salt=salt, n=n, r=r, p=p, dklen=32, maxmem=256 * n * r
    )


def _text(data: bytes) -> str:
    return base64.b64encode(data).decode()


# Checked when the user name is unknown, so both cases take equally long.
_NOBODY = hash_password(secrets.token_hex())


class AccountStore:
    # Setup and the last-administrator rule look first, then write.
    _changing = threading.RLock()

    def __init__(self, session_factory=SessionLocal, clock: Callable[[], datetime] = utc_now):
        self.session_factory = session_factory
        self.clock = clock

    def any_admin(self) -> bool:
        with self.session_factory() as session:
            return self._admins(session) > 0

    @staticmethod
    def _admins(session) -> int:
        return session.scalar(
            select(func.count()).where(Account.role == ADMIN, Account.active.is_(True))
        )

    def all(self) -> list[Account]:
        with self.session_factory() as session:
            return list(session.scalars(select(Account).order_by(Account.username)))

    def create_first_admin(self, username: str, name: str, password: str) -> Account:
        with self._changing:
            if self.all():
                raise AccountError("WGDSS already has an administrator")
            return self.create(username, name, ADMIN, password, who=name)

    def create(self, username: str, name: str, role: str, password: str, who: str) -> Account:
        username, name = _username(username), _name(name)
        _check(role in ROLES, "Unknown role")
        _check_password(password, username)
        hashed = hash_password(password)
        with self._changing, self.session_factory() as session:
            _check(
                session.scalar(select(Account.id).where(Account.username == username)) is None,
                "That user name is taken",
            )
            account = Account(
                username=username,
                name=name,
                role=role,
                password_hash=hashed,
                active=True,
                created_at=self.clock(),
            )
            session.add(account)
            self._note(session, who, f"Added {username} as {role}")
            session.commit()
            return account

    def change(
        self,
        account_id: int,
        who: str,
        role: str | None = None,
        active: bool | None = None,
        password: str | None = None,
        keep: str | None = None,
    ) -> Account:
        """Change an account. ``keep`` is the one browser that stays signed in."""

        with self._changing, self.session_factory() as session:
            account = session.get(Account, account_id)
            _check(account is not None, "There is no such account")
            done = []
            if role is not None and role != account.role:
                _check(role in ROLES, "Unknown role")
                account.role = role
                done.append(f"Made {account.username} {role}")
            if active is not None and active != account.active:
                account.active = active
                done.append(f"Switched {account.username} {'on' if active else 'off'}")
            if password is not None:
                _check_password(password, account.username)
                account.password_hash = hash_password(password)
                done.append(f"Changed the password of {account.username}")
            session.flush()
            _check(self._admins(session) > 0, "WGDSS needs at least one administrator")
            if password is not None or not account.active:
                session.execute(
                    delete(SignIn).where(
                        SignIn.account_id == account.id, SignIn.token_hash != (keep or "")
                    )
                )
            for text in done:
                self._note(session, who, text)
            session.commit()
            return account

    def sign_in(self, username: str, password: str) -> str | None:
        """Return a new cookie value, or None when the name or password is wrong."""

        now = self.clock()
        with self.session_factory() as session:
            account = session.scalar(
                select(Account).where(Account.username == username.strip().lower())
            )
            good = password_matches(password, account.password_hash if account else _NOBODY)
            if not good or account is None or not account.active:
                return None
            token = secrets.token_urlsafe(32)
            session.execute(delete(SignIn).where(SignIn.signed_in_at < now - SCREEN_DAYS))
            session.add(SignIn(token_hash=_hash(token), account_id=account.id, signed_in_at=now))
            self._note(session, account.name, "Signed in")
            session.commit()
            return token

    def find(self, token: str) -> Person | None:
        with self.session_factory() as session:
            row = session.execute(
                select(SignIn, Account)
                .join(Account, Account.id == SignIn.account_id)
                .where(SignIn.token_hash == _hash(token), Account.active.is_(True))
            ).first()
        if row is None:
            return None
        signed_in, account = row
        age = self.clock() - signed_in.signed_in_at
        if age >= SCREEN_DAYS:
            return None
        return Person(
            id=account.id,
            username=account.username,
            name=account.name,
            role=account.role,
            allowed=account.role if age < SHIFT else VIEWER,
            token_hash=signed_in.token_hash,
        )

    def right_password(self, account_id: int, password: str) -> bool:
        with self.session_factory() as session:
            return password_matches(password, session.get(Account, account_id).password_hash)

    def sign_out(self, token: str) -> None:
        with self.session_factory() as session:
            session.execute(delete(SignIn).where(SignIn.token_hash == _hash(token)))
            session.commit()

    def note(self, who: str, what: str) -> None:
        with self.session_factory() as session:
            self._note(session, who, what)
            session.commit()

    def _note(self, session, who: str, what: str) -> None:
        session.add(Activity(at=self.clock(), who=who, what=what[:300]))

    def activity(self, count: int = 100) -> list[Activity]:
        with self.session_factory() as session:
            return list(session.scalars(select(Activity).order_by(Activity.id.desc()).limit(count)))


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _check(good: bool, problem: str) -> None:
    if not good:
        raise AccountError(problem)


def _username(text: str) -> str:
    text = text.strip().lower()
    _check(
        re.fullmatch(r"[a-z0-9][a-z0-9._-]{1,49}", text) is not None,
        "Use 2 to 50 letters, digits, dots or dashes for the user name",
    )
    return text


def _name(text: str) -> str:
    text = " ".join(text.split())
    _check(0 < len(text) <= 80, "Enter a name of up to 80 characters")
    return text


def _check_password(password: str, username: str) -> None:
    _check(
        MIN_PASSWORD <= len(password) <= MAX_PASSWORD,
        f"Use at least {MIN_PASSWORD} characters for the password",
    )
    _check(username not in password.lower(), "The password must not contain the user name")
    _check(len(set(password)) >= 5, "That password is too simple")
