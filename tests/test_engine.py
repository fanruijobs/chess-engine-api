import pytest

from app.engine import EngineResult, EngineTimeoutError, EngineUnavailableError, StockfishEngine


def test_parse_bestmove_with_ponder() -> None:
    result = StockfishEngine.parse_bestmove_line("bestmove e2e4 ponder e7e5")

    assert result == EngineResult(best_move="e2e4", ponder="e7e5")


def test_parse_bestmove_without_ponder() -> None:
    result = StockfishEngine.parse_bestmove_line("bestmove e2e4")

    assert result == EngineResult(best_move="e2e4", ponder=None)


def test_start_raises_when_binary_is_missing() -> None:
    engine = StockfishEngine(engine_path="this-binary-does-not-exist")

    with pytest.raises(EngineUnavailableError):
        engine.start()


def test_ping_propagates_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    engine = StockfishEngine()

    monkeypatch.setattr(engine, "start", lambda: None)
    monkeypatch.setattr(engine, "_send_command", lambda command: None)
    monkeypatch.setattr(engine, "_read_until", lambda token, timeout: (_ for _ in ()).throw(EngineTimeoutError("timeout")))

    with pytest.raises(EngineTimeoutError):
        engine.ping()
