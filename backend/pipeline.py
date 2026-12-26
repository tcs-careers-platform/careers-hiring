from datetime import UTC, datetime

from fastapi import HTTPException

from .domain import Command, update
from .seed import date
from .services import checklist, event, events
from .storage import Record, accessible, add, get, notify, require, rows, uid


def handle(db, actor, c: Command):
    role = actor["role"]
    actor["sub"]
    f = c.fields
    act = c.action
    i = c.id
    val = c.val
    conf = get(db, "settings", "config")

    def allowed(*roles):
        require(role in roles)

    if act == "checklist":
        allowed("Candidate", "HR")
        a = get(db, "application", i)
        require(accessible(actor, a.data) and a.data["stage"] == "Joining")
        tasks = {
            **a.data.get("tasks", {}),
            role: [task for task in checklist[role] if f.get(task) is True],
        }
        update(a, c, tasks=tasks)
        notify(
            db,
            "HR" if role == "Candidate" else a.data["candidate"],
            "Joining checklist updated • " + i,
            i,
        )
    elif act == "bulk":
        allowed("Recruiter")
        ids = sorted(set(val("ids").split(",")))
        require(0 < len(ids) <= 50, "Choose between 1 and 50 applications", 422)
        for ref in ids:
            a = get(db, "application", ref)
            require(
                accessible(actor, a.data)
                and a.data["stage"]
                in ["Scheduling", "Clarification", "Assessment", "Interview"],
                "Refresh recipients first",
                409,
            )
            a.data = {
                **a.data,
                "messages": a.data["messages"]
                + [dict(body=val("body"), author=role, at=date())],
            }
            notify(db, a.data["candidate"], "New reminder • " + ref, ref)
        i = str(len(ids)) + " reminders"
    elif act in ["transition", "message", "note"]:
        a = get(db, "application", i)
        require(accessible(actor, a.data))
        stage = a.data["stage"]
        if act == "message":
            allowed("Candidate", "Recruiter", "HR")
            update(
                a,
                c,
                messages=a.data["messages"]
                + [dict(body=val("body"), author=role, at=date())],
            )
            notify(
                db,
                a.data["candidate"]
                if role != "Candidate"
                else (
                    "HR"
                    if a.data["stage"] in ["Offer", "Verification", "Joining"]
                    else "Recruiter"
                ),
                "New message • " + i,
                i,
            )
        elif act == "note":
            allowed("Recruiter", "Manager", "HR")
            update(
                a,
                c,
                notes=a.data["notes"]
                + [dict(body=val("body"), author=role, at=date())],
            )
        else:
            target = val("stage")
            transitions = {
                "Review": {
                    "Recruiter": [
                        "Assessment",
                        "Scheduling",
                        "Clarification",
                        "Declined",
                        "Hold",
                    ]
                },
                "Clarification": {"Candidate": ["Review"]},
                "Hold": {"Recruiter": ["Review", "Declined"]},
                "Assessment": {"Candidate": ["Assessment review"]},
                "Assessment review": {"Recruiter": ["Scheduling", "Declined"]},
                "Scheduling": {"Candidate": ["Interview"]},
                "Interview": {
                    "Interviewer": ["Decision", "Scheduling"],
                    "Candidate": ["Scheduling"],
                    "Recruiter": ["Scheduling"],
                },
                "Decision": {
                    "Manager": ["Offer draft", "Declined", "Scheduling", "Hold"]
                },
                "Offer draft": {"HR": ["Offer approval"]},
                "Offer approval": {"Manager": ["Offer", "Offer draft"]},
                "Offer": {
                    "Candidate": ["Verification", "Offer declined", "Offer draft"]
                },
                "Verification": {"HR": ["Joining"]},
                "Joining": {"HR": ["Joined"]},
            }
            withdraw = (
                role == "Candidate" and target == "Withdrawn" and stage in transitions
            )
            require(
                withdraw or target in transitions.get(stage, {}).get(role, []),
                "Action unavailable for this stage",
            )
            changes = {}
            if target == "Interview":
                try:
                    slot = (
                        datetime.fromisoformat(val("slot"))
                        .astimezone(UTC)
                        .isoformat(timespec="seconds")
                    )
                except ValueError:
                    raise HTTPException(422, "Invalid time")
                # Serialize overlap checks across different applications.
                db.refresh(conf, with_for_update=True)
                require(slot > date(), "Choose a future time", 422)
                require(
                    all(
                        abs(
                            (
                                datetime.fromisoformat(other.data["slot"])
                                - datetime.fromisoformat(slot)
                            ).total_seconds()
                        )
                        >= 2700
                        for other in rows(db, "application")
                        if other.data["stage"] == "Interview"
                    ),
                    "Slot unavailable. Choose a different time.",
                    409,
                )
                add(db, "slot", slot, dict(ref=i))
                changes["slot"] = slot
            if stage == "Interview":
                hold = db.get(Record, ("slot", a.data["slot"]))
                if hold:
                    db.delete(hold)
                if target == "Scheduling":
                    changes["slot"] = ""
            if target == "Decision":
                changes["feedback"] = val("feedback")
            if target == "Assessment review":
                changes["answers"] = val("answers")
            if target == "Review" and stage == "Clarification":
                changes["messages"] = a.data["messages"] + [
                    dict(body=val("body"), author=role, at=date())
                ]
            if target == "Offer approval":
                if a.data.get("offer"):
                    changes["offer_archive"] = a.data.get("offer_archive", []) + [
                        a.data["offer"]
                    ]
                changes["offer"] = dict(
                    terms=val("terms"),
                    revision=a.data.get("offer", {}).get("revision", 0) + 1,
                )
            if target in ["Offer", "Declined", "Hold", "Offer draft"]:
                changes["decision"] = val("reason")
            if target == "Offer draft" and role == "Candidate":
                changes["messages"] = a.data["messages"] + [
                    dict(
                        body="Revision requested: " + val("reason"),
                        author=role,
                        at=date(),
                    )
                ]
            if target == "Verification":
                require(f.get("consent") is True, "Consent required", 422)
            if target == "Joining":
                changes["verification"] = val("verification")
            if target == "Joined":
                require(
                    all(
                        len(a.data.get("tasks", {}).get(who, [])) == len(tasks)
                        for who, tasks in checklist.items()
                    ),
                    "Both joining checklists must be completed",
                    409,
                )
                changes["employee"] = uid("EMP-")
            if target in events:
                add(db, "delivery", uid("EV"), event(target, i, date()))
            if target == "Offer" or (
                stage in ["Offer", "Verification", "Joining"]
                and target not in ["Verification", "Joining", "Joined"]
            ):
                job = get(db, "job", a.data["job"])
                db.refresh(job, with_for_update=True)
                seats = job.data["seats"] + (-1 if target == "Offer" else 1)
                require(seats >= 0, "No available seats", 409)
                job.data = {**job.data, "seats": seats}
            owner = {
                "Offer draft": "HR",
                "Offer approval": "Manager",
                "Decision": "Manager",
                "Interview": "Interviewer",
                "Verification": "HR",
                "Joining": "HR",
                "Scheduling": "Candidate",
                "Assessment": "Candidate",
                "Offer": "Candidate",
                "Clarification": "Candidate",
            }.get(target, "Recruiter")
            recorded = dict(
                at=date(), stage=target, note=val("note", target == "Clarification")
            )
            update(
                a,
                c,
                stage=target,
                owner=owner,
                history=a.data["history"] + [recorded],
                due=date(3),
                **changes,
            )
            for to in {owner, "Candidate", "Recruiter"} - {role}:
                notify(
                    db,
                    a.data["candidate"] if to == "Candidate" else to,
                    i + " • " + target,
                    i,
                )
    return i
