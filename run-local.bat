@echo off
:: ========================================================================
:: AntBox FDE — Local Setup & Run (Windows, no Docker required)
:: Prerequisites: Python 3.11+, PostgreSQL running
:: ========================================================================

setlocal enabledelayedexpansion

echo.
echo ========================================================================
echo   AntBox FDE — Deployment Desk
echo ========================================================================
echo.

:: --- Determine project root (directory of this script's parent) ---
set "SCRIPT_DIR=%~dp0"
set "APP_ROOT=%SCRIPT_DIR%.."
cd /d "%APP_ROOT%"
echo Project root: %APP_ROOT%

:: --- 1. Check Python ---
echo.
echo [1/6] Checking Python...
python3 --version 2>nul || python --version 2>nul
if errorlevel 1 (
    echo ERROR: Python not found. Please install Python 3.11+.
    pause
    exit /b 1
)

:: --- 2. Install Python dependencies ---
echo.
echo [2/6] Installing Python dependencies...
pip install -r app/requirements.txt
if errorlevel 1 (
    echo ERROR: Failed to install dependencies.
    pause
    exit /b 1
)

:: --- 3. Check PostgreSQL ---
echo.
echo [3/6] Checking PostgreSQL connectivity...
set PG_BIN="C:\Program Files\PostgreSQL\18\bin\psql"
if not exist %PG_BIN% (
    set PG_BIN="C:\Program Files\PostgreSQL\17\bin\psql"
)
%PG_BIN% -U postgres -h localhost -c "SELECT 1" >nul 2>&1
if errorlevel 1 (
    echo.
    echo WARNING: PostgreSQL not reachable on localhost:5432.
    echo   Start it first, e.g.:
    echo     "C:\Program Files\PostgreSQL\18\bin\pg_ctl" -D "C:\Program Files\PostgreSQL\18\data" start
    echo.
    echo Continuing anyway — database initialization will fail if Postgres is down.
    timeout /t 3 >nul
)

:: --- 4. Set environment variables ---
echo.
echo [4/6] Setting environment variables...
set DATABASE_URL=postgresql+psycopg2://antbox:antbox@localhost:5432/antbox
set PACK_PATH=%CD%\
if exist "C:\Users\Sania\AppData\Local\Temp\opencode\antbox_fde_pack\antbox_fde_pack\requirements.csv" (
    set PACK_PATH=C:\Users\Sania\AppData\Local\Temp\opencode\antbox_fde_pack\antbox_fde_pack
)
echo DATABASE_URL=%DATABASE_URL%
echo PACK_PATH=%PACK_PATH%

:: --- 5. Initialize database ---
echo.
echo [5/6] Initializing database schema and loading static data...
python scripts/setup_db.py
if errorlevel 1 (
    echo ERROR: Database initialization failed. Check PostgreSQL is running.
    pause
    exit /b 1
)

:: --- 6. Load pipeline events ---
echo.
echo [6/7] Loading pipeline events into PostgreSQL...
python scripts/load_events.py
if errorlevel 1 (
    echo ERROR: Event loading failed.
    pause
    exit /b 1
)

:: --- 7. Start the service ---
echo.
echo [7/7] Starting FastAPI service on http://localhost:8000 ...
echo.
echo ========================================================================
echo   DASHBOARD:  http://localhost:8000
echo   API DOCS:   http://localhost:8000/docs (if enabled)
echo   HEALTH:     http://localhost:8000/health
echo ========================================================================
echo.
echo Press Ctrl+C to stop the service.
echo.

python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
