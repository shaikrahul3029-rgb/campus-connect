"""Faculty and admin management: generic CRUD plus members, attendance, grading and logs."""
import json
from datetime import date

from pydantic import BaseModel, Field

from .. import db
from ..http import ApiError, PERMISSIONS, route
from ..notify import notify
from ..resources import RESOURCES, after_save, validate

STAFF = ("faculty", "admin")


def resource(ctx):
    key = ctx.params["resource"]
    if key not in RESOURCES:
        raise ApiError(404, "Unknown resource")
    return key, RESOURCES[key]


@route("GET", "/api/faculty/meta", roles=STAFF)
def meta(ctx):
    return {"permissions": PERMISSIONS, "resources": {
        k: {"title": r["title"], "fields": r["fields"], "can_manage": ctx.can(r["perm"])}
        for k, r in RESOURCES.items() if k != "timetable"}}


@route("GET", "/api/faculty/lookup/{resource}", roles=STAFF)
def lookup(ctx):
    """Id and label pairs for dropdowns."""
    name = ctx.params["resource"]
    if name in ("students", "faculty-members"):
        roles = "('student')" if name == "students" else "('faculty','admin')"
        return db.q(f"""SELECT m.id, u.full_name||' ('||m.person_code||')' label, m.branch_id FROM institution_members m
                        JOIN users u ON u.id=m.user_id WHERE m.institution_id=$1 AND m.role IN {roles}
                        AND m.status='active' ORDER BY u.full_name""", ctx.iid)
    key, r = resource(ctx)
    # only dropdown targets are open to all staff; anything else (e.g. marks) needs the permission
    if key not in {f["target"] for x in RESOURCES.values() for f in x["fields"] if f["kind"] == "ref"}:
        ctx.require(r["perm"])
    return db.q(f"SELECT t.id, {r['label']} AS label FROM {r['table']} t WHERE t.institution_id=$1 ORDER BY 2 LIMIT 2000", ctx.iid)


@route("GET", "/api/faculty/{resource}", roles=STAFF)
def listing(ctx):
    _, r = resource(ctx)
    ctx.require(r["perm"])
    page, size, offset = ctx.page()
    where, params = "t.institution_id=$1", [ctx.iid]
    if search := ctx.query.get("q", "").strip():
        params.append(f"%{search}%")
        where += f" AND (row_to_json(t)::text ILIKE ${len(params)} OR {r['label']} ILIKE ${len(params)})"
    # optional equality filters on real fields, e.g. ?timetable_id=3
    for f in r["fields"]:
        if f["kind"] == "ref" and ctx.query.get(f["name"]):
            params.append(ctx.query[f["name"]])
            where += f" AND t.{f['name']}=${len(params)}"
    total = db.one(f"SELECT count(*) n FROM {r['table']} t WHERE {where}", *params)["n"]
    items = db.q(f"SELECT t.*, {r['label']} AS _label FROM {r['table']} t WHERE {where} ORDER BY t.id DESC "
                 f"LIMIT {size} OFFSET {offset}", *params)
    return {"items": items, "total": total, "page": page, "page_size": size}


def _body(ctx, r):
    data = r["model"].model_validate_json(ctx.raw or b"{}").model_dump(mode="json")
    if r["table"] == "announcements" and not data.get("publish_at"):
        data.pop("publish_at")
    return data


@route("POST", "/api/faculty/{resource}", roles=STAFF)
def create(ctx):
    key, r = resource(ctx)
    ctx.require(r["perm"])
    data = _body(ctx, r)
    with db.transaction():
        validate(ctx, key, data)
        row = db.insert(r["table"], {**data, "institution_id": ctx.iid})
        after_save(ctx, key, row)
        ctx.log("create", r["table"], row["id"], json.dumps(data)[:200])
    return row


def _existing(ctx, r):
    row = db.one(f"SELECT * FROM {r['table']} WHERE id=$1 AND institution_id=$2", ctx.params["id"], ctx.iid)
    if not row:
        raise ApiError(404, "Record not found")
    return row


@route("PUT", "/api/faculty/{resource}/{id:int}", roles=STAFF)
def edit(ctx):
    key, r = resource(ctx)
    ctx.require(r["perm"])
    old = _existing(ctx, r)
    data = _body(ctx, r)
    with db.transaction():
        validate(ctx, key, data, old)
        row = db.update(r["table"], data, old["id"], ctx.iid)
        after_save(ctx, key, row, old)
        ctx.log("update", r["table"], row["id"], json.dumps(data)[:200])
    return row


@route("DELETE", "/api/faculty/{resource}/{id:int}", roles=STAFF)
def delete(ctx):
    _, r = resource(ctx)
    ctx.require(r["perm"])
    old = _existing(ctx, r)
    db.q(f"DELETE FROM {r['table']} WHERE id=$1 AND institution_id=$2", old["id"], ctx.iid)
    ctx.log("delete", r["table"], old["id"], str(old.get("title") or old.get("name") or ""))
    return {"ok": True}


