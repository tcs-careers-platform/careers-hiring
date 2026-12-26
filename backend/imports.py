import csv
import io

from fastapi import HTTPException

from .seed import catalog, cities


def check_csv(raw, jobs):
    if len(raw) > 100000:
        raise HTTPException(422, "Use a CSV smaller than 100 KB.")
    keys = [
        "title",
        "category",
        "city",
        "mode",
        "skills",
        "description",
        "years",
        "maximum",
        "seats",
        "days",
    ]
    reader = csv.DictReader(io.StringIO(raw.lstrip("\ufeff")))
    if reader.fieldnames != keys:
        raise HTTPException(
            422, "Use the columns in the sample CSV, in the same order."
        )
    seen = {
        (j["title"].lower(), j["city"].lower()) for j in jobs if j["status"] != "Closed"
    }
    output = []
    for i, row in enumerate(reader, 2):
        if i > 51:
            raise HTTPException(422, "Limit imports to 50 roles at a time.")
        if any(not row.get(k) or not row[k].strip() for k in keys) or None in row:
            raise HTTPException(422, f"Row {i} has missing or extra fields.")
        row = {k: v.strip() for k, v in row.items()}
        name = (row["title"].lower(), row["city"].lower())
        errors = []
        if name in seen:
            errors.append("Duplicate title and city")
        seen.add(name)
        if row["city"] not in cities:
            errors.append("Unknown city")
        if row["category"] not in catalog:
            errors.append("Unknown category")
        if row["mode"] not in ["Hybrid", "Remote", "On-site"]:
            errors.append("Unknown mode")
        if not all(
            row[k].isascii() and row[k].isdigit() and len(row[k]) <= 5
            for k in keys[-4:]
        ) or not (
            0 <= int(row["years"]) <= int(row["maximum"]) <= 60
            and 1 <= int(row["days"]) <= 365
            and 1 <= int(row["seats"]) <= 10000
        ):
            errors.append("Check numeric values")
        if any(len(v) > 5000 for v in row.values()):
            errors.append("Text too long")
        output.append(dict(line=i, data=row, errors=errors))
    if not output:
        raise HTTPException(422, "Include at least one opening.")
    return output
