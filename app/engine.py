from __future__ import annotations

import queue
import subprocess
import threading
import time
from dataclasses import dataclass
from typing import Optional


class EngineError(Exception):
    """Base exception for engine failures."""


class EngineUnavailableError(EngineError):
    """Raised when the engine cannot be started or accessed."""


class EngineTimeoutError(EngineError):
    """Raised when the engine does not respond in time."""


@dataclass
class EngineResult:
    best_move: str
    ponder: Optional[str]


class StockfishEngine:
    def __init__(
        self,
        engine_path: str = "stockfish",
        startup_timeout: float = 5.0,
        command_timeout: float = 5.0,
    ) -> None:
        self.engine_path = engine_path
        self.startup_timeout = startup_timeout
        self.command_timeout = command_timeout
        self._process: Optional[subprocess.Popen[str]] = None
        self._output_queue: queue.Queue[str] = queue.Queue()
        self._reader_thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

    def start(self) -> None:
        if self._process is not None and self._process.poll() is None:
            return

        try:
            process = subprocess.Popen(
                [self.engine_path],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
        except OSError as exc:
            raise EngineUnavailableError(
                f"Unable to start engine '{self.engine_path}'. Set ENGINE_PATH to your stockfish executable if needed."
            ) from exc

        self._process = process
        self._output_queue = queue.Queue()
        self._reader_thread = threading.Thread(target=self._consume_output, args=(process,), daemon=True)
        self._reader_thread.start()
        try:
            self._send_command("uci")
            self._read_until("uciok", timeout=self.startup_timeout)
            self._send_command("isready")
            self._read_until("readyok", timeout=self.startup_timeout)
        except EngineError:
            self.stop()
            raise

    def stop(self) -> None:
        process = self._process
        self._process = None
        self._reader_thread = None

        if process is None:
            return

        if process.poll() is None:
            try:
                if process.stdin is not None:
                    process.stdin.write("quit\n")
                    process.stdin.flush()
            except OSError:
                pass

            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=2)

    def ping(self) -> None:
        with self._lock:
            self.start()
            self._send_command("isready")
            self._read_until("readyok", timeout=self.command_timeout)

    def get_best_move(self, fen: str, movetime_ms: int, depth: Optional[int]) -> EngineResult:
        with self._lock:
            self.start()
            self._send_command(f"position fen {fen}")
            if depth is not None:
                self._send_command(f"go depth {depth}")
            else:
                self._send_command(f"go movetime {movetime_ms}")

            line = self._read_until("bestmove", timeout=max(self.command_timeout, movetime_ms / 1000 + 2))
            return self.parse_bestmove_line(line)

    @staticmethod
    def parse_bestmove_line(line: str) -> EngineResult:
        parts = line.strip().split()
        if len(parts) < 2 or parts[0] != "bestmove":
            raise EngineError("Malformed bestmove response from engine.")

        best_move = parts[1]
        ponder = None
        if len(parts) >= 4 and parts[2] == "ponder":
            ponder = parts[3]

        return EngineResult(best_move=best_move, ponder=ponder)

    def _send_command(self, command: str) -> None:
        process = self._require_process()
        if process.stdin is None:
            raise EngineUnavailableError("Engine stdin is unavailable.")

        try:
            process.stdin.write(f"{command}\n")
            process.stdin.flush()
        except OSError as exc:
            self.stop()
            raise EngineUnavailableError("Failed to communicate with engine.") from exc

    def _read_until(self, token: str, timeout: float) -> str:
        process = self._require_process()

        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if process.poll() is not None:
                self.stop()
                raise EngineUnavailableError("Engine process exited unexpectedly.")

            remaining = max(0.0, deadline - time.monotonic())
            try:
                line = self._output_queue.get(timeout=remaining)
            except queue.Empty:
                continue
            if line.startswith(token):
                return line.strip()

        raise EngineTimeoutError(f"Timed out waiting for engine response '{token}'.")

    def _require_process(self) -> subprocess.Popen[str]:
        process = self._process
        if process is None:
            raise EngineUnavailableError("Engine process is not running.")
        return process

    def _consume_output(self, process: subprocess.Popen[str]) -> None:
        if process.stdout is None:
            return

        for line in process.stdout:
            self._output_queue.put(line)
