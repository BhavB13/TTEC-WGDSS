"""Availability-gated lookup for as-of feature construction.

Feature values must only ever be read from source rows that had finalized by
the moment the forecast was issued. That rule was previously a convention:
each helper received a plain hour-keyed ``dict`` and was expected to remember
to check ``available_at`` itself. Two defects of exactly that shape were found
in review, the second of them in code written after the first was fixed, so
the convention is not sufficient.

`AsOfLookup` makes the rule structural. It owns the cutoff, admits entries only
when their availability is at or before it, and exposes ``value_at`` rather
than ``get``. A raw ``dict`` therefore cannot be substituted for it: the call
fails immediately with `AttributeError` instead of silently returning
unavailable data.

Two construction modes:

``at``
    One fixed cutoff. Used by inference paths, which build a single feature row
    for one issue time.

``rolling``
    A cutoff that advances monotonically. Used by the training path, which
    walks issue hours in order. Entries are admitted in availability order as
    the cutoff moves, which keeps the whole build O(n log n) rather than
    rebuilding a filtered map per row.
"""

from __future__ import annotations

from datetime import datetime
from typing import Callable, Generic, Iterable, TypeVar

T = TypeVar("T")


class AsOfLookup(Generic[T]):
    """Hour-keyed source lookup restricted to what was available by a cutoff."""

    __slots__ = (
        "_entries",
        "_cutoff",
        "_pending",
        "_cursor",
        "_observed_at",
        "_available_at",
        "_order_at",
        "_withheld",
    )

    def __init__(
        self,
        items: Iterable[T],
        *,
        observed_at: Callable[[T], datetime],
        available_at: Callable[[T], datetime],
        order_at: Callable[[T], datetime] | None = None,
        cutoff: datetime | None = None,
    ) -> None:
        self._observed_at = observed_at
        self._available_at = available_at
        self._order_at = order_at or observed_at
        # Availability order is the admission order. Sorting once here is what
        # allows the rolling cutoff to advance without rescanning.
        self._pending = sorted(items, key=available_at)
        self._cursor = 0
        self._entries: dict[datetime, T] = {}
        self._cutoff: datetime | None = None
        self._withheld = 0
        if cutoff is not None:
            self.advance_to(cutoff)

    @classmethod
    def at(
        cls,
        items: Iterable[T],
        *,
        cutoff: datetime,
        observed_at: Callable[[T], datetime],
        available_at: Callable[[T], datetime],
        order_at: Callable[[T], datetime] | None = None,
    ) -> "AsOfLookup[T]":
        """Build a lookup fixed at one cutoff."""
        return cls(
            items,
            observed_at=observed_at,
            available_at=available_at,
            order_at=order_at,
            cutoff=cutoff,
        )

    @classmethod
    def rolling(
        cls,
        items: Iterable[T],
        *,
        observed_at: Callable[[T], datetime],
        available_at: Callable[[T], datetime],
        order_at: Callable[[T], datetime] | None = None,
    ) -> "AsOfLookup[T]":
        """Build a lookup whose cutoff is advanced by the caller."""
        return cls(
            items,
            observed_at=observed_at,
            available_at=available_at,
            order_at=order_at,
        )

    def advance_to(self, cutoff: datetime) -> None:
        """Admit every entry that had finalized by ``cutoff``.

        The cutoff may only move forward. Moving it backwards would silently
        leave already-admitted entries in place and report a cutoff the lookup
        does not actually honour.
        """
        if self._cutoff is not None and cutoff < self._cutoff:
            raise ValueError(
                "AsOfLookup cutoff cannot move backwards: "
                f"{self._cutoff.isoformat()} -> {cutoff.isoformat()}"
            )
        while (
            self._cursor < len(self._pending)
            and self._available_at(self._pending[self._cursor]) <= cutoff
        ):
            candidate = self._pending[self._cursor]
            key = self._observed_at(candidate)
            existing = self._entries.get(key)
            # Several source rows can share one observation hour. Keep the
            # latest observation for that hour, which reproduces the result of
            # filtering the full set and rebuilding the map.
            if existing is None or self._order_at(candidate) >= self._order_at(existing):
                self._entries[key] = candidate
            self._cursor += 1
        self._cutoff = cutoff
        self._withheld = len(self._pending) - self._cursor

    def value_at(self, timestamp: datetime) -> T | None:
        """Return the entry observed at ``timestamp``, if it was available.

        Deliberately not named ``get``: a plain dict must not be usable in
        place of this type.
        """
        if self._cutoff is None:
            raise ValueError(
                "AsOfLookup has no cutoff. Build it with `at(...)` or call "
                "`advance_to(...)` before reading feature values."
            )
        return self._entries.get(timestamp)

    @property
    def cutoff(self) -> datetime | None:
        return self._cutoff

    @property
    def withheld(self) -> int:
        """Entries not yet available at the current cutoff."""
        return self._withheld

    @property
    def available_count(self) -> int:
        return len(self._entries)

    def __len__(self) -> int:
        return len(self._entries)
