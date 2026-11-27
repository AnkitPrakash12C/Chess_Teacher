# Checkora AI

Hybrid chess app: Django + DRF backend (python-chess rules, Stockfish via the `stockfish` wrapper) and a Next.js 14
frontend (react-chessboard + chess.js). Stockfish is expected at `D:\Sem8\Chess\stockfish\stockfish.exe`
(set in `backend/config/settings.py`, overridable with the `STOCKFISH_PATH` environment variable).

## Folder layout

```
D:\Sem8\Chess\
  stockfish\stockfish.exe
  checkora-ai\            <- extract this project here
    backend\              Django project (config\) + app (chess_api\)
    frontend\             Next.js app (app\page.tsx, app\globals.css)
    run-dev.ps1
```

## 1. Backend setup (PowerShell)

```powershell
cd D:\Sem8\Chess\checkora-ai\backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1          # if blocked: Set-ExecutionPolicy -Scope Process Bypass
python -m pip install --upgrade pip
pip install -r requirements.txt
python manage.py makemigrations chess_api
python manage.py migrate
python manage.py runserver 8000
```

Check the engine wiring at http://localhost:8000/api/health/ (should return `"ok": true`).

## 2. Frontend setup (second PowerShell window)

```powershell
cd D:\Sem8\Chess\checkora-ai\frontend
npm install
npm run dev
```

Open http://localhost:3000.

## 3. Run both servers at once

```powershell
cd D:\Sem8\Chess\checkora-ai
powershell -ExecutionPolicy Bypass -File .\run-dev.ps1
```

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/state/` | Current game for this session (creates one if needed) |
| POST | `/api/move/` | `{from, to, promotion?}` or `{uci}`: validate, play, classify |
| POST | `/api/ai-move/` | Stockfish replies at the game's difficulty |
| POST | `/api/new-game/` | `{difficulty: easy/medium/hard/expert, color: white/black/random}` |
| POST | `/api/resign/` | Concede |
| GET | `/api/review/` | Accuracy, move counts, key moments, recurring patterns |
| POST | `/api/assistant/hint/` | Best move, explanation, `from`/`to` squares |
| GET/POST | `/api/assistant/chat/` | Persistent teacher chat |
| GET | `/api/health/` | Confirms Django can start Stockfish |

Difficulty mapping (Stockfish `Skill Level` / search depth): Easy 1 / 2, Medium 7 / 6, Hard 14 / 10, Expert 20 / 16.

## Optional: LLM-written teacher replies

The teacher works without any key (engine-grounded rule-based replies). To let Claude phrase free-form answers,
set `ANTHROPIC_API_KEY` before `runserver`: `$env:ANTHROPIC_API_KEY = "sk-ant-..."`.
