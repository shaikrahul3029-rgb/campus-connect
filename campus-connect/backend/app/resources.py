"""One declarative table drives validation, permissions, CRUD and the faculty UI forms."""
from datetime import date, datetime, time
from typing import Literal, Optional

from pydantic import AwareDatetime, ConfigDict, Field, create_model

from . import db
from .http import ApiError
from .notify import notify

ROOM_CATEGORIES = ["Classroom", "Computer Lab", "Physics Lab", "Chemistry Lab", "Library", "Principal Office",
                   "Faculty Room", "Administrative Office", "Seminar Hall", "Auditorium", "Canteen", "Other"]
LANGUAGES = ["Python", "C", "Java", "C++", "HTML/CSS", "Fundamentals"]
MODULES = {"library": "Library", "bus": "Bus Routes", "hostel": "Hostel Information", "placements": "Placement Updates",
           "clubs": "Clubs and Activities", "attendance": "Attendance", "resources": "Study Resources"}


def F(name, kind="str", req=True, label=None, **extra):
    return {"name": name, "kind": kind, "required": req, "label": label or name.replace("_", " ").capitalize(), **extra}


def ref(name, target, req=True, label=None):
    return F(name, "ref", req, label or name.removesuffix("_id").replace("_", " ").capitalize(), target=target)


def choice(name, options, **kw):
    return F(name, "enum", options=options, **kw)


SEM = lambda req=True: F("semester", "int", req, min=1, max=12)
published = F("published", "bool", False)
FILE = lambda req, **kw: F("file_id", "file", req, "File", **kw)

