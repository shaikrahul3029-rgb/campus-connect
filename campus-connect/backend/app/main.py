from contextlib import asynccontextmanager

from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import FileResponse, HTMLResponse, JSONResponse
from starlette.routing import Route

from . import config, db, openapi
from . import routes as _routes  # noqa: F401
from .http import starlette_routes

DOCS = """<!doctype html><title>Campus Connect API</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5.17.14/swagger-ui.css"><div id="ui"></div>
<script src="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5.17.14/swagger-ui-bundle.js"></script>
<script>SwaggerUIBundle({url:"/api/openapi.json",dom_id:"#ui"})</script>"""


async def spa(request):
    path = request.path_params["path"]
    if path.startswith("api/"):
        return JSONResponse({"error": "Not found"}, 404)
    target = (config.FRONTEND_DIST / path).resolve()
    if path and target.is_file() and target.is_relative_to(config.FRONTEND_DIST.resolve()):
        return FileResponse(target)
    index = config.FRONTEND_DIST / "index.html"
    return FileResponse(index) if index.exists() else HTMLResponse("Build the frontend first: npm run build", 503)


class SecurityHeaders(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        return response


@asynccontextmanager
async def lifespan(app):
    db.migrate()
    yield


app = Starlette(lifespan=lifespan, middleware=[Middleware(SecurityHeaders)], routes=[
    *starlette_routes(),
    Route("/api/openapi.json", lambda r: JSONResponse(openapi.spec())),
    Route("/api/docs", lambda r: HTMLResponse(DOCS)),
    Route("/{path:path}", spa),
])
