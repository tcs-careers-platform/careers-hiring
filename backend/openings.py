from .domain import Command, update
from .seed import catalog, cities, date
from .storage import add, get, notify, person, require, rows, uid


def handle(db, actor, c: Command):
    role = actor["role"]
    user = actor["sub"]
    act = c.action
    i = c.id
    val = c.val
    number = c.number
    conf = get(db, "settings", "config")

    def allowed(*roles):
        require(role in roles)

    if act == "newJob":
        allowed("Recruiter", "Manager")
        i = uid("TCS-")
        data = {
            k: val(k)
            for k in [
                "title",
                "category",
                "description",
                "city",
                "mode",
                "skills",
                "program",
                "employment",
            ]
        }
        require(
            data["category"] in catalog and data["city"] in cities,
            "Unknown job category or location",
            422,
        )
        require(
            number("maximum", 0, 60) >= number("years", 0, 60),
            "Check experience range",
            422,
        )
        add(
            db,
            "job",
            i,
            dict(
                data,
                years=number("years"),
                maximum=number("maximum"),
                status="Pending",
                posted=date(),
                owner=role,
                team=actor["team"],
                author=user,
                seats=number("seats", 1),
                deadline=date(number("days", 1, 365)),
            ),
        )
        notify(
            db,
            "Manager" if role == "Recruiter" else "Recruiter",
            "Approval requested for " + data["title"],
        )
    elif act in ["publish", "pause", "close", "reopen", "return"]:
        allowed("Manager", "Recruiter")
        job = get(db, "job", i)
        require(job.data["team"] == actor["team"])
        before, after = {
            "publish": (["Pending"], "Open"),
            "return": (["Pending"], "Returned"),
            "pause": (["Open"], "Paused"),
            "close": (["Open", "Paused"], "Closed"),
            "reopen": (["Closed", "Paused"], "Open"),
        }[act]
        require(job.data["status"] in before, "Invalid change", 409)
        if act in ["publish", "return"]:
            require(
                job.data.get("author", person(job.data["owner"])) != user,
                "Another reviewer must approve",
                403,
            )
        update(
            job,
            c,
            status=after,
            posted=date() if after == "Open" else job.data["posted"],
        )
        if after == "Open" and conf.data["alerts"]:
            for profile in rows(db, "profile"):
                if (
                    profile.id.startswith("user-candidate")
                    and profile.data["alerts"]
                    and any(
                        q.lower() in str(job.data).lower()
                        for q in profile.data["searches"]
                    )
                ):
                    notify(db, profile.id, "Saved search match • " + job.data["title"])
    elif act == "newDrive":
        allowed("Admin", "Recruiter")
        i = uid("D")
        require(get(db, "job", val("job")).data["team"] == actor["team"])
        add(
            db,
            "drive",
            i,
            dict(
                title=val("title"),
                job=val("job"),
                year=number("year", 2000, 2100),
                qualification=val("qualification"),
                capacity=number("capacity", 1),
                deadline=date(number("days", 1, 365)),
                registered=[],
                submitted=[],
            ),
        )
    return i