# label: SQL expression (table alias t) shown in dropdowns and lists
RESOURCES = {
    "departments": dict(title="Departments", table="departments", perm="academics", label="t.name",
                        fields=[F("name"), F("code", req=False)]),
    "branches": dict(title="Branches", table="branches", perm="academics", label="t.name",
                     fields=[ref("department_id", "departments"), F("name"), F("code", req=False)]),
    "sections": dict(title="Sections", table="sections", perm="academics",
                     label="(SELECT name FROM branches b WHERE b.id=t.branch_id)||' - '||t.name",
                     fields=[ref("branch_id", "branches"), F("name")]),
    "subjects": dict(title="Subjects", table="subjects", perm="academics", label="t.code||' '||t.name",
                     fields=[ref("branch_id", "branches"), SEM(), F("name"), F("code")]),
    "rooms": dict(title="Rooms", table="rooms", perm="rooms", label="t.room_number||' '||t.name",
                  fields=[F("room_number"), F("name"), F("building"), F("floor", "int", min=-5, max=100),
                          ref("department_id", "departments", False), choice("category", ROOM_CATEGORIES),
                          F("description", "text", False), F("facilities", "text", False),
                          F("opening_hours", req=False), F("map_x", "num", False, "Map position X (%)", min=0, max=100),
                          F("map_y", "num", False, "Map position Y (%)", min=0, max=100)]),
    "campus-maps": dict(title="Campus Maps", table="campus_maps", perm="map", label="t.title",
                        fields=[F("title"), FILE(True, purpose="map", accept="image/png,image/jpeg,image/webp")]),
    "timetables": dict(title="Timetables", table="timetables", perm="timetable", label="t.title",
                       fields=[F("title"), ref("branch_id", "branches"), SEM(), ref("section_id", "sections", False), published]),
    "timetable-entries": dict(title="Timetable Slots", table="timetable_entries", perm="timetable",
                              label="t.start_time::text",
                              fields=[ref("timetable_id", "timetables"),
                                      choice("day", [1, 2, 3, 4, 5, 6, 7], names=["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]),
                                      F("start_time", "time"), F("end_time", "time"), ref("subject_id", "subjects", False),
                                      ref("faculty_member_id", "faculty-members", False, "Faculty"), ref("room_id", "rooms", False),
                                      F("is_break", "bool", False, "Break period"), F("label", req=False, label="Label (for breaks)")]),
    "examinations": dict(title="Examinations", table="examinations", perm="exams", label="t.name",
                         fields=[F("name"), choice("exam_type", ["internal", "semester", "practical"]),
                                 ref("branch_id", "branches"), SEM(), F("instructions", "text", False), published]),
    "exam-subjects": dict(title="Exam Schedule", table="exam_subjects", perm="exams",
                          label="(SELECT e.name||' - '||s.name FROM examinations e, subjects s WHERE e.id=t.examination_id AND s.id=t.subject_id)",
                          fields=[ref("examination_id", "examinations"), ref("subject_id", "subjects"), F("exam_date", "date"),
                                  F("start_time", "time"), F("end_time", "time"), ref("room_id", "rooms", False),
                                  F("max_marks", "num", min=1, max=1000)]),
    "results": dict(title="Marks and Results", table="results", perm="results", label="t.marks::text",
                    fields=[ref("exam_subject_id", "exam-subjects", label="Exam paper"),
                            ref("student_member_id", "students", label="Student"),
                            F("marks", "num", min=0, max=1000), F("remarks", req=False), published]),
    "syllabus": dict(title="Syllabus", table="syllabus", perm="syllabus", label="t.title",
                     fields=[ref("subject_id", "subjects"), F("title"), FILE(True, purpose="material"),
                             F("downloadable", "bool", False, default=True)]),
    "study-materials": dict(title="Study Materials", table="study_materials", perm="syllabus", label="t.title",
                            fields=[ref("subject_id", "subjects"), F("title"),
                                    choice("kind", ["Notes", "Study material", "Lab manual", "Important questions", "Reference"]),
                                    F("description", "text", False), FILE(True, purpose="material"),
                                    F("downloadable", "bool", False, default=True)]),
    "assignments": dict(title="Assignments", table="assignments", perm="assignments", label="t.title",
                        fields=[F("title"), F("description", "text"), ref("subject_id", "subjects", False),
                                ref("branch_id", "branches"), SEM(), ref("section_id", "sections", False),
                                F("due_at", "datetime", label="Deadline"), F("max_marks", "num", min=1, max=1000),
                                F("file_id", "file", False, "Reference file", purpose="material"), published]),
    "announcements": dict(title="Announcements", table="announcements", perm="announcements", label="t.title",
                          fields=[F("title"), F("description", "text"),
                                  choice("category", ["Holiday", "Examination", "Event", "Assignment", "Timetable", "Emergency", "General"]),
                                  choice("priority", ["normal", "high", "urgent"]), choice("audience", ["all", "students", "faculty"]),
                                  ref("branch_id", "branches", False), SEM(False),
                                  F("publish_at", "datetime", False, "Date and time (blank = now)"),
                                  F("file_id", "file", False, "Attachment", purpose="announcement"), published]),
    "events": dict(title="Events", table="events", perm="events", label="t.title",
                   fields=[F("title"), F("description", "text", False), F("location", req=False),
                           F("starts_at", "datetime"), F("ends_at", "datetime", False)]),
    "coding-problems": dict(title="Coding Problems", table="coding_problems", perm="coding", label="t.title",
                            fields=[F("title"), choice("language", LANGUAGES), choice("difficulty", ["Beginner", "Intermediate", "Advanced"]),
                                    choice("kind", ["mcq", "code"], names=["Multiple choice", "Coding exercise"]), F("statement", "text"),
                                    F("options", "text", False, "Choices (one per line, multiple choice only)"),
                                    F("correct_option", "int", False, "Correct choice number (1 = first)", min=1, max=10),
                                    F("sample_input", "text", False), F("expected_output", "text", False),
                                    F("points", "int", min=1, max=1000)]),
    "module-items": dict(title="Optional Module Content", table="module_items", perm="modules_content", label="t.title",
                         fields=[choice("module_key", ["library", "bus", "hostel", "placements", "clubs"],
                                        names=["Library", "Bus Routes", "Hostel", "Placements", "Clubs"], label="Module"),
                                 F("title"), F("description", "text", False), F("details", "text", False),
                                 F("file_id", "file", False, "Attachment", purpose="material")]),
}
RESOURCES["timetable"] = RESOURCES["timetables"]  # POST /api/faculty/timetable


def _type(f):
    k = f["kind"]
    if k == "enum":
        return Literal[tuple(f["options"])], {}
    if k in ("int", "num"):
        return (int if k == "int" else float), {"ge": f.get("min"), "le": f.get("max")}
    if k in ("ref", "file"):
        return int, {"ge": 1}
    if k in ("str", "text"):
        return str, {"min_length": 1 if f["required"] else 0, "max_length": 200 if k == "str" else 5000}
    return {"bool": bool, "date": date, "time": time, "datetime": AwareDatetime}[k], {}


def _model(name, fields):
    spec = {}
    for f in fields:
        typ, rules = _type(f)
        rules = {k: v for k, v in rules.items() if v is not None}
        if f["required"]:
            spec[f["name"]] = (typ, Field(..., **rules))
        else:
            spec[f["name"]] = (Optional[typ], Field(f.get("default", False if f["kind"] == "bool" else None), **rules))
    return create_model(name, __config__=ConfigDict(extra="forbid", str_strip_whitespace=True), **spec)


for key, res in RESOURCES.items():
    res["model"] = _model(key.title().replace("-", ""), res["fields"])


def validate(ctx, key, data, old=None):
    """Cross-field rules that a single column cannot express."""
    iid = ctx.iid
    for f in RESOURCES[key]["fields"]:
        value = data.get(f["name"])
        if f["kind"] == "file" and value and value != (old or {}).get(f["name"]):
            # only attach files you uploaded yourself, for the right purpose
            if not db.one("SELECT 1 ok FROM files WHERE id=$1 AND institution_id=$2 AND owner_member_id=$3 AND purpose=$4",
                          value, iid, ctx.mid, f["purpose"]):
                raise ApiError(422, "Upload the file again before saving")
    if data.get("section_id") and data.get("branch_id"):
        if not db.one("SELECT 1 ok FROM sections WHERE id=$1 AND branch_id=$2 AND institution_id=$3",
                      data["section_id"], data["branch_id"], iid):
            raise ApiError(422, "That section does not belong to the selected branch")
    table = RESOURCES[key]["table"]
    if table == "timetable_entries":
        if data["end_time"] <= data["start_time"]:
            raise ApiError(422, "End time must be after start time")
        if not data.get("is_break") and not data.get("subject_id"):
            raise ApiError(422, "Choose a subject, or mark the slot as a break")
        clash = db.one("""SELECT t.title, e.timetable_id=$1 same FROM timetable_entries e JOIN timetables t ON t.id=e.timetable_id
              WHERE e.institution_id=$2 AND e.day=$3 AND e.start_time<$5 AND e.end_time>$4 AND e.id<>$6
                AND (e.timetable_id=$1 OR (t.published AND (e.room_id=$7 OR e.faculty_member_id=$8))) LIMIT 1""",
                       data["timetable_id"], iid, data["day"], data["start_time"], data["end_time"],
                       (old or {}).get("id", 0), data.get("room_id"), data.get("faculty_member_id"))
        if clash:
            what = "another slot in this timetable" if clash["same"] else f"the room or faculty member in '{clash['title']}'"
            raise ApiError(409, f"This time overlaps with {what}")
    if data.get("faculty_member_id") and not db.one(
            "SELECT 1 ok FROM institution_members WHERE id=$1 AND institution_id=$2 AND role IN ('faculty','admin')",
            data["faculty_member_id"], iid):
        raise ApiError(422, "Select a faculty member")
    if table == "results":
        paper = db.one("""SELECT es.max_marks, e.branch_id, e.semester FROM exam_subjects es JOIN examinations e ON e.id=es.examination_id
                          WHERE es.id=$1 AND es.institution_id=$2""", data["exam_subject_id"], iid)
        if not paper:
            raise ApiError(422, "Exam paper not found")
        if data["marks"] > paper["max_marks"]:
            raise ApiError(422, f"Marks cannot exceed {paper['max_marks']:g}")
        if not db.one("SELECT 1 ok FROM institution_members WHERE id=$1 AND institution_id=$2 AND role='student' AND branch_id=$3",
                      data["student_member_id"], iid, paper["branch_id"]):
            raise ApiError(422, "That student is not in the branch for this exam")
    if table == "coding_problems":
        if data["kind"] == "mcq":
            options = [o for o in (data.get("options") or "").splitlines() if o.strip()]
            if len(options) < 2 or not data.get("correct_option") or data["correct_option"] > len(options):
                raise ApiError(422, "Multiple choice needs at least two choices and a valid correct choice number")
        elif not data.get("expected_output"):
            raise ApiError(422, "A coding exercise needs an expected output")


def after_save(ctx, key, row, old=None):
    """Notify students when something becomes visible to them."""
    iid = ctx.iid
    table = RESOURCES[key]["table"]
    newly = row.get("published") and not (old or {}).get("published")
    scope = {"branch_id": row.get("branch_id"), "semester": row.get("semester"), "section_id": row.get("section_id")}
    if table == "assignments" and newly:
        notify(iid, "assignment", f"New assignment: {row['title']}", "Open Assignments for details", "/assignments", **scope)
    elif table == "timetables" and newly:
        notify(iid, "timetable", f"Timetable published: {row['title']}", "", "/timetable", **scope)
    elif table == "timetable_entries":
        t = db.one("SELECT * FROM timetables WHERE id=$1 AND institution_id=$2", row["timetable_id"], iid)
        if t["published"]:
            notify(iid, "timetable", f"Timetable updated: {t['title']}", "", "/timetable",
                   branch_id=t["branch_id"], semester=t["semester"], section_id=t["section_id"])
    elif table == "examinations" and newly:
        notify(iid, "exam", f"Exam schedule: {row['name']}", "", "/examinations", **scope)
    elif table == "results" and newly:
        notify(iid, "result", "A new result is available", "", "/performance", member_id=row["student_member_id"])
    elif table == "announcements" and newly:
        roles = {"all": ("student", "faculty", "admin"), "students": ("student",), "faculty": ("faculty", "admin")}[row["audience"]]
        notify(iid, "announcement", row["title"], row["description"], "/announcements", roles=roles,
               branch_id=row["branch_id"], semester=row["semester"],
               urgent=row["category"] == "Emergency" or row["priority"] == "urgent")
