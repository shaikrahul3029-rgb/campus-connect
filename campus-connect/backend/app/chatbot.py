"""Campus Connect Assistant: a retrieval assistant. It matches the question to a topic, reads the
signed-in student's permitted records and answers only from them, naming the source.
It does not generate free text, so it cannot invent college information."""
import re
from datetime import timedelta

from . import db
from .resources import ROOM_CATEGORIES
from .routes import student as s

DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
MISSING = "That information has not been uploaded yet."
OFF_TOPIC = ("I can only help with your campus: rooms, timetable, exams, syllabus, assignments, "
             "announcements, events, attendance and results.")
INTENTS = [  # order matters: first match wins
    ("assignments", r"assignment|homework|due|deadline|pending"),
    ("results", r"\bmarks?\b|result|score|grade"),
    ("attendance", r"attendance|present|absent"),
    ("exams", r"exam|\btests?\b|practical"),
    ("syllabus", r"syllabus|notes|study material|lab manual|important question"),
    ("announcements", r"announcement|notice|holiday|news"),
    ("events", r"event|fest|workshop"),
    ("timetable", r"timetable|time table|schedule|class(es)? (today|tomorrow|on)|today.*class|next class|period"),
    ("rooms", r"where|room|\blab\b|laboratory|library|office|canteen|auditorium|hall|located|find"),
]
STOP = {"where", "is", "the", "a", "an", "of", "my", "find", "can", "i", "located", "room", "to", "how", "do", "go", "me", "please", "number"}


def _rooms(ctx, text):
    rooms = db.q("""SELECT r.*, d.name department FROM rooms r LEFT JOIN departments d ON d.id=r.department_id
                    WHERE r.institution_id=$1""", ctx.iid)
    t = text.replace("laboratory", "lab")
    wanted = [c for c in ROOM_CATEGORIES if c != "Other" and c.lower() in t]
    words = {w for w in re.findall(r"[a-z0-9\-]+", t) if w not in STOP and len(w) > 1}

    def score(r):
        hay = set(re.findall(r"[a-z0-9\-]+", f"{r['name']} {r['room_number']} {r['category']} {r['department'] or ''}".lower()))
        return len(words & hay) + (5 if r["category"] in wanted else 0)

    ranked = sorted((r for r in rooms if score(r) > 0), key=score, reverse=True)
    if wanted:
        ranked = [r for r in ranked if r["category"] in wanted]
    elif ranked:
        ranked = [r for r in ranked if score(r) == score(ranked[0])]
    if not ranked:
        return f"I could not find that location. {MISSING}", []
    lines = [f"{r['name']} ({r['room_number']}) is in {r['building']}, floor {r['floor']}."
             + (f" Open: {r['opening_hours']}." if r["opening_hours"] else "") for r in ranked[:5]]
    return "\n".join(lines), [{"label": f"Room directory: {r['name']}", "link": "/campus"} for r in ranked[:3]]


