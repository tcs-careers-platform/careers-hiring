"""Simulation contracts. No external deliveries or real provider endpoints."""

from datetime import UTC, datetime, timedelta

events = {
    "Submitted": ("ATS", "Application receipt"),
    "Assessment": ("Assessment", "Exercise assigned"),
    "Interview": ("Calendar", "Interview reserved"),
    "Scheduling": ("Calendar", "Scheduling opened"),
    "Offer": ("ESign", "Offer issued"),
    "Verification": ("Verification", "Consent recorded"),
    "Joined": ("HRIS", "Employee handoff"),
    "Withdrawn": ("ATS", "Withdrawal recorded"),
}
checklist = {
    "Candidate": [
        "Confirm contact details",
        "Review joining instructions",
        "Confirm attendance",
    ],
    "HR": ["Confirm start date", "Reserve equipment", "Arrange induction"],
}


def event(stage, ref, when):
    provider, label = events[stage]
    return dict(provider=provider, label=label, ref=ref, at=when, status="Simulated")


def calendar(slot, ref):
    dt = datetime.fromisoformat(slot)
    fmt = "%Y%m%dT%H%M%SZ"
    import re

    if not re.fullmatch(r"[a-zA-Z0-9-]+", ref):
        raise ValueError()
    start = dt.astimezone(UTC)
    return "\r\n".join(
        [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//Careers Demo//EN",
            "BEGIN:VEVENT",
            f"UID:{ref}@careers.example.invalid",
            "DTSTAMP:" + datetime.now(UTC).strftime(fmt),
            "DTSTART:" + start.strftime(fmt),
            "DTEND:" + (start + timedelta(minutes=45)).strftime(fmt),
            "SUMMARY:Interview practice (demo)",
            "DESCRIPTION:Join via your fictional hiring workspace.",
            "BEGIN:VALARM",
            "TRIGGER:-PT15M",
            "ACTION:DISPLAY",
            "DESCRIPTION:Interview starts in 15 minutes",
            "END:VALARM",
            "END:VEVENT",
            "END:VCALENDAR",
            "",
        ]
    )
