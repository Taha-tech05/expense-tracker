# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Spendly is a Flask + SQLite expense tracker built as a step-by-step student exercise. Much of it is intentionally unimplemented: placeholder routes in `app.py` return "coming in Step N" strings, and `static/js/main.js` contains only a comment. Step specs live in `.claude/specs/`. Implement the step you are asked for, and leave later steps as placeholders.

## Commands

```powershell
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt

python app.py                                  # debug server on http://localhost:5001

pytest                                         # all tests
pytest tests/test_file.py::test_name           # single test
```

There are no tests yet (`pytest` and `pytest-flask` are installed for them), and no linter or build step is configured.

After implementing a feature or step, use the `spec-test-writer` subagent to write its tests from the spec.

## Architecture

- All routes live in `app.py`; there are no blueprints or app factory. Tests need to import the module-level `app` (pytest-flask expects an `app` fixture that returns it).
- Data access belongs in `database/db.py`. `app.py` runs `init_db()` and `seed_db()` at import time, so importing `app` (tests included) touches the database at `DB_PATH`. It provides:
  - `get_db()`: a SQLite connection with `row_factory` set and foreign keys enabled
  - `init_db()`: creates tables with `CREATE TABLE IF NOT EXISTS`
  - `seed_db()`: inserts development sample data

  The database file is `expense_tracker.db` (gitignored).
- Pages extend `templates/base.html`, which provides the navbar and footer and the `title`, `head`, `content` and `scripts` blocks.
- The login and register templates already POST to `/login` and `/register` and display an `error` variable.
- All styling is in `static/css/style.css`. Use the CSS variables defined in its `:root` for colors, fonts and radii.

## Conventions

- Amounts are shown in rupees (₹).
- Internal links in templates use `url_for`.
