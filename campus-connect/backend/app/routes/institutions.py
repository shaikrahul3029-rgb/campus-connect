import re
import secrets
import zoneinfo

from pydantic import BaseModel, Field, field_validator

from .. import db
from ..http import ApiError, PERMISSIONS, route
from ..resources import MODULES
from .auth import Account, create_user


class Dept(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    branches: list[str] = Field(default_factory=list, max_length=30)


class Profile(BaseModel):
    name: str = Field(min_length=3, max_length=150)
    institution_type: str = Field(pattern="^(school|college|university|institute)$")
    address: str = Field(min_length=5, max_length=500)
    description: str | None = Field(None, max_length=2000)
    contact_email: str | None = Field(None, max_length=200)
    contact_phone: str | None = Field(None, max_length=30)
    academic_year: str = Field(min_length=4, max_length=20)
    timezone: str = "Asia/Kolkata"

    @field_validator("timezone")
    @classmethod
    def tz(cls, v):
        if v not in zoneinfo.available_timezones():
            raise ValueError("Unknown time zone")
        return v


class NewInstitution(Profile):
    departments: list[Dept] = Field(min_length=1, max_length=30)
    admin: Account
    admin_staff_id: str = Field(min_length=1, max_length=40)


class ProfileUpdate(Profile):
    logo_file_id: int | None = None


def slugify(name):
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:60] or "college"
    slug, n = base, 2
    while db.one("SELECT 1 ok FROM institutions WHERE slug=$1", slug):
        slug, n = f"{base}-{n}", n + 1
    return slug


def code(prefix):
    return prefix + "-" + "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(8))


@route("POST", "/api/institutions", public=True, body=NewInstitution)
def create(ctx):
    b: NewInstitution = ctx.body
    ctx.limit("new-institution", 5, 3600)
    with db.transaction():
        inst = db.insert("institutions", {**b.model_dump(exclude={"departments", "admin", "admin_staff_id"}),
                                          "slug": slugify(b.name), "student_code": code("STU"), "faculty_code": code("FAC")})
        for d in b.departments:
            dept = db.insert("departments", {"institution_id": inst["id"], "name": d.name.strip()})
            for branch in filter(str.strip, d.branches):
                db.insert("branches", {"institution_id": inst["id"], "department_id": dept["id"], "name": branch.strip()})
        user = create_user(b.admin)
        member = db.insert("institution_members", {"institution_id": inst["id"], "user_id": user["id"], "role": "admin",
                                                   "person_code": b.admin_staff_id, "permissions": PERMISSIONS})
        db.insert("activity_logs", {"institution_id": inst["id"], "member_id": member["id"], "action": "create",
                                    "entity": "institution", "entity_id": inst["id"], "summary": b.name})
    return {"slug": inst["slug"], "portal_path": f"/college/{inst['slug']}",
            "student_code": inst["student_code"], "faculty_code": inst["faculty_code"]}


PUBLIC = "id, name, slug, institution_type, address, description, contact_email, contact_phone, academic_year, timezone, logo_file_id"


@route("GET", "/api/institutions/{slug}", public=True)
def portal(ctx):
    inst = db.one(f"SELECT {PUBLIC} FROM institutions WHERE slug=$1", ctx.params["slug"])
    if not inst:
        raise ApiError(404, "College not found")
    return inst


@route("PUT", "/api/institutions/{id:int}", roles=("admin",), body=ProfileUpdate)
def edit(ctx):
    if ctx.params["id"] != ctx.iid:
        raise ApiError(403, "You can only manage your own institution")
    data = ctx.body.model_dump()
    logo = data["logo_file_id"]
    old = db.one("SELECT logo_file_id FROM institutions WHERE id=$1", ctx.iid)
    if logo and logo != old["logo_file_id"] and not db.one(
            "SELECT 1 ok FROM files WHERE id=$1 AND institution_id=$2 AND purpose='logo'", logo, ctx.iid):
        raise ApiError(422, "Upload the logo again")
    sets = ",".join(f"{k}=${i + 1}" for i, k in enumerate(data))
    db.q(f"UPDATE institutions SET {sets} WHERE id=${len(data) + 1}", *data.values(), ctx.iid)
    ctx.log("update", "institution", ctx.iid, data["name"])
    return db.one("SELECT * FROM institutions WHERE id=$1", ctx.iid)


class Toggle(BaseModel):
    enabled: bool


@route("GET", "/api/modules")
def modules(ctx):
    on = {r["module_key"] for r in db.q("SELECT module_key FROM institution_modules WHERE institution_id=$1 AND enabled", ctx.iid)}
    return [{"key": k, "name": v, "enabled": k in on} for k, v in MODULES.items()]


@route("PUT", "/api/modules/{key}", roles=("admin",), body=Toggle)
def toggle(ctx):
    key = ctx.params["key"]
    if key not in MODULES:
        raise ApiError(404, "Unknown module")
    db.q("""INSERT INTO institution_modules (institution_id, module_key, enabled) VALUES ($1,$2,$3)
            ON CONFLICT (institution_id, module_key) DO UPDATE SET enabled=excluded.enabled""", ctx.iid, key, ctx.body.enabled)
    ctx.log("enable" if ctx.body.enabled else "disable", "module", None, MODULES[key])
    return {"ok": True}
