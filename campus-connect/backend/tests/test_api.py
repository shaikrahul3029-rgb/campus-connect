"""End-to-end API tests. They WIPE the database named in TEST_DATABASE_URL.
Run: TEST_DATABASE_URL=postgresql://.../campus_connect_test python -m pytest -q"""
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone

import pytest

url = os.environ.get("TEST_DATABASE_URL")
if not url:
    pytest.skip("set TEST_DATABASE_URL to a throwaway database", allow_module_level=True)
os.environ.update(DATABASE_URL=url, UPLOAD_DIR=tempfile.mkdtemp(), APP_ENV="development")

from starlette.testclient import TestClient  # noqa: E402

import seed  # noqa: E402
from app import security  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    sys.argv = ["seed", "--reset"]
    seed.seed()
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def no_rate_limit_carryover():
    security._hits.clear()


def auth(c, who, password=seed.PASSWORD):
    r = c.post("/api/auth/login", json={"identifier": who, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


def test_login_by_phone_wrong_password_and_rate_limit(client):
    auth(client, "9000000003")
    bad = {"identifier": "rahul@demo.edu", "password": "nope"}
    codes = [client.post("/api/auth/login", json=bad).status_code for _ in range(10)]
    assert codes[0] == 401 and codes[-1] == 429


def test_protected_and_role_checks(client):
    assert client.get("/api/student/dashboard").status_code == 401
    student = auth(client, "rahul@demo.edu")
    assert client.get("/api/faculty/rooms", headers=student).status_code == 403
    assert client.post("/api/faculty/events", headers=student, json={}).status_code == 403
    faculty = auth(client, "faculty@demo.edu")
    assert client.get("/api/faculty/departments", headers=faculty).status_code == 403  # not granted
    assert client.get("/api/faculty/logs", headers=faculty).status_code == 403
    assert client.get("/api/faculty/lookup/results", headers=faculty).status_code == 403
    assert client.get("/api/faculty/lookup/branches", headers=faculty).status_code == 200
    assert client.put("/api/modules/bus", headers=faculty, json={"enabled": True}).status_code == 403
    assert client.get("/api/faculty/rooms", headers=faculty).status_code == 200


def test_institution_isolation(client):
    other = auth(client, "meena@sunrise.edu")
    names = [r["name"] for r in client.get("/api/campus/rooms", headers=other).json()["items"]]
    assert names == ["Sunrise Secret Lab"]
    admin_b = auth(client, "admin@sunrise.edu")
    admin_a = auth(client, "admin@demo.edu")
    room = client.get("/api/faculty/rooms", headers=admin_a).json()["items"][0]
    assert client.delete(f"/api/faculty/rooms/{room['id']}", headers=admin_b).status_code == 404
    a_branch = client.get("/api/faculty/branches", headers=admin_a).json()["items"][0]["id"]
    r = client.post("/api/faculty/subjects", headers=admin_b, json={"branch_id": a_branch, "semester": 1, "name": "x", "code": "x"})
    assert r.status_code == 409  # composite foreign key blocks cross-college links
    syllabus = client.get("/api/library/syllabus", headers=auth(client, "rahul@demo.edu")).json()["items"][0]
    assert client.get(f"/api/files/{syllabus['file_id']}", headers=other).status_code == 404
    assert client.put("/api/institutions/1", headers=admin_b, json={"name": "Hacked", "institution_type": "college",
                      "address": "somewhere", "academic_year": "2026"}).status_code == 403


def test_results_are_private(client):
    rahul = client.get("/api/student/performance", headers=auth(client, "rahul@demo.edu")).json()
    priya = client.get("/api/student/performance", headers=auth(client, "priya@demo.edu")).json()
    assert [r["marks"] for r in rahul["results"]] == [41, 35, 44]
    assert [r["marks"] for r in priya["results"]] == [46, 38, 40]
    assert rahul["average_marks"] == 80.0


def test_assignment_flow_with_upload(client):
    faculty, rahul, priya = (auth(client, e) for e in ("faculty@demo.edu", "rahul@demo.edu", "priya@demo.edu"))
    due = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
    r = client.post("/api/faculty/assignments", headers=faculty, json={"title": "Queues", "description": "Do it", "branch_id": 1,
                    "semester": 3, "due_at": due, "max_marks": 10, "published": True})
    assert r.status_code == 200, r.text
    aid = r.json()["id"]
    assert any("Queues" in n["title"] for n in client.get("/api/notifications", headers=rahul).json()["items"])
    fake = client.post("/api/files", headers=rahul, data={"purpose": "submission"}, files={"file": ("a.pdf", b"MZ not a pdf")})
    assert fake.status_code == 422
    assert client.post("/api/files", headers=rahul, data={"purpose": "material"}, files={"file": ("a.txt", b"hi")}).status_code == 403
    fid = client.post("/api/files", headers=rahul, data={"purpose": "submission"}, files={"file": ("queue.py", b"print(1)")}).json()["id"]
    assert client.post(f"/api/student/assignments/{aid}/submit", headers=priya, json={"file_id": fid}).status_code == 422
    assert client.post(f"/api/student/assignments/{aid}/submit", headers=rahul, json={"file_id": fid}).status_code == 200
    assert client.get(f"/api/files/{fid}", headers=priya).status_code == 404
    assert client.get(f"/api/files/{fid}", headers=faculty).content == b"print(1)"
    sub = client.get(f"/api/faculty/assignments/{aid}/submissions", headers=faculty).json()[0]
    assert client.put(f"/api/faculty/submissions/{sub['id']}", headers=faculty, json={"marks": 11}).status_code == 422
    assert client.put(f"/api/faculty/submissions/{sub['id']}", headers=faculty, json={"marks": 9, "feedback": "ok"}).status_code == 200
    mine = next(a for a in client.get("/api/student/assignments", headers=rahul).json() if a["id"] == aid)
    assert mine["status"] == "graded" and mine["marks"] == 9


def test_timetable_clash_and_crud(client):
    admin = auth(client, "admin@demo.edu")
    body = {"timetable_id": 1, "day": 1, "start_time": "09:20", "end_time": "09:40", "subject_id": 1}
    assert client.post("/api/faculty/timetable-entries", headers=admin, json=body).status_code == 409
    body.update(start_time="14:00", end_time="15:00")
    made = client.post("/api/faculty/timetable-entries", headers=admin, json=body).json()
    body["end_time"] = "15:30"
    assert client.put(f"/api/faculty/timetable-entries/{made['id']}", headers=admin, json=body).json()["end_time"] == "15:30"
    assert client.delete(f"/api/faculty/timetable-entries/{made['id']}", headers=admin).status_code == 200
    assert client.get("/api/faculty/logs", headers=admin).json()["total"] >= 3


def test_chatbot_answers_only_from_records(client):
    rahul = auth(client, "rahul@demo.edu")
    ask = lambda m, cid=None: client.post("/api/chatbot/message", headers=rahul, json={"message": m, "conversation_id": cid}).json()
    lab = ask("Where is the computer laboratory?")
    assert "Computer Lab 1" in lab["reply"] and lab["sources"]
    assert "has not been uploaded" in ask("Where is the swimming pool?")["reply"]
    assert "only help with your campus" in ask("Who won the cricket world cup?")["reply"]
    today = ask("What is today's timetable?")
    assert "tomorrow" in ask("and tomorrow?", today["conversation_id"])["reply"]
    for question in ("When is the next examination?", "What assignments are pending?", "Any new announcements?", "Where can I find the syllabus?"):
        assert ask(question)["reply"]
    assert client.get(f"/api/chatbot/history?conversation_id={today['conversation_id']}", headers=auth(client, "priya@demo.edu")).status_code == 404


def test_coding_hides_answers_and_scores(client):
    rahul = auth(client, "rahul@demo.edu")
    data = client.get("/api/coding/problems", headers=rahul).json()
    assert all("correct_option" not in p and "expected_output" not in p for p in data["problems"])
    mcq = next(p for p in data["problems"] if p["title"] == "Python list type")
    assert client.post(f"/api/coding/problems/{mcq['id']}/submit", headers=rahul, json={"answer": "2"}).json()["status"] == "accepted"
    code = next(p for p in data["problems"] if p["kind"] == "code")
    assert client.post(f"/api/coding/problems/{code['id']}/submit", headers=rahul, json={"answer": "print(5)"}).json()["status"] == "not_run"
    stats = client.get("/api/coding/problems", headers=rahul).json()["stats"]
    assert stats["points"] == 10 and stats["accuracy"] == 100


def test_register_college_signup_and_approval(client):
    account = {"full_name": "New Admin", "email": "boss@new.edu", "phone": "9111111111", "password": "Strong123", "confirm_password": "Strong123"}
    made = client.post("/api/institutions", json={"name": "Narayana Engineering College (Demo)", "institution_type": "college", "address": "1 New Street",
                       "academic_year": "2026-27", "departments": [{"name": "ECE", "branches": ["ECE"]}], "admin": account, "admin_staff_id": "A1"})
    assert made.status_code == 200, made.text
    college = made.json()
    assert college["slug"] == "narayana-engineering-college-demo"
    branch = client.get(f"/api/public/join?college={college['student_code']}").json()["branches"][0]["id"]
    student = {**account, "email": "s@new.edu", "phone": "9222222222", "role": "student", "college": f"campusconnect.com/college/{college['slug']}",
               "person_code": "E1", "branch_id": branch, "year": 1, "semester": 1}
    assert client.post("/api/auth/register", json=student).json()["status"] == "pending"  # link only: needs approval
    assert client.post("/api/auth/login", json={"identifier": "s@new.edu", "password": "Strong123"}).status_code == 403
    admin = auth(client, "boss@new.edu", "Strong123")
    member = client.get("/api/faculty/members?q=s@new.edu", headers=admin).json()["items"][0]
    assert client.put(f"/api/faculty/members/{member['id']}", headers=admin, json={"status": "active", "role": "student",
                      "branch_id": branch, "year": 1, "semester": 1}).status_code == 200
    auth(client, "s@new.edu", "Strong123")
    assert client.post("/api/auth/register", json={**student, "email": "weak@new.edu", "password": "abc", "confirm_password": "abc"}).status_code == 422


def test_password_reset_with_otp_and_sessions(client, monkeypatch):
    sent = {}
    monkeypatch.setattr(security, "send_otp", lambda email, code: sent.update(code=code))
    old = auth(client, "priya@demo.edu")
    assert client.post("/api/auth/forgot-password", json={"email": "priya@demo.edu"}).status_code == 200
    wrong = "000000" if sent["code"] != "000000" else "111111"
    assert client.post("/api/auth/verify-otp", json={"email": "priya@demo.edu", "otp": wrong}).status_code == 400
    token = client.post("/api/auth/verify-otp", json={"email": "priya@demo.edu", "otp": sent["code"]}).json()["reset_token"]
    body = {"email": "priya@demo.edu", "reset_token": token, "password": "Changed123", "confirm_password": "Changed123"}
    assert client.post("/api/auth/reset-password", json=body).status_code == 200
    assert client.post("/api/auth/reset-password", json=body).status_code == 400  # single use
    assert client.get("/api/settings", headers=old).status_code == 401  # old sessions revoked
    new = auth(client, "priya@demo.edu", "Changed123")
    assert client.post("/api/auth/logout", headers=new).status_code == 200
    assert client.get("/api/settings", headers=new).status_code == 401


def test_settings_modules_and_attendance(client):
    rahul, admin = auth(client, "rahul@demo.edu"), auth(client, "admin@demo.edu")
    s = client.get("/api/settings", headers=rahul).json()
    s["preferences"]["announcements"] = False
    body = {k: s[k] for k in ("full_name", "phone", "preferences", "avatar_file_id")} | {"theme": "dark"}
    assert client.put("/api/settings", headers=rahul, json=body).json()["theme"] == "dark"
    assert client.get("/api/modules/bus/items", headers=rahul).status_code == 404
    client.put("/api/modules/bus", headers=admin, json={"enabled": True})
    assert client.get("/api/modules/bus/items", headers=rahul).status_code == 200
    sheet = client.get("/api/faculty/attendance-sheet?subject_id=1&date=2026-01-05", headers=admin).json()
    marks = [{"student_member_id": r["student_member_id"], "present": True} for r in sheet]
    assert client.post("/api/faculty/attendance", headers=admin, json={"subject_id": 1, "class_date": "2026-01-05", "marks": marks}).json()["saved"] == 2
    assert client.get("/api/openapi.json").json()["paths"]["/api/auth/login"]
