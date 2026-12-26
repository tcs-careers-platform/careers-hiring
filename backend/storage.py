import os
import secrets

from fastapi import HTTPException
from sqlalchemy import JSON, Column, Integer, String, create_engine, select
from sqlalchemy.orm import declarative_base

from .seed import date, people, seed

engine = create_engine(
    os.getenv("DATABASE_URL", "sqlite:///hiring.db"), pool_pre_ping=True
)
Base = declarative_base()


class Record(Base):
    __tablename__ = "records"
    kind = Column(String, primary_key=True)
    id = Column(String, primary_key=True)
    data = Column(JSON, nullable=False)
    version = Column(Integer, nullable=False)
    __mapper_args__ = {"version_id_col": version}

    def view(self):
        return dict(self.data, id=self.id, version=self.version)


def add(db, k, i, data):
    obj = Record(kind=k, id=i, data=data)
    db.add(obj)
    return obj


def rows(db, kind):
    return db.scalars(select(Record).filter_by(kind=kind)).all()


def require(test, message="Not permitted", status=403):
    if not test:
        raise HTTPException(status, message)


def get(db, k, i):
    obj = db.get(Record, (k, i))
    require(obj, "Record unavailable", 404)
    return obj


def uid(prefix):
    return prefix + secrets.token_hex(4).upper()


def person(role):
    return "user-" + role.lower() if role in people else role


def normalize(kind, key, data):
    data = data.copy()
    if kind == "profile":
        key = person(key)
    if kind == "draft" and "candidate" not in data:
        data["candidate"] = person("Candidate")
        data["job"] = key
        key = data["candidate"] + ":" + key
    if kind in ("job", "application"):
        data.setdefault("team", "team-1")
    if kind == "application":
        data["candidate"] = person(data["candidate"])
        data.setdefault("panel", ["user-interviewer"])
    if kind == "drive":
        for field in ["registered", "submitted"]:
            data[field] = [person(v) for v in data[field]]
    if kind == "notification":
        data["to"] = person(data["to"])
    return kind, key, data


def bootstrap(db):
    seed(lambda *a: add(db, *normalize(*a)))
    extra_profile(db)


def extra_profile(db):
    add(
        db,
        "profile",
        "user-candidate2",
        dict(
            name="Dev Shah",
            title="Software engineer",
            skills="Python, SQL",
            city="Pune",
            years="3",
            email="candidate2@careers.demo",
            availability="",
            bio="",
            saved=[],
            searches=[],
            alerts=True,
            pool=False,
        ),
    )


def accessible(actor, a):
    role = actor["role"]
    if role != "Candidate" and actor["team"] != a["team"]:
        return False
    return (
        (role == "Candidate" and a["candidate"] == actor["sub"])
        or role in ["Recruiter", "Manager"]
        or (
            role == "Interviewer"
            and actor["sub"] in a["panel"]
            and a["stage"] == "Interview"
        )
        or (
            role == "HR"
            and a["stage"]
            in [
                "Offer draft",
                "Offer approval",
                "Offer",
                "Verification",
                "Joining",
                "Joined",
                "Offer declined",
            ]
        )
    )


def notify(db, to, body, ref=""):
    add(
        db,
        "notification",
        uid("N"),
        dict(to=person(to), body=body, ref=ref, at=date(), read=False),
    )
