import re
import secrets

from pydantic import BaseModel, Field, field_validator, model_validator
from .. import config, db, security
from ..http import ApiError, route

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")
PHONE = re.compile(r"^\+?[0-9]{10,15}$")


def clean_email(v: str) -> str:
    v = v.strip().lower()
    if len(v) > 200 or not EMAIL.match(v):
        raise ValueError("Enter a valid email address")
    return v


def clean_phone(v: str) -> str:
    v = re.sub(r"[\s\-()]", "", v)
    if not PHONE.match(v):
        raise ValueError("Enter a valid phone number (10 to 15 digits)")
    return v


def strong(v: str) -> str:
    if not (8 <= len(v) <= 128 and re.search("[A-Za-z]", v) and re.search("[0-9]", v)):
        raise ValueError("Use at least 8 characters with a letter and a number")
    return v


class Account(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: str
    phone: str
    password: str
    confirm_password: str
    _e = field_validator("email")(clean_email)
    _p = field_validator("phone")(clean_phone)
    _s = field_validator("password")(strong)

    @model_validator(mode="after")
    def same(self):
        if self.password != self.confirm_password:
            raise ValueError("Passwords do not match")
        return self


class Register(Account):
    role: str = Field(pattern="^(student|faculty)$")
    college: str = Field(min_length=3, max_length=300, description="Invitation code, portal slug or portal link")
    person_code: str = Field(min_length=1, max_length=40)
    branch_id: int | None = None
    year: int | None = Field(None, ge=1, le=12)
    semester: int | None = Field(None, ge=1, le=12)


class Login(BaseModel):
    identifier: str = Field(max_length=200)
    password: str = Field(max_length=128)
    remember: bool = False
    role: str | None = None


class Forgot(BaseModel):
    email: str
    _e = field_validator("email")(clean_email)


class Verify(Forgot):
    otp: str = Field(pattern=r"^\d{6}$")


class Reset(Forgot):
    reset_token: str = Field(max_length=100)
    password: str
    confirm_password: str
    _s = field_validator("password")(strong)


def find_college(value: str):
    """Returns (institution, matched_role_or_None). Invite codes prove an invitation; links do not."""
    value = value.strip().rstrip("/")
    inst = db.one("SELECT *, CASE WHEN student_code=$1 THEN 'student' ELSE 'faculty' END code_role FROM institutions "
                  "WHERE student_code=$1 OR faculty_code=$1", value.upper())
    if inst:
        return inst, inst["code_role"]
    slug = value.split("/college/")[-1].lower()
    return db.one("SELECT * FROM institutions WHERE slug=$1", slug), None


def create_user(body: Account):
    if db.one("SELECT 1 ok FROM users WHERE email=$1 OR phone=$2", body.email, body.phone):
        raise ApiError(409, "An account with this email or phone number already exists")
    return db.insert("users", {"full_name": body.full_name.strip(), "email": body.email, "phone": body.phone,
                               "password_hash": security.hash_password(body.password)})


@route("GET", "/api/public/join", public=True)
def join_info(ctx):
    ctx.limit("join", 600, 300)
    inst, _ = find_college(ctx.query.get("college", ""))
    if not inst:
        raise ApiError(404, "No college matches that code or link")
    return {"name": inst["name"], "slug": inst["slug"],
            "branches": db.q("SELECT id, name FROM branches WHERE institution_id=$1 ORDER BY name", inst["id"])}


@route("POST", "/api/auth/register", public=True, body=Register)
def register(ctx):
    b: Register = ctx.body
    ctx.limit("register", 200, 3600)
    inst, code_role = find_college(b.college)
    if not inst:
        raise ApiError(404, "No college matches that code or link")
    if code_role and code_role != b.role:
        raise ApiError(422, f"That invitation code is for {code_role} accounts")
    if b.role == "student" and not (b.branch_id and b.year and b.semester):
        raise ApiError(422, "Students must choose a branch, year and semester")
    if b.branch_id and not db.one("SELECT 1 ok FROM branches WHERE id=$1 AND institution_id=$2", b.branch_id, inst["id"]):
        raise ApiError(422, "Choose a branch from this college")
    # invited students are active at once; faculty and link-only signups wait for approval
    status = "active" if b.role == "student" and code_role == "student" else "pending"
    with db.transaction():
        user = create_user(b)
        member = db.insert("institution_members", {
            "institution_id": inst["id"], "user_id": user["id"], "role": b.role, "status": status,
            "person_code": b.person_code.strip(), "branch_id": b.branch_id if b.role == "student" else None,
            "year": b.year if b.role == "student" else None, "semester": b.semester if b.role == "student" else None})
        db.insert("activity_logs", {"institution_id": inst["id"], "member_id": member["id"], "action": "register",
                                    "entity": b.role, "entity_id": member["id"], "summary": b.full_name})
    return {"status": status, "message": "Account created. You can sign in now." if status == "active"
            else "Account created. A college administrator must approve it before you can sign in."}


@route("POST", "/api/auth/login", public=True, body=Login)
def login(ctx):
    b: Login = ctx.body
    identifier = b.identifier.strip().lower()
    if "@" not in identifier:
        identifier = re.sub(r"[\s\-()]", "", identifier)
    ctx.limit("login-ip", 300, 300)
    ctx.limit("login-id", 8, 300, f"{ctx.ip}:{identifier}")
    row = db.one("""SELECT u.id, u.password_hash, m.role, m.status, m.institution_id, m.id member_id FROM users u
                    JOIN institution_members m ON m.user_id=u.id WHERE u.email=$1 OR u.phone=$1""", identifier)
    if not row or not security.verify_password(b.password, row["password_hash"]):
        raise ApiError(401, "Incorrect email/phone or password")
    if row["status"] != "active":
        raise ApiError(403, "Your account is waiting for approval" if row["status"] == "pending" else "Your account is disabled")
    if b.role == "student" and row["role"] != "student" or b.role == "faculty" and row["role"] == "student":
        raise ApiError(403, f"Please use the {'student' if row['role'] == 'student' else 'faculty'} login tab")
    return {"token": security.create_session(row["id"], b.remember, ctx.agent, ctx.ip)}


@route("POST", "/api/auth/forgot-password", public=True, body=Forgot)
def forgot(ctx):
    ctx.limit("forgot-ip", 60, 900)
    ctx.limit("forgot-email", 3, 900, ctx.body.email)
    user = db.one("SELECT id FROM users WHERE email=$1", ctx.body.email)
    if user:
        code = f"{secrets.randbelow(1_000_000):06d}"
        db.q("UPDATE password_otps SET used=true WHERE user_id=$1", user["id"])
        db.q("INSERT INTO password_otps (user_id, code_hash, expires_at) VALUES ($1,$2, now() + make_interval(mins => $3))",
             user["id"], security.keyed_hash(code), config.OTP_MINUTES)
        security.send_otp(ctx.body.email, code)
    return {"message": "If that email is registered, a six-digit code has been sent."}


def _otp_row(email):
    return db.one("""SELECT o.* FROM password_otps o JOIN users u ON u.id=o.user_id
                     WHERE u.email=$1 AND NOT o.used AND o.expires_at>now() ORDER BY o.id DESC LIMIT 1""", email)


@route("POST", "/api/auth/verify-otp", public=True, body=Verify)
def verify_otp(ctx):
    ctx.limit("otp", 100, 900)
    row = _otp_row(ctx.body.email)
    if row:
        attempt = db.one("UPDATE password_otps SET attempts=attempts+1 WHERE id=$1 AND attempts<5 RETURNING id", row["id"])
        if attempt and row["code_hash"] == security.keyed_hash(ctx.body.otp):
            token = secrets.token_urlsafe(32)
            db.q("UPDATE password_otps SET reset_token_hash=$1 WHERE id=$2", security.keyed_hash(token), row["id"])
            return {"reset_token": token}
    raise ApiError(400, "That code is wrong or has expired")


@route("POST", "/api/auth/reset-password", public=True, body=Reset)
def reset_password(ctx):
    b: Reset = ctx.body
    ctx.limit("reset", 60, 900)
    if b.password != b.confirm_password:
        raise ApiError(422, "Passwords do not match")
    row = _otp_row(b.email)
    if not row or row["reset_token_hash"] != security.keyed_hash(b.reset_token):
        raise ApiError(400, "This reset session has expired. Request a new code.")
    with db.transaction():
        db.q("UPDATE users SET password_hash=$1 WHERE id=$2", security.hash_password(b.password), row["user_id"])
        db.q("UPDATE password_otps SET used=true WHERE id=$1", row["id"])
        db.q("UPDATE sessions SET revoked_at=now() WHERE user_id=$1", row["user_id"])
    return {"message": "Password changed. Sign in with your new password."}
