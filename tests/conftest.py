"""Shared fixtures.

Importing ``app`` runs ``init_db()`` and ``seed_db()``, so ``DB_PATH`` must be
redirected to a temporary file before that import happens.
"""

import os
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import database.db  # noqa: E402

_import_dir = tempfile.TemporaryDirectory()
database.db.DB_PATH = os.path.join(_import_dir.name, "import.db")

from app import app as flask_app  # noqa: E402


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    """Give every test its own empty database."""
    path = str(tmp_path / "test.db")
    monkeypatch.setattr(database.db, "DB_PATH", path)
    database.db.init_db()
    return path


@pytest.fixture
def app():
    flask_app.config.update(TESTING=True)
    return flask_app
