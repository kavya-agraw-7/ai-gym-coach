import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def make_landmarks(points=None, visibility=1.0):
    """33 MediaPipe-style landmarks; `points` maps index -> (x, y)."""
    landmarks = [SimpleNamespace(x=0.5, y=0.5, visibility=visibility) for _ in range(33)]

    for idx, (x, y) in (points or {}).items():
        landmarks[idx] = SimpleNamespace(x=x, y=y, visibility=visibility)

    return landmarks


@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    from services.persistence import exercise_repository as repo

    monkeypatch.setattr(repo, "_DB_PATH", str(tmp_path / "test.db"))
    repo._get_connection.clear()
    repo.init_db()
    yield repo
    repo._get_connection().close()
    repo._get_connection.clear()
