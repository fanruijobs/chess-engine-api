from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.engine import EngineError, EngineTimeoutError, EngineUnavailableError, StockfishEngine
from app.models import BestMoveRequest, BestMoveResponse, EngineHealthResponse, ErrorResponse, HealthResponse, SearchInfo


SERVICE_NAME = "chess-engine-api"


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.engine_client = StockfishEngine(engine_path=os.getenv("ENGINE_PATH", "stockfish"))
    yield
    app.state.engine_client.stop()


app = FastAPI(
    title="Chess Engine API",
    version="1.0.0",
    lifespan=lifespan,
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    messages = []
    for error in exc.errors():
        messages.append(error.get("msg", "Invalid request."))

    return JSONResponse(
        status_code=400,
        content={"detail": "; ".join(messages) if messages else "Invalid request."},
    )


def _engine(request: Request) -> StockfishEngine:
    return request.app.state.engine_client


def _map_engine_error(exc: EngineError) -> HTTPException:
    if isinstance(exc, (EngineUnavailableError, EngineTimeoutError)):
        return HTTPException(status_code=503, detail=str(exc))
    return HTTPException(status_code=500, detail="Unexpected engine failure.")


@app.get("/health-check", response_model=HealthResponse, responses={503: {"model": ErrorResponse}})
def health_check() -> HealthResponse:
    return HealthResponse(status="ok", service=SERVICE_NAME)


@app.get("/health", response_model=HealthResponse, responses={503: {"model": ErrorResponse}})
def health() -> HealthResponse:
    return HealthResponse(status="ok", service=SERVICE_NAME)


@app.get("/engine/health", response_model=EngineHealthResponse, responses={503: {"model": ErrorResponse}})
def engine_health(request: Request) -> EngineHealthResponse:
    try:
        _engine(request).ping()
    except EngineError as exc:
        raise _map_engine_error(exc) from exc

    return EngineHealthResponse(status="ok", service=SERVICE_NAME, engine_status="ready")


@app.post("/best-move", response_model=BestMoveResponse, responses={400: {"model": ErrorResponse}, 503: {"model": ErrorResponse}})
def best_move(payload: BestMoveRequest, request: Request) -> BestMoveResponse:
    try:
        result = _engine(request).get_best_move(
            fen=payload.fen,
            movetime_ms=payload.movetime_ms,
            depth=payload.depth,
        )
    except EngineError as exc:
        raise _map_engine_error(exc) from exc

    if payload.depth is not None:
        search = SearchInfo(mode="depth", value=payload.depth)
    else:
        search = SearchInfo(mode="movetime", value=payload.movetime_ms)

    return BestMoveResponse(
        best_move=result.best_move,
        ponder=result.ponder,
        search=search,
        fen=payload.fen,
    )
