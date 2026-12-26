from .domain import Command, update
from .seed import date
from .services import event
from .storage import Record, add, get, notify, require, rows, uid


def handle(db, actor, c: Command):
    role = actor["role"]
    user = actor["sub"]
    f = c.fields
    act = c.action
    i = c.id
    val = c.val
    number = c.number
    conf = get(db, "settings", "config")

    def allowed(*roles):
        require(role in roles)

    if act in ["register", "driveApply"]:
        allowed("Candidate")
        d = get(db, "drive", i)
        require(d.data["deadline"] > date(), "Drive closed", 409)
        if act == "register":
            require(
                user not in d.data["registered"]
                and len(d.data["registered"]) < d.data["capacity"],
                "Registration unavailable",
                409,
            )
            update(d, c, registered=d.data["registered"] + [user])
        else:
            require(
                user in d.data["registered"] and user not in d.data["submitted"],
                "Check registration",
                409,
            )
            update(d, c, submitted=d.data["submitted"] + [user])
            i = d.data["job"]
            act = "submit"
    if act in ["draft", "submit"]:
        allowed("Candidate")
        job = get(db, "job", i)
        db.refresh(job, with_for_update=True)
        for a in rows(db, "application"):
            if a.data["job"] == i and a.data["candidate"] == actor["sub"]:
                require(act != "draft", "Draft already submitted", 409)
                require(
                    a.data["stage"] != "Withdrawn", "Application already withdrawn", 409
                )
                return a.id
        draft_id = user + ":" + i
        draft = db.get(Record, ("draft", draft_id))
        if act == "draft":
            data = {
                k: val(k, False)
                for k in ["bio", "skills", "years", "name", "email", "city"]
            }
            if draft:
                update(draft, c, **data)
            else:
                add(db, "draft", draft_id, dict(data, candidate=user, job=i))
        else:
            require(
                not conf.data["maintenance"]
                and job.data["status"] == "Open"
                and job.data["deadline"] > date(),
                "Submissions currently closed",
                409,
            )
            require(f.get("confirm") is True, "Confirm the application", 422)
            snapshot = {
                k: val(k, k != "bio")
                for k in ["bio", "skills", "years", "name", "email", "city"]
            }
            require("@" in snapshot["email"], "Check email address", 422)
            number("years", 0, 60)
            ref = uid("AP-")
            add(db, "submission", draft_id, {"ref": ref})
            add(
                db,
                "application",
                ref,
                dict(
                    job=i,
                    candidate=user,
                    team=job.data["team"],
                    panel=["user-interviewer"],
                    profile=snapshot,
                    stage="Review",
                    history=[
                        dict(at=date(), stage="Review", note="Application received")
                    ],
                    notes=[],
                    messages=[],
                    created=date(),
                    owner="Recruiter",
                    due=date(2),
                    feedback="",
                    answers="",
                    slot="",
                ),
            )
            if draft:
                db.delete(draft)
            add(db, "delivery", uid("EV"), event("Submitted", ref, date()))
            notify(db, "Recruiter", "Application received • " + job.data["title"], ref)
            notify(db, user, "Submission confirmed • " + ref, ref)
            i = ref
    return i
