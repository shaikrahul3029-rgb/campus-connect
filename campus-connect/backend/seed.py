"""Demo data for testing only: python seed.py [--reset]   (--reset deletes ALL data first)"""
import struct
import sys
import zlib
from datetime import datetime, timedelta, timezone

from app import config, db, security
from app.http import PERMISSIONS

PASSWORD = "Demo@1234"


def pdf(text):
    stream = f"BT /F1 18 Tf 60 780 Td ({text}) Tj ET".encode("latin-1", "replace")
    objs = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
            b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
            b"<</Length %d>>stream\n" % len(stream) + stream + b"\nendstream", b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    out, offsets = b"%PDF-1.4\n", []
    for i, o in enumerate(objs):
        offsets.append(len(out))
        out += b"%d 0 obj" % (i + 1) + o + b"endobj\n"
    start = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1) + b"".join(b"%010d 00000 n \n" % o for o in offsets)
    return out + b"trailer<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % (len(objs) + 1, start)


def campus_png(w=1000, h=600):
    img = bytearray(bytes((240, 249, 255)) * w * h)

    def rect(x, y, rw, rh, color):
        for row in range(y, y + rh):
            img[(row * w + x) * 3:(row * w + x + rw) * 3] = bytes(color) * rw
    rect(0, 285, w, 30, (220, 234, 245))
    rect(485, 0, 30, h, (220, 234, 245))
    for b in [(60, 50, 360, 190), (580, 50, 360, 190), (60, 360, 360, 190), (580, 360, 360, 190)]:
        rect(*b, (135, 206, 235))
        rect(b[0] + 6, b[1] + 6, b[2] - 12, b[3] - 12, (255, 255, 255))
    raw = b"".join(b"\0" + bytes(img[y * w * 3:(y + 1) * w * 3]) for y in range(h))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def seed():
    db.migrate()
    if "--reset" in sys.argv:
        db.script("TRUNCATE institutions, users RESTART IDENTITY CASCADE")
    if db.one("SELECT 1 ok FROM institutions LIMIT 1"):
        print("Database already has data. Use --reset to replace it.")
        return
    pw = security.hash_password(PASSWORD)
    now = datetime.now(timezone.utc)
    today = now.date()

    def add(table, iid, **data):
        return db.insert(table, {"institution_id": iid, **data})["id"]

    def college(name, slug, scode, fcode):
        return db.insert("institutions", {"name": name, "slug": slug, "institution_type": "college", "address": "Demo Road, Nellore, Andhra Pradesh",
                                          "description": "Demo institution for testing Campus Connect.", "contact_email": f"office@{slug}.example",
                                          "contact_phone": "+910000000000", "academic_year": "2026-27", "student_code": scode, "faculty_code": fcode})["id"]

    def person(iid, name, email, phone, role, code, **extra):
        uid = db.insert("users", {"full_name": name, "email": email, "phone": phone, "password_hash": pw})["id"]
        return add("institution_members", iid, user_id=uid, role=role, person_code=code, **extra)

    a = college("Narayana Engineering College (Demo)", "narayana-engineering-college", "STU-DEMO2026", "FAC-DEMO2026")
    dept = add("departments", a, name="Computer Science and Engineering", code="CSE")
    cse = add("branches", a, department_id=dept, name="CSE", code="CSE")
    sec = add("sections", a, branch_id=cse, name="A")
    admin = person(a, "Dr. Lakshmi Rao", "admin@demo.edu", "9000000001", "admin", "ADM001", permissions=PERMISSIONS)
    fac = person(a, "Prof. Suresh Kumar", "faculty@demo.edu", "9000000002", "faculty", "FAC001",
                 permissions=[p for p in PERMISSIONS if p not in ("academics", "map", "results")])
    studs = [person(a, n, e, p, "student", c, branch_id=cse, section_id=sec, year=2, semester=3) for n, e, p, c in
             [("Rahul Sharma", "rahul@demo.edu", "9000000003", "22CSE001"), ("Priya Reddy", "priya@demo.edu", "9000000004", "22CSE002")]]

    def file(iid, owner, purpose, name, data, mime):
        config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        stored = f"demo-{iid}-{name}"
        (config.UPLOAD_DIR / stored).write_bytes(data)
        return add("files", iid, owner_member_id=owner, purpose=purpose, original_name=name, mime=mime, size=len(data), stored_name=stored)

    rooms = {}
    for num, name, cat, bld, floor, x, y, hours in [
            ("C-201", "CSE Classroom 201", "Classroom", "Main Block", 2, 18, 20, None),
            ("CL-1", "Computer Lab 1", "Computer Lab", "Main Block", 1, 32, 28, "9 AM to 5 PM"),
            ("PH-1", "Physics Lab", "Physics Lab", "Science Block", 0, 70, 20, "9 AM to 4 PM"),
            ("LIB", "Central Library", "Library", "Library Block", 0, 20, 75, "8 AM to 8 PM"),
            ("P-1", "Principal Office", "Principal Office", "Admin Block", 0, 70, 72, "10 AM to 4 PM"),
            ("CAN", "Main Canteen", "Canteen", "Student Centre", 0, 85, 82, "8 AM to 6 PM")]:
        rooms[num] = add("rooms", a, room_number=num, name=name, category=cat, building=bld, floor=floor, map_x=x, map_y=y,
                         opening_hours=hours, department_id=dept if bld == "Main Block" else None, facilities="Wi-Fi")
    add("campus_maps", a, title="Main campus", file_id=file(a, admin, "map", "campus.png", campus_png(), "image/png"))

    subjects = [add("subjects", a, branch_id=cse, semester=3, name=n, code=c) for n, c in
                [("Data Structures", "CS301"), ("Python Programming", "CS302"), ("Discrete Mathematics", "MA301")]]
    tt = add("timetables", a, title="CSE Semester 3 - Section A", branch_id=cse, semester=3, section_id=sec, published=True)
    for day in range(1, 7):
        for i, (s, e) in enumerate([("09:00", "09:50"), ("10:00", "10:50"), ("11:10", "12:00")]):
            add("timetable_entries", a, timetable_id=tt, day=day, start_time=s, end_time=e, subject_id=subjects[(day + i) % 3],
                faculty_member_id=fac, room_id=rooms["C-201" if i else "CL-1"])
        add("timetable_entries", a, timetable_id=tt, day=day, start_time="10:50", end_time="11:10", is_break=True, label="Short break")

    for title, kind, offset, published in [("Mid Term 1", "internal", -30, True), ("Semester End", "semester", 12, True)]:
        exam = add("examinations", a, name=title, exam_type=kind, branch_id=cse, semester=3, published=published,
                   instructions="Bring your ID card. Be seated 15 minutes early.")
        for i, sub in enumerate(subjects):
            es = add("exam_subjects", a, examination_id=exam, subject_id=sub, exam_date=today + timedelta(days=offset + i * 2),
                     start_time="10:00", end_time="12:00", room_id=rooms["C-201"], max_marks=50)
            if offset < 0:
                for j, st in enumerate(studs):
                    add("results", a, exam_subject_id=es, student_member_id=st, marks=[41, 46, 35, 38, 44, 40][i * 2 + j], published=True)

    add("syllabus", a, subject_id=subjects[0], title="Data Structures syllabus", file_id=file(a, fac, "material", "ds-syllabus.pdf", pdf("Data Structures - demo syllabus"), "application/pdf"))
    add("study_materials", a, subject_id=subjects[1], title="Python unit 1 notes", kind="Notes", file_id=file(a, fac, "material", "python-notes.pdf", pdf("Python unit 1 - demo notes"), "application/pdf"))
    for title, sub, days in [("Linked list implementation", 0, 5), ("Python file handling", 1, 9), ("Set theory problems", 2, -2)]:
        add("assignments", a, title=title, description="Submit your solution as a PDF or source file.", subject_id=subjects[sub],
            branch_id=cse, semester=3, due_at=(now + timedelta(days=days)).isoformat(), max_marks=20, published=True)
    done = add("assignments", a, title="Stack using arrays", description="Implement push, pop and peek.", subject_id=subjects[0],
               branch_id=cse, semester=3, due_at=(now - timedelta(days=10)).isoformat(), max_marks=20, published=True)
    add("assignment_submissions", a, assignment_id=done, student_member_id=studs[0], note="Submitted in class repository.", marks=18, feedback="Clean code. Add overflow checks.")
    for i in range(1, 15):
        for j, st in enumerate(studs):
            add("attendance", a, student_member_id=st, subject_id=subjects[i % 3], class_date=today - timedelta(days=i), present=(i + j) % 6 != 0)

    add("announcements", a, title="Semester exam schedule published", description="Check the Examinations page for dates and rooms.", category="Examination", priority="high", published=True)
    add("announcements", a, title="Library open late", description="The library stays open until 8 PM during exams.", category="General", priority="normal", published=True)
    add("events", a, title="Tech Fest 2027", description="Project expo and coding contest.", location="Auditorium", starts_at=(now + timedelta(days=40)).isoformat())

    for title, lang, level, stmt, opts, correct, pts in [
            ("Python list type", "Python", "Beginner", "Which of these is mutable?", "tuple\nlist\nstr", 2, 10),
            ("C pointer size", "C", "Intermediate", "What does the & operator return?", "The value\nThe address\nThe size", 2, 15),
            ("HTML heading", "HTML/CSS", "Beginner", "Which tag is the top-level heading?", "<head>\n<h6>\n<h1>", 3, 10),
            ("Binary search cost", "Fundamentals", "Advanced", "Worst-case time of binary search?", "O(n)\nO(log n)\nO(1)", 2, 20)]:
        add("coding_problems", a, title=title, language=lang, difficulty=level, kind="mcq", statement=stmt, options=opts, correct_option=correct, points=pts)
    add("coding_problems", a, title="Sum two numbers", language="Python", difficulty="Beginner", kind="code",
        statement="Read two integers on one line and print their sum.", sample_input="2 3", expected_output="5", points=25)
    for key in ("library", "attendance", "placements"):
        add("institution_modules", a, module_key=key, enabled=True)
    add("module_items", a, module_key="library", title="Borrowing rules", description="Up to 3 books for 14 days.")

    # second college, to show that data never crosses institutions
    b = college("Sunrise Degree College (Demo)", "sunrise-degree-college", "STU-SUNRISE1", "FAC-SUNRISE1")
    d2 = add("departments", b, name="Commerce")
    br = add("branches", b, department_id=d2, name="B.Com")
    person(b, "Anil Admin", "admin@sunrise.edu", "9000000011", "admin", "ADM001", permissions=PERMISSIONS)
    person(b, "Meena Das", "meena@sunrise.edu", "9000000012", "student", "BC001", branch_id=br, year=1, semester=1)
    add("rooms", b, room_number="S-1", name="Sunrise Secret Lab", category="Other", building="B", floor=1)
    print("Demo data created. Password for every demo account:", PASSWORD)


if __name__ == "__main__":
    if config.ENV == "production":
        sys.exit("Refusing to load demo accounts in production.")
    seed()
