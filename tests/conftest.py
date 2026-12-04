import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    """Every test gets its own empty database (never touches Documents/StudyPlanner)."""
    monkeypatch.setenv("PLANNER_DB", str(tmp_path / "test.db"))
    monkeypatch.chdir(ROOT)
    from planner import db
    db.init()
    return db