# ---- people -----------------------------------------------------------------
class MemberUpdate(BaseModel):
    status: str = Field(pattern="^(active|pending|disabled)$")
    role: str = Field(pattern="^(student|faculty|admin)$")
    permissions: list[str] = []
    branch_id: int | None = None
    section_id: int | None = None
    year: int | None = Field(None, ge=1, le=12)
    semester: int | None = Field(None, ge=1, le=12)


@route("GET", "/api/faculty/members", roles=STAFF)
def members(ctx):
    admin = ctx.user["role"] == "admin"
    if not admin:
        ctx.require("students")
    page, size, offset = ctx.page()
    where = "m.institution_id=$1 AND (u.full_name ILIKE $2 OR m.person_code ILIKE $2 OR u.email ILIKE $2)"
    if not admin:
        where += " AND m.role='student'"
    params = [ctx.iid, f"%{ctx.query.get('q', '')}%"]
    total = db.one(f"SELECT count(*) n FROM institution_members m JOIN users u ON u.id=m.user_id WHERE {where}", *params)["n"]
    items = db.q(f"""SELECT m.id, m.role, m.status, m.permissions, m.person_code, m.branch_id, m.section_id, m.year, m.semester,
                     u.full_name, u.email, u.phone, b.name branch, s.name section FROM institution_members m
                     JOIN users u ON u.id=m.user_id LEFT JOIN branches b ON b.id=m.branch_id LEFT JOIN sections s ON s.id=m.section_id
                     WHERE {where} ORDER BY (m.status='pending') DESC, u.full_name LIMIT {size} OFFSET {offset}""", *params)
    return {"items": items, "total": total, "page": page, "page_size": size}


@route("PUT", "/api/faculty/members/{id:int}", roles=STAFF, body=MemberUpdate)
def edit_member(ctx):
    b: MemberUpdate = ctx.body
    m = db.one("SELECT * FROM institution_members WHERE id=$1 AND institution_id=$2", ctx.params["id"], ctx.iid)
    if not m:
        raise ApiError(404, "Member not found")
    data = b.model_dump()
    if ctx.user["role"] != "admin":
        ctx.require("students")
        if m["role"] != "student" or b.role != "student":
            raise ApiError(403, "Only an administrator can manage staff accounts")
        data["permissions"] = []
    if m["id"] == ctx.mid and (b.role != "admin" or b.status != "active"):
        raise ApiError(422, "You cannot remove your own administrator access")
    if bad := set(data["permissions"]) - set(PERMISSIONS):
        raise ApiError(422, f"Unknown permission: {', '.join(bad)}")
    if b.role != "faculty":
        data["permissions"] = PERMISSIONS if b.role == "admin" else []
    if b.section_id and not db.one("SELECT 1 ok FROM sections WHERE id=$1 AND branch_id=$2 AND institution_id=$3",
                                   b.section_id, b.branch_id, ctx.iid):
        raise ApiError(422, "That section does not belong to the selected branch")
    db.update("institution_members", data, m["id"], ctx.iid)
    ctx.log("update", "member", m["id"], f"{b.role}/{b.status} {','.join(data['permissions'])}")
    return {"ok": True}


# ---- attendance -------------------------------------------------------------
class Mark(BaseModel):
    student_member_id: int
    present: bool


class Attendance(BaseModel):
    subject_id: int
    class_date: date
    marks: list[Mark] = Field(min_length=1, max_length=500)


@route("GET", "/api/faculty/attendance-sheet", roles=STAFF)
def attendance_sheet(ctx):
    ctx.require("students")
    subject = db.one("SELECT * FROM subjects WHERE id=$1 AND institution_id=$2", ctx.query.get("subject_id", 0), ctx.iid)
    if not subject:
        raise ApiError(404, "Subject not found")
    return db.q("""SELECT m.id student_member_id, u.full_name, m.person_code, a.present FROM institution_members m
                   JOIN users u ON u.id=m.user_id
                   LEFT JOIN attendance a ON a.student_member_id=m.id AND a.subject_id=$2 AND a.class_date=$3
                   WHERE m.institution_id=$1 AND m.role='student' AND m.status='active' AND m.branch_id=$4 AND m.semester=$5
                   ORDER BY m.person_code""",
                ctx.iid, subject["id"], ctx.query.get("date", date.today().isoformat()), subject["branch_id"], subject["semester"])


