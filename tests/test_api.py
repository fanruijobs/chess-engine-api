from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from fastapi.testclient import TestClient

from app.main import app


@dataclass
class FakeResult:
    best_move: str
    ponder: Optional[str]


class FakeEngine:
    def __init__(self) -> None:
        self.raise_on_ping = None
        self.raise_on_best_move = None

    def stop(self) -> None:
        return None

    def ping(self) -> None:
        if self.raise_on_ping is not None:
            raise self.raise_on_ping

    def get_best_move(self, fen: str, movetime_ms: int, depth: Optional[int]) -> FakeResult:
        if self.raise_on_best_move is not None:
            raise self.raise_on_best_move
        return FakeResult(best_move="e2e4", ponder="e7e5")


def test_health_check_returns_ok() -> None:
    with TestClient(app) as client:
        client.app.state.engine_client = FakeEngine()
        response = client.get("/health-check")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "chess-engine-api"}


def test_health_returns_ok() -> None:
    with TestClient(app) as client:
        client.app.state.engine_client = FakeEngine()
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_engine_health_returns_ready() -> None:
    with TestClient(app) as client:
        client.app.state.engine_client = FakeEngine()
        response = client.get("/engine/health")

    assert response.status_code == 200
    assert response.json()["engine_status"] == "ready"


def test_best_move_returns_move_with_default_movetime() -> None:
    with TestClient(app) as client:
        client.app.state.engine_client = FakeEngine()
        response = client.post(
            "/best-move",
            json={"fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"},
        )

    assert response.status_code == 200
    assert response.json()["best_move"] == "e2e4"
    assert response.json()["search"] == {"mode": "movetime", "value": 1000}


def test_best_move_returns_move_with_depth() -> None:
    with TestClient(app) as client:
        client.app.state.engine_client = FakeEngine()
        response = client.post(
            "/best-move",
            json={
                "fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
                "depth": 12,
            },
        )

    assert response.status_code == 200
    assert response.json()["search"] == {"mode": "depth", "value": 12}


def test_best_move_rejects_invalid_fen() -> None:
    with TestClient(app) as client:
        client.app.state.engine_client = FakeEngine()
        response = client.post("/best-move", json={"fen": "not-a-fen"})

    assert response.status_code == 400


def test_best_move_rejects_conflicting_search_parameters() -> None:
    with TestClient(app) as client:
        client.app.state.engine_client = FakeEngine()
        response = client.post(
            "/best-move",
            json={
                "fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
                "movetime_ms": 1500,
                "depth": 10,
            },
        )

    assert response.status_code == 400
