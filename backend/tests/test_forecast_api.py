from app.api import forecast as api
from app.forecasting.registry import ModelRegistry
from app.main import app


def test_without_a_model_the_reason_is_given(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "registry", ModelRegistry(tmp_path))
    model = api._model()
    assert model.available is False
    assert "trained" in model.reason


def test_routes_are_published():
    paths = app.openapi()["paths"]
    for path in ("accuracy", "model"):
        assert f"/api/v1/forecast/{path}" in paths
    days = paths["/api/v1/forecast/accuracy"]["get"]["parameters"][0]["schema"]
    assert (days["minimum"], days["maximum"]) == (1, 90)
