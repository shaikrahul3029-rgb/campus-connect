"""Uploads are checked by extension and content, stored outside the web root under random names,
and served only through an authorised endpoint."""
import secrets
from urllib.parse import quote

from starlette.responses import FileResponse

from .. import config, db
from ..http import ApiError, route

OFFICE = "application/vnd.openxmlformats-officedocument."
TYPES = {  # extension: (mime, magic prefix; None = must be UTF-8 text)
    "pdf": ("application/pdf", b"%PDF"), "png": ("image/png", b"\x89PNG"), "jpg": ("image/jpeg", b"\xff\xd8\xff"),
    "jpeg": ("image/jpeg", b"\xff\xd8\xff"), "webp": ("image/webp", b"RIFF"), "zip": ("application/zip", b"PK"),
    "docx": (OFFICE + "wordprocessingml.document", b"PK"), "pptx": (OFFICE + "presentationml.presentation", b"PK"),
    "xlsx": (OFFICE + "spreadsheetml.sheet", b"PK"),
    **{e: ("text/plain", None) for e in ("txt", "py", "c", "cpp", "java")},
}
IMAGES = {"png", "jpg", "jpeg", "webp"}
PURPOSES = {"avatar": None, "submission": None, "logo": "admin", "map": "map", "material": ("syllabus", "assignments", "modules_content"),
            "announcement": "announcements"}


@route("POST", "/api/files")
def upload(ctx):
    ctx.limit("upload", 60, 600, str(ctx.mid))
    purpose = ctx.form.get("purpose", "")
    if purpose not in PURPOSES or not ctx.upload:
        raise ApiError(422, "Choose a file and a valid purpose")
    need = PURPOSES[purpose]
    if need == "admin" and ctx.user["role"] != "admin":
        raise ApiError(403, "Only an administrator can change the logo")
    if need and need != "admin" and not any(ctx.can(p) for p in ([need] if isinstance(need, str) else need)):
        raise ApiError(403, "You do not have permission to upload this")
    name, data = ctx.upload
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext not in TYPES or (purpose in ("avatar", "logo", "map") and ext not in IMAGES):
        raise ApiError(422, "That file type is not allowed")
    if not data or len(data) > config.MAX_UPLOAD:
        raise ApiError(413, f"Files must be between 1 byte and {config.MAX_UPLOAD // 1048576} MB")
    mime, magic = TYPES[ext]
    if magic and not data.startswith(magic):
        raise ApiError(422, "The file content does not match its extension")
    if magic is None:
        try:
            if b"\0" in data:
                raise UnicodeDecodeError("utf-8", b"", 0, 1, "binary")
            data.decode()
        except UnicodeDecodeError:
            raise ApiError(422, "Text files must be valid UTF-8")
    stored = secrets.token_hex(16) + "." + ext
    config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    (config.UPLOAD_DIR / stored).write_bytes(data)
    clean = "".join(c for c in name.replace("\\", "/").split("/")[-1] if c.isprintable())[-120:]
    row = db.insert("files", {"institution_id": ctx.iid, "owner_member_id": ctx.mid, "purpose": purpose,
                              "original_name": clean, "mime": mime, "size": len(data), "stored_name": stored})
    return {"id": row["id"], "name": clean}


def may_read(ctx, f):
    u, fid = ctx.user, f["id"]
    if f["owner_member_id"] == ctx.mid or u["role"] == "admin":
        return True
    p = f["purpose"]
    if p in ("logo", "map", "avatar"):
        return True
    if p == "submission":
        return ctx.can("assignments")
    if u["role"] == "faculty":
        return True
    from .student import announcements_for, assignments_for
    if p == "announcement":
        return any(a["file_id"] == fid for a in announcements_for(ctx, 1000))
    # material: syllabus, study material, module attachment, or an assignment addressed to this student
    return bool(db.one("""SELECT 1 ok FROM syllabus WHERE file_id=$1 UNION SELECT 1 FROM study_materials WHERE file_id=$1
                          UNION SELECT 1 FROM module_items WHERE file_id=$1""", fid)) \
        or any(a["file_id"] == fid for a in assignments_for(ctx))


def send(f, download):
    path = config.UPLOAD_DIR / f["stored_name"]
    if not path.exists():
        raise ApiError(404, "File is missing from storage")
    kind = "attachment" if download else "inline"
    return FileResponse(path, media_type=f["mime"], headers={
        "Content-Disposition": f"{kind}; filename*=UTF-8''{quote(f['original_name'])}",
        "X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"})


@route("GET", "/api/files/{id:int}")
def download(ctx):
    f = db.one("SELECT * FROM files WHERE id=$1 AND institution_id=$2", ctx.params["id"], ctx.iid)
    if not f or not may_read(ctx, f):
        raise ApiError(404, "File not found")
    return send(f, ctx.query.get("download") == "1")


@route("GET", "/api/public/logo/{slug}", public=True)
def logo(ctx):
    f = db.one("SELECT f.* FROM institutions i JOIN files f ON f.id=i.logo_file_id AND f.institution_id=i.id WHERE i.slug=$1",
               ctx.params["slug"])
    if not f:
        raise ApiError(404, "No logo")
    return send(f, False)
