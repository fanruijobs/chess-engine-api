from __future__ import annotations

from typing import Literal, Optional

import chess
from pydantic import BaseModel, ConfigDict, Field, model_validator


class BestMoveRequest(BaseModel):
    fen: str = Field(..., description="A valid FEN string.")
    movetime_ms: int = Field(1000, ge=1, description="Search time in milliseconds.")
    depth: Optional[int] = Field(None, ge=1, description="Fixed search depth.")

    @model_validator(mode="after")
    def validate_request(self) -> "BestMoveRequest":
        try:
            chess.Board(self.fen)
        except ValueError as exc:
            raise ValueError("Invalid FEN string.") from exc

        if self.depth is not None and self.movetime_ms != 1000:
            raise ValueError("Specify either depth or a non-default movetime_ms, not both.")

        return self


class SearchInfo(BaseModel):
    mode: Literal["movetime", "depth"]
    value: int


class BestMoveResponse(BaseModel):
    best_move: str
    ponder: Optional[str]
    search: SearchInfo
    fen: str


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: str


class EngineHealthResponse(HealthResponse):
    engine_status: Literal["ready"]


class ErrorResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    detail: str
