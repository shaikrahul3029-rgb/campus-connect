"""Chatbot, coding practice, notifications, optional modules and account settings."""
import json
import urllib.request

from pydantic import BaseModel, Field, field_validator

from .. import config, db, security
from ..http import ApiError, route
from .auth import clean_phone, strong


# ---- chatbot ----------------------------------------------------------------
class Message(BaseModel):
    message: str = Field(min_length=1, max_length=500)
    conversation_id: int | None = None


def _conversation(ctx, cid):
    c = db.one("SELECT * FROM chatbot_conversations WHERE id=$1 AND member_id=$2 AND institution_id=$3", cid, ctx.mid, ctx.iid)
    if not c:
        raise ApiError(404, "Conversation not found")
    return c


@route("POST", "/api/chatbot/message", body=Message)
def chat(ctx):
    from ..chatbot import answer
    ctx.limit("chat", 30, 60, str(ctx.mid))
    b: Message = ctx.body
    c = _conversation(ctx, b.conversation_id) if b.conversation_id else db.insert(
        "chatbot_conversations", {"institution_id": ctx.iid, "member_id": ctx.mid, "title": b.message[:60]})
    last = db.one("SELECT intent FROM chatbot_messages WHERE conversation_id=$1 AND role='assistant' ORDER BY id DESC LIMIT 1", c["id"])
    intent, reply, sources = answer(ctx, b.message, last and last["intent"])
    db.insert("chatbot_messages", {"institution_id": ctx.iid, "conversation_id": c["id"], "role": "user", "content": b.message})
    db.insert("chatbot_messages", {"institution_id": ctx.iid, "conversation_id": c["id"], "role": "assistant",
                                   "content": reply, "intent": intent, "sources": sources})
    return {"conversation_id": c["id"], "reply": reply, "sources": sources}


@route("GET", "/api/chatbot/history")
def history(ctx):
    cid = ctx.query.get("conversation_id")
    if cid:
        c = _conversation(ctx, cid)
        return db.q("SELECT role, content, sources FROM chatbot_messages WHERE conversation_id=$1 ORDER BY id", c["id"])
    _, size, offset = ctx.page(20, 100)
    return db.q(f"SELECT id, title, created_at FROM chatbot_conversations WHERE member_id=$1 ORDER BY id DESC LIMIT {size} OFFSET {offset}", ctx.mid)


# ---- coding practice --------------------------------------------------------
JUDGE_LANG = {"Python": 71, "C": 50, "C++": 54, "Java": 62}


@route("GET", "/api/coding/problems", roles=("student",))
def problems(ctx):
    from .student import coding_stats
    rows = db.q("""SELECT p.id, p.title, p.language, p.difficulty, p.kind, p.statement, p.options, p.sample_input, p.points,
            EXISTS(SELECT 1 FROM coding_submissions s WHERE s.problem_id=p.id AND s.student_member_id=$2 AND s.status='accepted') solved
        FROM coding_problems p WHERE p.institution_id=$1
        ORDER BY p.language, array_position(ARRAY['Beginner','Intermediate','Advanced'], p.difficulty), p.id""", ctx.iid, ctx.mid)
    return {"problems": rows, "stats": coding_stats(ctx), "execution_available": bool(config.JUDGE0_URL)}


def run_code(language, source, stdin, expected):
    """Code is never run on this server. It goes to a sandboxed Judge0 service."""
    if not config.JUDGE0_URL or language not in JUDGE_LANG:
        return "not_run", "Code execution is not configured for this language. Your answer was saved but not checked."
    payload = {"source_code": source, "language_id": JUDGE_LANG[language], "stdin": stdin or "", "expected_output": expected}
    headers = {"Content-Type": "application/json", **({"X-Auth-Token": config.JUDGE0_KEY} if config.JUDGE0_KEY else {})}
    req = urllib.request.Request(config.JUDGE0_URL + "/submissions?base64_encoded=false&wait=true", json.dumps(payload).encode(), headers)
    try:
        with urllib.request.urlopen(req, timeout=20) as res:
            out = json.load(res)
        status = {3: "accepted", 4: "wrong"}.get(out["status"]["id"], "error")
        return status, (out.get("compile_output") or out.get("stderr") or out.get("stdout") or out["status"].get("description", ""))[:4000]
    except Exception:
        return "not_run", "The code execution service could not be reached. Try again later."


class Attempt(BaseModel):
    answer: str = Field(min_length=1, max_length=20000)


@route("POST", "/api/coding/problems/{id:int}/submit", roles=("student",), body=Attempt)
def attempt(ctx):
    ctx.limit("code", 20, 60, str(ctx.mid))
    p = db.one("SELECT * FROM coding_problems WHERE id=$1 AND institution_id=$2", ctx.params["id"], ctx.iid)
    if not p:
        raise ApiError(404, "Problem not found")
    if p["kind"] == "mcq":
        status = "accepted" if ctx.body.answer == str(p["correct_option"]) else "wrong"
        output = "Correct!" if status == "accepted" else "Not quite. Try again."
    else:
        status, output = run_code(p["language"], ctx.body.answer, p["sample_input"], p["expected_output"])
    db.insert("coding_submissions", {"institution_id": ctx.iid, "problem_id": p["id"], "student_member_id": ctx.mid,
                                     "answer": ctx.body.answer, "status": status, "output": output})
    return {"status": status, "output": output}


