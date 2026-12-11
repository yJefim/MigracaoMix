from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        temp_root=tmp_path / "temp", data_dir=tmp_path / "dados", frontend_dist=None, cleanup_interval_seconds=3600
    )


@pytest.fixture
def client(settings):
    app = create_app(settings)
    with TestClient(app) as c:
        yield c


@pytest.fixture
def auth(client) -> dict[str, str]:
    code = client.app.state.pairing.current_code
    token = client.post("/api/pair", json={"code": code}).json()["token"]
    return {"Authorization": f"Bearer {token}"}
