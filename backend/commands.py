"""Explicit routing. All handlers run in the transaction opened by the API."""

from fastapi import HTTPException

from . import intake, openings, pipeline, profiles
from .domain import Command

handlers = {
    "profile": profiles.handle,
    "save": profiles.handle,
    "search": profiles.handle,
    "read": profiles.handle,
    "settings": profiles.handle,
    "newJob": openings.handle,
    "publish": openings.handle,
    "pause": openings.handle,
    "close": openings.handle,
    "reopen": openings.handle,
    "return": openings.handle,
    "newDrive": openings.handle,
    "register": intake.handle,
    "driveApply": intake.handle,
    "draft": intake.handle,
    "submit": intake.handle,
    "checklist": pipeline.handle,
    "bulk": pipeline.handle,
    "transition": pipeline.handle,
    "message": pipeline.handle,
    "note": pipeline.handle,
}


def cycle(db, actor, c: Command):
    handler = handlers.get(c.action)
    if handler is None:
        raise HTTPException(422, "Unknown action")
    return handler(db, actor, c)