# ---- notifications ----------------------------------------------------------
@route("GET", "/api/notifications")
def notifications(ctx):
    _, size, offset = ctx.page(30, 100)
    return {"unread": db.one("SELECT count(*) n FROM notifications WHERE member_id=$1 AND read_at IS NULL", ctx.mid)["n"],
            "items": db.q(f"SELECT id, category, title, body, link, read_at, created_at FROM notifications WHERE member_id=$1 "
                          f"ORDER BY id DESC LIMIT {size} OFFSET {offset}", ctx.mid)}


@route("POST", "/api/notifications/{id:int}/read")
def read_one(ctx):
    db.q("UPDATE notifications SET read_at=now() WHERE id=$1 AND member_id=$2 AND read_at IS NULL", ctx.params["id"], ctx.mid)
    return {"ok": True}


@route("POST", "/api/notifications/read-all")
def read_all(ctx):
    db.q("UPDATE notifications SET read_at=now() WHERE member_id=$1 AND read_at IS NULL", ctx.mid)
    return {"ok": True}


@route("GET", "/api/modules/{key}/items")
def module_items(ctx):
    key = ctx.params["key"]
    if not db.one("SELECT 1 ok FROM institution_modules WHERE institution_id=$1 AND module_key=$2 AND enabled", ctx.iid, key):
        raise ApiError(404, "This module is not enabled for your college")
    return db.q("""SELECT i.id, i.title, i.description, i.details, i.file_id, f.original_name file_name FROM module_items i
                   LEFT JOIN files f ON f.id=i.file_id WHERE i.institution_id=$1 AND i.module_key=$2 ORDER BY i.id DESC""", ctx.iid, key)


# ---- account ----------------------------------------------------------------
class Preferences(BaseModel):
    enabled: bool = True
    announcements: bool = True
    assignments: bool = True
    exams: bool = True
    timetable: bool = True


class Settings(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    phone: str
    theme: str = Field(pattern="^(light|dark|system)$")
    preferences: Preferences
    avatar_file_id: int | None = None
    _p = field_validator("phone")(clean_phone)


class Password(BaseModel):
    current_password: str = Field(max_length=128)
    password: str
    confirm_password: str
    _s = field_validator("password")(strong)


@route("GET", "/api/settings")
def get_settings(ctx):
    u = ctx.user
    return {**{k: u[k] for k in ("full_name", "email", "phone", "theme", "avatar_file_id", "role", "permissions",
                                 "person_code", "year", "semester", "branch_id", "member_id", "institution_id")},
            "preferences": Preferences(**u["preferences"]).model_dump(),
            "branch": (db.one("SELECT name FROM branches WHERE id=$1", u["branch_id"]) or {}).get("name"),
            "institution": db.one("SELECT id, name, slug, institution_type, address, description, contact_email, contact_phone, "
                                  "academic_year, timezone, logo_file_id FROM institutions WHERE id=$1", ctx.iid)}


@route("PUT", "/api/settings", body=Settings)
def put_settings(ctx):
    b: Settings = ctx.body
    if b.avatar_file_id and b.avatar_file_id != ctx.user["avatar_file_id"] and not db.one(
            "SELECT 1 ok FROM files WHERE id=$1 AND owner_member_id=$2 AND purpose='avatar'", b.avatar_file_id, ctx.mid):
        raise ApiError(422, "Upload your picture again")
    db.q("UPDATE users SET full_name=$1, phone=$2, theme=$3, preferences=$4, avatar_file_id=$5 WHERE id=$6",
         b.full_name.strip(), b.phone, b.theme, b.preferences.model_dump(), b.avatar_file_id, ctx.user["user_id"])
    return get_settings_after(ctx)


def get_settings_after(ctx):
    ctx.user.update(db.one("SELECT full_name, phone, theme, preferences, avatar_file_id FROM users WHERE id=$1", ctx.user["user_id"]))
    return get_settings(ctx)


@route("POST", "/api/settings/password", body=Password)
def change_password(ctx):
    b: Password = ctx.body
    ctx.limit("password", 5, 600, str(ctx.mid))
    row = db.one("SELECT password_hash FROM users WHERE id=$1", ctx.user["user_id"])
    if not security.verify_password(b.current_password, row["password_hash"]):
        raise ApiError(400, "Current password is incorrect")
    if b.password != b.confirm_password:
        raise ApiError(422, "Passwords do not match")
    db.q("UPDATE users SET password_hash=$1 WHERE id=$2", security.hash_password(b.password), ctx.user["user_id"])
    db.q("UPDATE sessions SET revoked_at=now() WHERE user_id=$1 AND id<>$2", ctx.user["user_id"], ctx.user["session_id"])
    return {"message": "Password changed. Other devices were signed out."}


@route("GET", "/api/settings/sessions")
def sessions(ctx):
    rows = db.q("SELECT id, user_agent, ip, created_at FROM sessions WHERE user_id=$1 AND revoked_at IS NULL AND expires_at>now() "
                "ORDER BY created_at DESC", ctx.user["user_id"])
    return [{**r, "current": r["id"] == ctx.user["session_id"]} for r in rows]


@route("DELETE", "/api/settings/sessions/{sid}")
def revoke(ctx):
    db.q("UPDATE sessions SET revoked_at=now() WHERE id=$1 AND user_id=$2", ctx.params["sid"], ctx.user["user_id"])
    return {"ok": True}


@route("POST", "/api/auth/logout")
def logout(ctx):
    db.q("UPDATE sessions SET revoked_at=now() WHERE id=$1", ctx.user["session_id"])
    return {"ok": True}
