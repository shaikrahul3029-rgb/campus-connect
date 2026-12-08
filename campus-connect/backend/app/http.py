"""Route registry on Starlette: authentication, roles, permissions, Pydantic validation,
error handling. Handlers are plain functions run in a worker thread."""
import re
import traceback

from pydantic import BaseModel, ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from . import config, db, security

ROUTES: list = []
PERMISSIONS = ["academics", "rooms", "map", "timetable", "exams", "syllabus", "assignments", "students",
               "results", "announcements", "events", "coding", "modules_content"]


class ApiError(Exception):
    def __init__(self, status, message):
        self.status, self.message = status, message


class Ctx:
    user = None
    body = None
    upload = None
    form: dict = {}

    def __init__(self, request: Request):
        self.params = request.path_params
        self.query = request.query_params
        self.ip = request.client.host if request.client else "?"
        self.agent = request.headers.get("user-agent", "")
        self.auth = request.headers.get("authorization", "")

    @property
    def iid(self):
        return self.user["institution_id"]

    @property
    def mid(self):
        return self.user["member_id"]

    def can(self, perm):
        u = self.user
        return u["role"] == "admin" or (u["role"] == "faculty" and perm in u["permissions"])

    def require(self, perm):
        if not self.can(perm):
            raise ApiError(403, "You do not have permission for this action")

    def page(self, default=25, maximum=500):
        try:
            page = max(1, int(self.query.get("page", 1)))
            size = min(maximum, max(1, int(self.query.get("page_size", default))))
        except ValueError:
            raise ApiError(422, "page and page_size must be numbers")
        return page, size, (page - 1) * size

    def limit(self, bucket, limit, seconds, key=None):
        if not security.allow(f"{bucket}:{key or self.ip}", limit, seconds):
            raise ApiError(429, "Too many attempts. Please wait a few minutes and try again.")

    def log(self, action, entity, entity_id=None, summary=""):
        db.insert("activity_logs", {"institution_id": self.iid, "member_id": self.mid, "action": action,
                                    "entity": entity, "entity_id": entity_id, "summary": summary[:300]})


def route(method, path, *, public=False, roles=None, body: type[BaseModel] | None = None):
    def wrap(fn):
        ROUTES.append({"method": method, "path": path, "fn": fn, "public": public, "roles": roles, "body": body})
        return fn
    return wrap


def _authenticate(ctx):
    token = ctx.auth.removeprefix("Bearer ").strip()
    claims = security.read_token(token) if token else None
    user = claims and db.one(
        """SELECT u.id user_id, u.full_name, u.email, u.phone, u.avatar_file_id, u.theme, u.preferences,
                  m.id member_id, m.institution_id, m.role, m.status, m.permissions, m.person_code,
                  m.branch_id, m.section_id, m.year, m.semester, s.id session_id
           FROM sessions s JOIN users u ON u.id=s.user_id JOIN institution_members m ON m.user_id=u.id
           WHERE s.id=$1 AND u.id=$2 AND s.revoked_at IS NULL AND s.expires_at > now()""",
        claims["sid"], claims["sub"])
    if not user:
        raise ApiError(401, "Please sign in again")
    if user["status"] != "active":
        raise ApiError(403, "Your account is not active. Ask your college administrator.")
    return user


def _run(spec, ctx, raw):
    with db.connection():
        if not spec["public"]:
            ctx.user = _authenticate(ctx)
            if spec["roles"] and ctx.user["role"] not in spec["roles"]:
                raise ApiError(403, "Your role cannot access this resource")
        if spec["body"]:
            ctx.body = spec["body"].model_validate_json(raw or b"{}")
        else:
            ctx.raw = raw
        return spec["fn"](ctx)


def _endpoint(spec):
    async def endpoint(request: Request):
        ctx = Ctx(request)
        try:
            raw = b""
            if request.method in ("POST", "PUT", "PATCH"):
                length = int(request.headers.get("content-length") or 0)
                if length > config.MAX_UPLOAD + 100_000:
                    raise ApiError(413, "Request is too large")
                if request.headers.get("content-type", "").startswith("multipart/"):
                    form = await request.form(max_files=1, max_fields=10)
                    ctx.form = {k: v for k, v in form.items() if not isinstance(v, UploadFile)}
                    f = form.get("file")
                    if isinstance(f, UploadFile):
                        ctx.upload = (f.filename or "file", await f.read(config.MAX_UPLOAD + 1))
                else:
                    raw = bytearray()
                    async for chunk in request.stream():
                        raw += chunk
                        if len(raw) > 1_000_000:
                            raise ApiError(413, "Request is too large")
                    raw = bytes(raw)
            result = await run_in_threadpool(_run, spec, ctx, raw)
            return result if isinstance(result, Response) else JSONResponse(result)
        except ApiError as e:
            return JSONResponse({"error": e.message}, e.status)
        except ValidationError as e:
            fields = {".".join(map(str, x["loc"])) or "body": x["msg"].removeprefix("Value error, ") for x in e.errors()}
            return JSONResponse({"error": "; ".join(f"{k}: {v}" for k, v in fields.items()), "fields": fields}, 422)
        except db.DBError as e:
            known = {"23505": (409, "A record with these details already exists"),
                     "23503": (409, "A linked record is missing, or this item is still in use"),
                     "23514": (422, "A value is outside the allowed range"),
                     "23502": (422, "A required value is missing")}
            if e.code in known:
                status, msg = known[e.code]
                return JSONResponse({"error": msg}, status)
            if e.code.startswith("22"):
                return JSONResponse({"error": "Invalid value in request"}, 422)
            traceback.print_exc()
            return JSONResponse({"error": "Database error"}, 500)
        except Exception:
            traceback.print_exc()
            return JSONResponse({"error": "Something went wrong"}, 500)
    return endpoint


def starlette_routes():
    # static paths first so that e.g. /api/faculty/logs wins over /api/faculty/{resource}
    ordered = sorted(ROUTES, key=lambda s: len(re.findall("{", s["path"])))
    return [Route(s["path"], _endpoint(s), methods=[s["method"]]) for s in ordered]
