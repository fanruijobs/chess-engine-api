# Chess Engine API

LAN-accessible FastAPI service backed by Stockfish. The recommended setup is Docker Compose, where the Stockfish engine runs inside the container and the API is exposed on port `8888`.

## Features

- `GET /health-check` for Docker and uptime probes
- `GET /health` for API liveness
- `GET /engine/health` for Stockfish readiness
- `POST /best-move` for engine move suggestions from a FEN position

## Recommended Run Mode: Docker Compose

```bash
docker compose up --build
```

This build installs Stockfish inside the image and sets:

```text
ENGINE_PATH=/usr/games/stockfish
```

The service will be available on:

- `http://localhost:8888`
- `http://<server-ip>:8888`

If you change application code, rebuild and restart:

```bash
docker compose down
docker compose up --build
```

## Example Calls

Health check:

```bash
curl http://localhost:8888/health-check
```

API health:

```bash
curl http://localhost:8888/health
```

Engine health:

```bash
curl http://localhost:8888/engine/health
```

Best move using the starting position with default search time:

```bash
curl -X POST http://localhost:8888/best-move -H "Content-Type: application/json" -d "{\"fen\":\"rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1\"}"
```

Best move using a fixed depth:

```bash
curl -X POST http://localhost:8888/best-move -H "Content-Type: application/json" -d "{\"fen\":\"r1bqkbnr/pppp1ppp/2n5/4p3/1bB1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 2 4\",\"depth\":12}"
```

WLAN example from another device on the same network:

```bash
curl -X POST http://192.168.1.50:8888/best-move -H "Content-Type: application/json" -d "{\"fen\":\"rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1\",\"movetime_ms\":1500}"
```

## Request And Response

Request body:

```json
{
  "fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
  "movetime_ms": 1000
}
```

Sample response:

```json
{
  "best_move": "e2e4",
  "ponder": "e7e5",
  "search": {
    "mode": "movetime",
    "value": 1000
  },
  "fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
}
```

## Local Python Run

This is optional. In this mode, Stockfish is not inside Docker, so you must point the app at a local engine binary.

Windows PowerShell with a local Stockfish binary:

```powershell
$env:ENGINE_PATH="C:\path\to\stockfish\stockfish-windows-x86-64.exe"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8888
```

Example one-line Windows call after setting `ENGINE_PATH`:

```powershell
curl -X POST http://localhost:8888/best-move -H "Content-Type: application/json" -d "{\"fen\":\"rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1\"}"
```

## Notes

- `GET /health-check` does not verify Stockfish.
- `GET /engine/health` starts the engine if needed and checks responsiveness.
- `POST /best-move` accepts either `depth` or `movetime_ms`. If `depth` is set, keep `movetime_ms` at the default value.
- Docker is the default deployment mode, and in that mode the Stockfish engine is inside the container.
- For non-Docker runs, set `ENGINE_PATH` if `stockfish` is not already on your system `PATH`.
- If requests hit the wrong process on port `8888`, stop any locally running `uvicorn` instance before testing Docker.
