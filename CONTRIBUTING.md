# Contributing to AntBox FDE

## How to Contribute

1. **Fork the repository** and create your feature branch from `main`.
2. **Set up your environment** — copy `.env.example` to `.env` and configure.
3. **Install dependencies** — `pip install -r app/requirements.txt`.
4. **Start PostgreSQL** and run `python scripts/setup_db.py`.
5. **Load the event pack** — `python scripts/load_events.py`.
6. **Start the service** — `python -m uvicorn app.main:app --reload`.
7. **Run tests** — `pytest -q` (all 20 must pass).
8. **Submit a pull request** with a clear description of your changes.

## Code Style

- Python: Follow PEP 8. Use type hints where helpful.
- SQL: Use explicit column lists, comment complex logic.
- JavaScript: Keep vanilla JS (no build step) for portability.
- Commit messages: Use conventional commits (e.g., `feat:`, `fix:`, `docs:`).

## Testing

Run the full suite before submitting:

```bash
pytest -q
```

All 20 tests must pass. If adding new functionality, add corresponding tests.

## Reporting Issues

If you find a bug or have a feature request, please open an issue with:
- Steps to reproduce
- Expected vs. actual behavior
- Relevant event IDs or SQL queries
