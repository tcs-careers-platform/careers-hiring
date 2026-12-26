import hashlib
import hmac
import json
import os
from collections import Counter
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from .commands import Command, cycle
from .identity import identity
from .seed import catalog, cities, date, people
from .services import calendar, checklist
from .storage import (
    Base,
    Record,
    accessible,
    add,
    bootstrap,
    engine,
    get,
    notify,
    person,
    require,
    rows,
    uid,
)


@asynccontextmanager
async def lifespan(app):
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        if not db.get(Record, ("settings", "config")):
            if os.getenv("REQUIRE_IMPORT") == "1":
                raise RuntimeError("Migrate data before starting")
            bootstrap(db)
            db.commit()
    yield


app = FastAPI(title="Hiring", version="1.0.0", lifespan=lifespan)


@app.get("/health")
def health():
    with engine.connect() as c:
        c.exec_driver_sql("SELECT 1")
    return {"service": "hiring"}


def public_view(j):
    return {
        k: v
        for k, v in j.view().items()
        if k
        in {
            "id",
            "title",
            "category",
            "city",
            "mode",
            "description",
            "skills",
            "program",
            "employment",
            "posted",
            "deadline",
            "years",
            "maximum",
            "status",
        }
    }


@app.get("/v1/jobs")
def public_jobs(response: Response):
    with Session(engine) as db:
        response.headers["x-assistance"] = (
            "enabled" if get(db, "settings", "config").data["ai"] else "disabled"
        )
        return dict(
            jobs=[
                public_view(j)
                for j in rows(db, "job")
                if j.data["status"] == "Open" and j.data["deadline"] > date()
            ],
            cities=cities,
            categories=list(catalog),
        )


def visible(role, a):
    a = a.copy()
    if role != "Candidate" and role != "HR" and role != "Manager":
        a.pop("offer", None)
    if role == "Candidate":
        a.pop("panel", None)
        if a["stage"] not in [
            "Offer",
            "Verification",
            "Joining",
            "Joined",
            "Offer declined",
        ]:
            a.pop("offer", None)
        for field in [
            "notes",
            "feedback",
            "answers",
            "decision",
            "internal",
            "verification",
            "offer_archive",
        ]:
            a.pop(field, None)
    if role not in ["HR", "Manager", "Candidate"]:
        a.pop("offer_archive", None)
        a.pop("verification", None)
    if role == "Interviewer":
        return {k: a[k] for k in ["id", "job", "stage", "version", "slot", "due"]} | {
            "profile": {
                k: a["profile"].get(k) for k in ["name", "skills", "bio", "years"]
            }
        }
    return a


@app.get("/v1/{portal}/state")
def state(portal: str, request: Request):
    actor = identity(request)
    role = actor["role"]
    user = actor["sub"]
    with Session(engine) as db:

        def allof(k):
            return [o.view() for o in rows(db, k)]

        all_apps = allof("application")
        apps = [visible(role, a) for a in all_apps if accessible(actor, a)]
        ids = {a["job"] for a in apps}
        jobs = [
            j
            for j in allof("job")
            if (
                j["team"] == actor["team"]
                if role in ["Recruiter", "Manager", "Admin"]
                else (j["status"] == "Open" or j["id"] in ids)
            )
        ]
        return dict(
            role=role,
            roles=list(people),
            checklist=checklist,
            deliveries=allof("delivery")[::-1][:100] if role == "Admin" else [],
            profile=get(db, "profile", user).view(),
            jobs=jobs,
            apps=apps,
            cities=cities,
            categories=list(catalog),
            drafts=[
                dict(d, id=d["job"]) for d in allof("draft") if d["candidate"] == user
            ]
            if role == "Candidate"
            else [],
            settings=get(db, "settings", "config").view(),
            notifications=[n for n in allof("notification") if n["to"] == user][::-1],
            tickets=[],
            drives=[
                {
                    **{
                        k: v
                        for k, v in d.items()
                        if k not in ("registered", "submitted")
                    },
                    "registered": user in d["registered"],
                    "submitted": user in d["submitted"],
                    "registeredCount": len(d["registered"]),
                    "submittedCount": len(d["submitted"]),
                }
                for d in allof("drive")
            ],
            audit=allof("audit")[::-1][:250] if role == "Admin" else [],
            team=[
                dict(role=r, name=get(db, "profile", person(r)).data["name"])
                for r in people
                if r != "Candidate"
            ],
            metrics=Counter(a["stage"] for a in all_apps) if role == "Admin" else {},
            model=bool(os.getenv("AI_ENABLED", "false").lower() == "true"),
        )


