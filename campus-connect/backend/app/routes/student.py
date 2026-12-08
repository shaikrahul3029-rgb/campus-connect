"""Everything a student reads. Each query is scoped to the signed-in member's institution."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

from .. import db
from ..http import ApiError, route

STUDENT = ("student",)


def local_now(ctx):
    tz = db.one("SELECT timezone FROM institutions WHERE id=$1", ctx.iid)["timezone"]
    return datetime.now(ZoneInfo(tz))


def timetable_for(ctx, branch_id, semester, section_id=None):
    return db.q("""SELECT e.day, e.start_time, e.end_time, e.is_break, e.label, s.name subject, s.code,
            u.full_name faculty, r.room_number, r.name room_name, r.building, t.title timetable
        FROM timetables t JOIN timetable_entries e ON e.timetable_id=t.id
        LEFT JOIN subjects s ON s.id=e.subject_id LEFT JOIN rooms r ON r.id=e.room_id
        LEFT JOIN institution_members m ON m.id=e.faculty_member_id LEFT JOIN users u ON u.id=m.user_id
        WHERE t.institution_id=$1 AND t.published AND t.branch_id=$2 AND t.semester=$3
          AND (t.section_id IS NULL OR $4::bigint IS NULL OR t.section_id=$4)
        ORDER BY e.day, e.start_time""", ctx.iid, branch_id, semester, section_id)


def exams_for(ctx, upcoming_only=False):
    u = ctx.user
    extra = "AND es.exam_date >= $4" if upcoming_only else ""
    params = [ctx.iid, u["branch_id"], u["semester"]] + ([local_now(ctx).date().isoformat()] if upcoming_only else [])
    return db.q(f"""SELECT es.id, e.name exam, e.exam_type, e.instructions, s.name subject, s.code, es.exam_date, es.start_time,
            es.end_time, es.max_marks, r.room_number, r.building FROM examinations e
        JOIN exam_subjects es ON es.examination_id=e.id JOIN subjects s ON s.id=es.subject_id LEFT JOIN rooms r ON r.id=es.room_id
        WHERE e.institution_id=$1 AND e.published AND e.branch_id=$2 AND e.semester=$3 {extra}
        ORDER BY es.exam_date, es.start_time""", *params)


def assignments_for(ctx):
    u = ctx.user
    return db.q("""SELECT a.id, a.title, a.description, a.due_at, a.max_marks, a.file_id, f.original_name file_name, s.name subject,
            sub.id submission_id, sub.submitted_at, sub.marks, sub.feedback, sub.note, sub.file_id submission_file_id,
            sf.original_name submission_file_name,
            CASE WHEN sub.marks IS NOT NULL THEN 'graded' WHEN sub.id IS NOT NULL THEN 'submitted'
                 WHEN a.due_at < now() THEN 'overdue' ELSE 'pending' END status
        FROM assignments a LEFT JOIN subjects s ON s.id=a.subject_id LEFT JOIN files f ON f.id=a.file_id
        LEFT JOIN assignment_submissions sub ON sub.assignment_id=a.id AND sub.student_member_id=$2
        LEFT JOIN files sf ON sf.id=sub.file_id
        WHERE a.institution_id=$1 AND a.published AND a.branch_id=$3 AND a.semester=$4
          AND (a.section_id IS NULL OR a.section_id=$5)
        ORDER BY a.due_at""", ctx.iid, ctx.mid, u["branch_id"], u["semester"], u["section_id"])


def announcements_for(ctx, limit=50, offset=0):
    u = ctx.user
    audience = "students" if u["role"] == "student" else "faculty"
    return db.q(f"""SELECT a.id, a.title, a.description, a.category, a.priority, a.publish_at, a.file_id, f.original_name file_name
        FROM announcements a LEFT JOIN files f ON f.id=a.file_id
        WHERE a.institution_id=$1 AND a.published AND a.publish_at<=now()
          AND ($3='admin' OR a.audience IN ('all', $2))
          AND ($3<>'student' OR ((a.branch_id IS NULL OR a.branch_id=$4) AND (a.semester IS NULL OR a.semester=$5)))
        ORDER BY a.publish_at DESC LIMIT {int(limit)} OFFSET {int(offset)}""",
                ctx.iid, audience, u["role"], u["branch_id"], u["semester"])


def results_for(ctx):
    return db.q("""SELECT e.name exam, e.exam_type, e.semester, s.name subject, r.marks, es.max_marks, r.remarks, es.exam_date
        FROM results r JOIN exam_subjects es ON es.id=r.exam_subject_id JOIN examinations e ON e.id=es.examination_id
        JOIN subjects s ON s.id=es.subject_id
        WHERE r.institution_id=$1 AND r.student_member_id=$2 AND r.published ORDER BY es.exam_date""", ctx.iid, ctx.mid)


def attendance_for(ctx):
    return db.q("""SELECT s.name subject, count(*) classes, count(*) FILTER (WHERE a.present) attended FROM attendance a
        JOIN subjects s ON s.id=a.subject_id WHERE a.institution_id=$1 AND a.student_member_id=$2
        GROUP BY s.name ORDER BY s.name""", ctx.iid, ctx.mid)


def coding_stats(ctx):
    s = db.one("""SELECT count(DISTINCT problem_id) attempted,
            count(DISTINCT problem_id) FILTER (WHERE status='accepted') solved,
            count(*) FILTER (WHERE status='accepted') ok, count(*) FILTER (WHERE status<>'not_run') graded
        FROM coding_submissions WHERE institution_id=$1 AND student_member_id=$2""", ctx.iid, ctx.mid)
    total = db.one("SELECT count(*) n FROM coding_problems WHERE institution_id=$1", ctx.iid)["n"]
    solved = db.q("""SELECT p.points, p.language FROM coding_problems p WHERE p.institution_id=$1 AND EXISTS
        (SELECT 1 FROM coding_submissions s WHERE s.problem_id=p.id AND s.student_member_id=$2 AND s.status='accepted')""",
                  ctx.iid, ctx.mid)
    points = sum(p["points"] for p in solved)
    badges = [name for name, earned in [("First solve", len(solved) >= 1), ("Five solved", len(solved) >= 5),
              ("100 points", points >= 100), ("Polyglot: 3 languages", len({p["language"] for p in solved}) >= 3)] if earned]
    return {"attempted": s["attempted"], "solved": s["solved"], "total": total, "points": points, "achievements": badges,
            "accuracy": round(100 * s["ok"] / s["graded"]) if s["graded"] else None,
            "progress": round(100 * s["solved"] / total) if total else None}


def streak(ctx):
    today = local_now(ctx).date()
    db.q("INSERT INTO login_activity (institution_id, member_id, day) VALUES ($1,$2,$3) ON CONFLICT DO NOTHING",
         ctx.iid, ctx.mid, today)
    days = {r["day"] for r in db.q("SELECT day FROM login_activity WHERE member_id=$1 ORDER BY day DESC LIMIT 400", ctx.mid)}
    n = 0
    while (today - timedelta(days=n)).isoformat() in days:
        n += 1
    return n


def performance(ctx):
    results, attendance, items = results_for(ctx), attendance_for(ctx), assignments_for(ctx)
    average = round(sum(100 * r["marks"] / r["max_marks"] for r in results) / len(results), 1) if results else None
    classes = sum(a["classes"] for a in attendance)
    pct = round(100 * sum(a["attended"] for a in attendance) / classes, 1) if classes else None
    submitted = sum(1 for a in items if a["submission_id"])
    db.q("""INSERT INTO student_performance (institution_id, student_member_id, average_marks, attendance_pct, assignments_submitted)
            VALUES ($1,$2,$3,$4,$5) ON CONFLICT (student_member_id) DO UPDATE SET average_marks=excluded.average_marks,
            attendance_pct=excluded.attendance_pct, assignments_submitted=excluded.assignments_submitted, updated_at=now()""",
         ctx.iid, ctx.mid, average, pct, submitted)
    return {"average_marks": average, "attendance_pct": pct, "submitted": submitted,
            "pending": sum(1 for a in items if a["status"] in ("pending", "overdue")),
            "results": results, "attendance": attendance, "assignments": items, "coding": coding_stats(ctx)}


@route("GET", "/api/student/dashboard", roles=STUDENT)
def dashboard(ctx):
    now, u = local_now(ctx), ctx.user
    perf = performance(ctx)
    perf["login_streak"] = streak(ctx)
    items = perf.pop("assignments")
    return {**perf,
            "today": [e for e in timetable_for(ctx, u["branch_id"], u["semester"], u["section_id"]) if e["day"] == now.isoweekday()],
            "exams": exams_for(ctx, True)[:5], "announcements": announcements_for(ctx, 4),
            "pending_assignments": [a for a in items if a["status"] == "pending"][:5],
            "syllabus": db.q("""SELECT y.id, y.title, y.file_id, y.downloadable, s.name subject FROM syllabus y JOIN subjects s ON s.id=y.subject_id
                WHERE y.institution_id=$1 AND s.branch_id=$2 AND s.semester=$3 ORDER BY y.created_at DESC LIMIT 4""",
                             ctx.iid, u["branch_id"], u["semester"]),
            "events": db.q("SELECT * FROM events WHERE institution_id=$1 AND COALESCE(ends_at, starts_at) >= now() ORDER BY starts_at LIMIT 4", ctx.iid)}


@route("GET", "/api/student/timetable")
def timetable(ctx):
    u = ctx.user
    try:
        branch = int(ctx.query.get("branch_id") or u["branch_id"] or 0)
        semester = int(ctx.query.get("semester") or u["semester"] or 0)
    except ValueError:
        raise ApiError(422, "branch_id and semester must be numbers")
    own = branch == u["branch_id"] and semester == u["semester"]
    return {"today": local_now(ctx).isoweekday(), "branch_id": branch, "semester": semester,
            "branches": db.q("SELECT id, name FROM branches WHERE institution_id=$1 ORDER BY name", ctx.iid),
            "entries": timetable_for(ctx, branch, semester, u["section_id"] if own else None)}


@route("GET", "/api/student/examinations", roles=STUDENT)
def examinations(ctx):
    return {"schedule": exams_for(ctx), "results": results_for(ctx)}


@route("GET", "/api/student/assignments", roles=STUDENT)
def assignments(ctx):
    return assignments_for(ctx)


@route("GET", "/api/student/performance", roles=STUDENT)
def performance_route(ctx):
    return performance(ctx)


class Submission(BaseModel):
    file_id: int | None = None
    note: str | None = Field(None, max_length=3000)


@route("POST", "/api/student/assignments/{id:int}/submit", roles=STUDENT, body=Submission)
def submit(ctx):
    b: Submission = ctx.body
    a = next((x for x in assignments_for(ctx) if x["id"] == ctx.params["id"]), None)
    if not a:
        raise ApiError(404, "Assignment not found")
    if a["status"] == "graded":
        raise ApiError(409, "This assignment has already been graded")
    if not b.file_id and not (b.note or "").strip():
        raise ApiError(422, "Attach a file or write an answer")
    if b.file_id and not db.one("SELECT 1 ok FROM files WHERE id=$1 AND owner_member_id=$2 AND purpose='submission'",
                                b.file_id, ctx.mid):
        raise ApiError(422, "Upload your file again")
    db.q("""INSERT INTO assignment_submissions (institution_id, assignment_id, student_member_id, file_id, note) VALUES ($1,$2,$3,$4,$5)
            ON CONFLICT (assignment_id, student_member_id) DO UPDATE SET file_id=excluded.file_id, note=excluded.note, submitted_at=now()""",
         ctx.iid, a["id"], ctx.mid, b.file_id, b.note)
    ctx.log("submit", "assignment", a["id"], a["title"])
    return {"ok": True}


@route("GET", "/api/announcements")
def announcements(ctx):
    _, size, offset = ctx.page(20, 100)
    return announcements_for(ctx, size, offset)


@route("GET", "/api/events")
def events(ctx):
    _, size, offset = ctx.page(30, 100)
    return db.q(f"SELECT * FROM events WHERE institution_id=$1 AND COALESCE(ends_at, starts_at) >= now() - interval '1 day' "
                f"ORDER BY starts_at LIMIT {size} OFFSET {offset}", ctx.iid)


@route("GET", "/api/campus/rooms")
def rooms(ctx):
    page, size, offset = ctx.page(24)
    where = """r.institution_id=$1 AND ($2='' OR r.category=$2)
               AND ($3='' OR concat_ws(' ', r.room_number, r.name, r.building, r.description, r.facilities, d.name, r.category) ILIKE '%'||$3||'%')"""
    params = [ctx.iid, ctx.query.get("category", ""), ctx.query.get("q", "").strip()]
    base = f"FROM rooms r LEFT JOIN departments d ON d.id=r.department_id WHERE {where}"
    return {"total": db.one(f"SELECT count(*) n {base}", *params)["n"], "page": page, "page_size": size,
            "items": db.q(f"SELECT r.*, d.name department {base} ORDER BY r.building, r.floor, r.room_number LIMIT {size} OFFSET {offset}", *params)}


@route("GET", "/api/campus/map")
def campus_map(ctx):
    return {"map": db.one("SELECT * FROM campus_maps WHERE institution_id=$1 ORDER BY id DESC LIMIT 1", ctx.iid),
            "pins": db.q("SELECT id, room_number, name, building, floor, category, map_x, map_y FROM rooms "
                         "WHERE institution_id=$1 AND map_x IS NOT NULL AND map_y IS NOT NULL", ctx.iid)}


@route("GET", "/api/library/syllabus")
def library(ctx):
    """Syllabus and study materials, filterable by department, branch, year, semester and subject."""
    where = """s.institution_id=$1 AND ($2='' OR s.semester::text=$2) AND ($3='' OR s.branch_id::text=$3)
               AND ($4='' OR concat_ws(' ', s.name, s.code, x.title) ILIKE '%'||$4||'%')"""
    params = [ctx.iid, ctx.query.get("semester", ""), ctx.query.get("branch_id", ""), ctx.query.get("q", "").strip()]
    sql = lambda table, kind: f"""SELECT x.id, x.title, {kind} kind, x.file_id, x.downloadable, s.name subject, s.code, s.semester,
        (s.semester+1)/2 AS year, b.name branch, d.name department, f.original_name file_name, x.created_at FROM {table} x
        JOIN subjects s ON s.id=x.subject_id JOIN branches b ON b.id=s.branch_id JOIN departments d ON d.id=b.department_id
        JOIN files f ON f.id=x.file_id WHERE {where}"""
    return {"items": db.q(f"{sql('syllabus', chr(39) + 'Syllabus' + chr(39))} UNION ALL {sql('study_materials', 'x.kind')} "
                          "ORDER BY semester, subject, title LIMIT 500", *params),
            "branches": db.q("SELECT id, name FROM branches WHERE institution_id=$1 ORDER BY name", ctx.iid)}
