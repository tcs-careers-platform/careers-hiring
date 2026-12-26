from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from backend import main
from backend.storage import accessible


def test_catalog(tmp_path, monkeypatch):
    engine = create_engine("sqlite:///" + str(tmp_path / "hiring.db"))
    monkeypatch.setattr(main, "engine", engine)
    with TestClient(main.app) as c:
        jobs = c.get("/v1/jobs").json()["jobs"]
        assert len(jobs) == 48 and all(
            "team" not in j and "owner" not in j for j in jobs
        )
        assert c.get("/v1/admin/state").status_code == 401


def test_team_and_panel():
    record = dict(stage="Interview", team="one", panel=["A"])
    assert not accessible(dict(team="two", sub="A", role="Recruiter"), record)
    assert not accessible(dict(team="one", sub="B", role="Interviewer"), record)
    assert accessible(dict(team="one", sub="A", role="Interviewer"), record)