@route("POST", "/api/faculty/attendance", roles=STAFF, body=Attendance)
def save_attendance(ctx):
    ctx.require("students")
    b: Attendance = ctx.body
    subject = db.one("SELECT * FROM subjects WHERE id=$1 AND institution_id=$2", b.subject_id, ctx.iid)
    if not subject:
        raise ApiError(404, "Subject not found")
    with db.transaction():
        for m in b.marks:
            if not db.one("SELECT 1 ok FROM institution_members WHERE id=$1 AND institution_id=$2 AND role='student' AND branch_id=$3",
                          m.student_member_id, ctx.iid, subject["branch_id"]):
                raise ApiError(422, "A student in this list does not belong to the subject's branch")
            db.q("""INSERT INTO attendance (institution_id, student_member_id, subject_id, class_date, present) VALUES ($1,$2,$3,$4,$5)
                    ON CONFLICT (student_member_id, subject_id, class_date) DO UPDATE SET present=excluded.present""",
                 ctx.iid, m.student_member_id, b.subject_id, b.class_date, m.present)
        ctx.log("save", "attendance", b.subject_id, f"{b.class_date} ({len(b.marks)} students)")
    return {"saved": len(b.marks)}


# ---- grading ----------------------------------------------------------------
class Grade(BaseModel):
    marks: float = Field(ge=0)
    feedback: str | None = Field(None, max_length=2000)


@route("GET", "/api/faculty/assignments/{id:int}/submissions", roles=STAFF)
def submissions(ctx):
    ctx.require("assignments")
    return db.q("""SELECT s.*, u.full_name, m.person_code, f.original_name file_name, a.max_marks, a.due_at,
                   s.submitted_at > a.due_at late FROM assignment_submissions s JOIN assignments a ON a.id=s.assignment_id
                   JOIN institution_members m ON m.id=s.student_member_id JOIN users u ON u.id=m.user_id
                   LEFT JOIN files f ON f.id=s.file_id WHERE s.assignment_id=$1 AND s.institution_id=$2 ORDER BY u.full_name""",
                ctx.params["id"], ctx.iid)


@route("PUT", "/api/faculty/submissions/{id:int}", roles=STAFF, body=Grade)
def grade(ctx):
    ctx.require("assignments")
    s = db.one("""SELECT s.*, a.max_marks, a.title FROM assignment_submissions s JOIN assignments a ON a.id=s.assignment_id
                  WHERE s.id=$1 AND s.institution_id=$2""", ctx.params["id"], ctx.iid)
    if not s:
        raise ApiError(404, "Submission not found")
    if ctx.body.marks > s["max_marks"]:
        raise ApiError(422, f"Marks cannot exceed {s['max_marks']:g}")
    db.update("assignment_submissions", ctx.body.model_dump(), s["id"], ctx.iid)
    notify(ctx.iid, "assignment", f"Graded: {s['title']}", "", "/assignments", member_id=s["student_member_id"])
    ctx.log("grade", "assignment_submissions", s["id"], s["title"])
    return {"ok": True}


# ---- overview, logs, manual notifications ------------------------------------
@route("GET", "/api/faculty/overview", roles=STAFF)
def overview(ctx):
    counts = db.one("""SELECT
        (SELECT count(*) FROM institution_members WHERE institution_id=$1 AND role='student' AND status='active') students,
        (SELECT count(*) FROM institution_members WHERE institution_id=$1 AND role<>'student' AND status='active') staff,
        (SELECT count(*) FROM institution_members WHERE institution_id=$1 AND status='pending') pending_approvals,
        (SELECT count(*) FROM rooms WHERE institution_id=$1) rooms,
        (SELECT count(*) FROM assignments WHERE institution_id=$1 AND published) published_assignments,
        (SELECT count(*) FROM assignment_submissions WHERE institution_id=$1 AND marks IS NULL) to_grade""", ctx.iid)
    codes = None
    if ctx.user["role"] == "admin":
        codes = db.one("SELECT student_code, faculty_code FROM institutions WHERE id=$1", ctx.iid)
    return {"counts": counts, "codes": codes}


@route("GET", "/api/faculty/logs", roles=("admin",))
def logs(ctx):
    page, size, offset = ctx.page()
    total = db.one("SELECT count(*) n FROM activity_logs WHERE institution_id=$1", ctx.iid)["n"]
    items = db.q(f"""SELECT l.*, u.full_name FROM activity_logs l LEFT JOIN institution_members m ON m.id=l.member_id
                     LEFT JOIN users u ON u.id=m.user_id WHERE l.institution_id=$1 ORDER BY l.id DESC
                     LIMIT {size} OFFSET {offset}""", ctx.iid)
    return {"items": items, "total": total, "page": page, "page_size": size}


class Broadcast(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    body: str = Field("", max_length=300)
    branch_id: int | None = None
    semester: int | None = Field(None, ge=1, le=12)


@route("POST", "/api/faculty/notifications", roles=STAFF, body=Broadcast)
def broadcast(ctx):
    ctx.require("announcements")
    b = ctx.body
    notify(ctx.iid, "announcement", b.title, b.body, "/announcements", branch_id=b.branch_id, semester=b.semester)
    ctx.log("send", "notification", None, b.title)
    return {"ok": True}
