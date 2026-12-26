from .domain import Command, update
from .storage import get, require, rows


def handle(db, actor, c: Command):
    role = actor["role"]
    user = actor["sub"]
    f = c.fields
    act = c.action
    i = c.id
    val = c.val
    p = get(db, "profile", user)
    conf = get(db, "settings", "config")

    def allowed(*roles):
        require(role in roles)

    if act == "profile":
        data = {
            k: val(k, k in ["name", "email", "title"])
            for k in [
                "name",
                "email",
                "title",
                "city",
                "skills",
                "years",
                "availability",
                "bio",
            ]
            if k in f
        }
        require("@" in data.get("email", "@"), "Check email", 422)
        data.update({k: f[k] is True for k in ["pool", "alerts"] if k in f})
        update(p, c, **data)
    elif act in ["save", "search"]:
        allowed("Candidate")
        key = "saved" if act == "save" else "searches"
        if act == "save":
            get(db, "job", i)
        values = p.data[key]
        update(
            p,
            c,
            **{key: [v for v in values if v != i] if i in values else values + [i]},
        )
    elif act == "read":
        for n in rows(db, "notification"):
            if n.data["to"] == user:
                n.data = {**n.data, "read": True}
    elif act == "settings":
        allowed("Admin")
        update(
            conf,
            c,
            notice=val("notice", False),
            **{k: f.get(k) is True for k in ["ai", "alerts", "maintenance"]},
        )
    return i