@app.post("/v1/{portal}/action")
def action(portal: str, request: Request, c: Command):
    actor = identity(request)
    user = actor["sub"]
    with Session(engine) as db:
        try:
            token = request.headers.get("idempotency-key", "")
            ref = user + ":" + token
            fingerprint = hashlib.sha256(c.model_dump_json().encode()).hexdigest()
            if token:
                prior = db.get(Record, ("command", ref))
                if prior:
                    require(
                        prior.data["hash"] == fingerprint,
                        "Key already used for a different operation",
                        409,
                    )
                    return {"id": prior.data["result"]}
            key = cycle(db, actor, c)
            if token:
                add(db, "command", ref, {"hash": fingerprint, "result": key})
            add(
                db,
                "audit",
                uid("EV"),
                dict(
                    actor=user,
                    action=c.action,
                    ref=key if c.action != "search" else "",
                    at=date(),
                ),
            )
            db.commit()
            return {"id": key}
        except (IntegrityError, StaleDataError):
            raise HTTPException(409, "Already reserved or changed. Refresh and retry.")


class UpdateEvent(BaseModel):
    id: str
    type: str
    ticket_id: str
    recipient_id: str
    version: int
    correlation_id: str
    occurred_at: str


@app.post("/v1/inbox")
def inbox(request: Request, event: UpdateEvent):
    require(
        hmac.compare_digest(
            request.headers.get("x-delivery", ""), os.environ["DELIVERY_KEY"]
        )
    )
    require(event.type in ["support.ticket.created.v1", "support.ticket.replied.v1"])
    with Session(engine) as db:
        if db.get(Record, ("receipt", event.id)):
            return {"received": True}
        add(db, "receipt", event.id, event.model_dump())
        notify(db, event.recipient_id, "Support update • " + event.ticket_id)
        add(
            db,
            "audit",
            uid("EV"),
            dict(
                actor="Support",
                action=event.type,
                ref=event.ticket_id,
                at=event.occurred_at,
            ),
        )
        db.commit()
        return {"received": True}


@app.post("/v1/{portal}/extract")
async def extract(portal: str, request: Request, file: UploadFile):
    require(identity(request)["role"] == "Candidate")
    raw = await file.read(2_000_001)
    require(len(raw) <= 2_000_000, "Maximum file size is 2 MB", 422)
    import asyncio
    import sys

    proc = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "backend.parse",
        file.filename or "sample.txt",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        env={"PYTHONDONTWRITEBYTECODE": "1"},
    )
    try:
        result, _ = await asyncio.wait_for(proc.communicate(raw), timeout=9)
        if proc.returncode:
            raise ValueError()
        return json.loads(result)
    except (asyncio.TimeoutError, ValueError):
        if proc.returncode is None:
            proc.kill()
            await proc.wait()
        raise HTTPException(422, "Unreadable document. Enter details manually.")


@app.get("/v1/{portal}/calendar/{ref}")
def interview_calendar(portal: str, request: Request, ref: str):
    with Session(engine) as db:
        a = get(db, "application", ref).data
        require(accessible(identity(request), a) and a["stage"] == "Interview")
        return Response(
            calendar(a["slot"], ref),
            media_type="text/calendar",
            headers={"Content-Disposition": 'attachment; filename="interview.ics"'},
        )


@app.post("/v1/{portal}/imports")
def import_jobs(portal: str, request: Request, c: Command):
    from .imports import check_csv

    actor = identity(request)
    role = actor["role"]
    user = actor["sub"]
    require(role == "Recruiter")
    with Session(engine) as db:
        data = check_csv(
            str(c.fields.get("csv", "")), [j.data for j in rows(db, "job")]
        )
        if c.action == "preview":
            return data
        require(
            c.action == "commit" and not any(d["errors"] for d in data),
            "Fix validation issues before importing",
            422,
        )
        for row in data:
            fields = {
                **row["data"],
                "program": "Professional",
                "employment": "Full-time",
            }
            ref = cycle(db, actor, Command(action="newJob", fields=fields))
            add(
                db,
                "audit",
                uid("EV"),
                dict(actor=user, action="import", ref=ref, at=date()),
            )
        db.commit()
        return {"created": len(data)}


class Application(BaseModel):
    job_id: str
    name: str
    email: str
    city: str
    skills: str
    years: str | int
    bio: str = ""
    confirm: bool


class Booking(BaseModel):
    version: int
    slot: str


class OfferIssue(BaseModel):
    version: int
    reason: str
    note: str = ""


@app.post("/v1/applications")
def submit(request: Request, payload: Application):
    require(identity(request)["role"] == "Candidate")
    return action(
        "candidate",
        request,
        Command(
            action="submit",
            id=payload.job_id,
            fields=payload.model_dump(exclude={"job_id"}),
        ),
    )


@app.post("/v1/interviews/{ref}/book")
def book(ref: str, request: Request, payload: Booking):
    require(identity(request)["role"] == "Candidate")
    return action(
        "candidate",
        request,
        Command(
            action="transition",
            id=ref,
            version=payload.version,
            fields={"stage": "Interview", "slot": payload.slot},
        ),
    )


@app.post("/v1/offers/{ref}/issue")
def issue(ref: str, request: Request, payload: OfferIssue):
    require(identity(request)["role"] == "Manager")
    return action(
        "manager",
        request,
        Command(
            action="transition",
            id=ref,
            version=payload.version,
            fields={"stage": "Offer", "reason": payload.reason, "note": payload.note},
        ),
    )
