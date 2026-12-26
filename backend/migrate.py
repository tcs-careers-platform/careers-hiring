"""Import the frozen legacy dataset into an empty store, never overwriting live rows."""

import json
import sys
from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from .storage import Base, Record, engine, extra_profile, normalize


def migrate(items):
    Base.metadata.create_all(engine)
    expected = {}
    for kind, key, value, version in items:
        k, i, data = normalize(kind, key, value)
        if (k, i) in expected:
            raise ValueError("Duplicate identity")
        expected[k, i] = (data, version)
    if ("settings", "config") not in expected:
        raise ValueError("Missing settings")
    with Session(engine) as db:
        if not db.scalar(select(Record).limit(1)):
            db.execute(
                Record.__table__.insert(),
                [
                    dict(kind=k, id=i, data=d, version=v)
                    for (k, i), (d, v) in expected.items()
                ],
            )
            extra_profile(db)
            db.flush()
        actual = {
            (r.kind, r.id): (r.data, r.version) for r in db.scalars(select(Record))
        }
        actual.pop(("profile", "user-candidate2"))
        if actual != expected:
            raise ValueError("Migration mismatch or nonempty destination")
        db.commit()
    print("Hiring verified", Counter(k for k, i in expected))


if __name__ == "__main__":
    migrate(json.load(sys.stdin))
