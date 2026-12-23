import asyncio

from fastapi import Response
from sqlalchemy.exc import SQLAlchemyError

from app.api import health


class _Session:
    def __init__(self, error=None):
        self.error = error

    def __enter__(self):
        if self.error:
            raise self.error
        return self

    def __exit__(self, *_):
        return False

    def execute(self, _):
        return None


def test_healthy_while_the_database_answers(monkeypatch):
    monkeypatch.setattr(health, "SessionLocal", _Session)
    result = asyncio.run(health.health_check(Response()))
    assert (result.status, result.database) == ("healthy", "available")
    assert result.timestamp.tzinfo is not None


def test_a_monitor_sees_503_without_the_database(monkeypatch):
    monkeypatch.setattr(health, "SessionLocal", lambda: _Session(SQLAlchemyError("secret path")))
    response = Response()
    result = asyncio.run(health.health_check(response))
    assert response.status_code == 503
    assert "secret" not in result.model_dump_json()