def answer(ctx, text, previous=None):
    t = text.lower().strip()
    intent = next((name for name, rx in INTENTS if re.search(rx, t)), None)
    # follow-ups such as "and tomorrow?" keep the previous topic
    if not intent and previous == "timetable" and re.search("tomorrow|today|" + "|".join(DAYS), t):
        intent = "timetable"
    if not intent and re.match(r"(hi|hello|hey)\b", t):
        return "greeting", "Hello! Ask me about your timetable, exams, assignments or where something is.", []
    if not intent:
        if any(r["name"].lower() in t for r in db.q("SELECT name FROM rooms WHERE institution_id=$1", ctx.iid)):
            intent = "rooms"
        else:
            return "off_topic", OFF_TOPIC, []

    u = ctx.user
    student = u["role"] == "student"
    if not student and intent in ("assignments", "results", "attendance", "exams", "timetable", "syllabus"):
        return intent, "Personal academic answers are available to student accounts. Use the management pages instead.", []

    src = lambda label, link: [{"label": label, "link": link}]
    body, sources = "", []
    if intent == "rooms":
        body, sources = _rooms(ctx, t)
    elif intent == "timetable":
        now = s.local_now(ctx)
        day, title = now.isoweekday(), "today"
        if "tomorrow" in t:
            day, title = (now + timedelta(days=1)).isoweekday(), "tomorrow"
        for i, name in enumerate(DAYS):
            if name in t:
                day, title = i + 1, "on " + name.title()
        all_entries = s.timetable_for(ctx, u["branch_id"], u["semester"], u["section_id"])
        entries = [e for e in all_entries if e["day"] == day]
        if entries:
            body = f"Your classes {title}:\n" + "\n".join(
                f"{e['start_time']}-{e['end_time']}  " + (e["label"] or "Break" if e["is_break"] else
                f"{e['subject']}" + (f", room {e['room_number']}" if e["room_number"] else "") + (f", {e['faculty']}" if e["faculty"] else ""))
                for e in entries)
            sources = src(entries[0]["timetable"], "/timetable")
        else:
            body = f"There are no classes listed {title}." if all_entries else MISSING
    elif intent == "exams":
        exams = s.exams_for(ctx, True)
        if exams:
            body = "Upcoming exams:\n" + "\n".join(
                f"{e['exam_date']} {e['start_time']}  {e['subject']} ({e['exam']})" +
                (f", room {e['room_number']}" if e["room_number"] else "") for e in exams[:5])
            sources = src(exams[0]["exam"], "/examinations")
        else:
            body = "No upcoming examination schedule. " + MISSING
    elif intent == "assignments":
        items = [a for a in s.assignments_for(ctx) if a["status"] in ("pending", "overdue")]
        if items:
            tz = s.local_now(ctx).tzinfo
            from datetime import datetime
            body = "Assignments not yet submitted:\n" + "\n".join(
                f"{a['title']}, due {datetime.fromisoformat(a['due_at']).astimezone(tz):%d %b %H:%M}"
                + (" (overdue)" if a["status"] == "overdue" else "") for a in items)
            sources = src("Your assignments", "/assignments")
        else:
            body = "You have no pending assignments."
    elif intent == "results":
        rows = s.results_for(ctx)
        body = "Your published results:\n" + "\n".join(
            f"{r['subject']} ({r['exam']}): {r['marks']:g}/{r['max_marks']:g}" for r in rows) if rows else MISSING
        sources = src("Your results", "/performance") if rows else []
    elif intent == "attendance":
        rows = s.attendance_for(ctx)
        body = "Your attendance:\n" + "\n".join(
            f"{r['subject']}: {r['attended']}/{r['classes']} ({100 * r['attended'] / r['classes']:.0f}%)" for r in rows) if rows else MISSING
        sources = src("Attendance records", "/performance") if rows else []
    elif intent == "syllabus":
        rows = db.q("""SELECT y.title, s.name subject, s.code FROM syllabus y JOIN subjects s ON s.id=y.subject_id
                       WHERE y.institution_id=$1 AND s.branch_id=$2 AND s.semester=$3""", ctx.iid, u["branch_id"], u["semester"])
        named = [r for r in rows if r["subject"].lower() in t or r["code"].lower() in t]
        asked = db.q("SELECT name, code FROM subjects WHERE institution_id=$1 AND branch_id=$2", ctx.iid, u["branch_id"])
        if any(a["name"].lower() in t for a in asked) and not named:
            body = "No syllabus for that subject. " + MISSING
        elif named or rows:
            body = "Open the Syllabus page to view these documents:\n" + "\n".join(f"{r['subject']}: {r['title']}" for r in named or rows)
            sources = src("Syllabus library", "/syllabus")
        else:
            body = MISSING
    elif intent == "announcements":
        rows = s.announcements_for(ctx, 3)
        body = "Latest announcements:\n" + "\n".join(f"{a['title']}: {a['description'][:140]}" for a in rows) if rows else "There are no announcements yet."
        sources = [{"label": a["title"], "link": "/announcements"} for a in rows]
    elif intent == "events":
        rows = db.q("SELECT title, starts_at, location FROM events WHERE institution_id=$1 AND starts_at>=now() ORDER BY starts_at LIMIT 4", ctx.iid)
        body = "Upcoming events:\n" + "\n".join(f"{e['starts_at'][:10]}  {e['title']}" + (f", {e['location']}" if e["location"] else "") for e in rows) if rows else "No upcoming events. " + MISSING
        sources = src("College events", "/events") if rows else []
    return intent, body, sources
