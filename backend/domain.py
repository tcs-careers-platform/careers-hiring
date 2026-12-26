from pydantic import BaseModel, Field

from .storage import require


class Command(BaseModel):
    action: str = Field(max_length=50)
    id: str = Field(default="", max_length=80)
    version: int | None = None
    fields: dict[str, str | bool | int] = {}

    def val(self, key, required=True):
        s = str(self.fields.get(key, "")).strip()
        require((s or not required) and len(s) <= 5000, "Check " + key, 422)
        return s

    def number(self, k, low=0, high=10000):
        v = self.val(k)
        require(v.isdigit() and len(v) < 7 and low <= int(v) <= high, "Check " + k, 422)
        return int(v)


def update(obj, cmd, **changes):
    require(
        cmd.version == obj.version, "Updated elsewhere. Refresh and try again.", 409
    )
    obj.data = {**obj.data, **changes}
