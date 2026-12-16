"""Production trusts only the authenticated gateway over the private Unix socket."""
import logging
import os
import re
from time import monotonic
from urllib.parse import urlsplit

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

audit = logging.getLogger("uvicorn.error")


class PortalAccess(BaseHTTPMiddleware):
    def __init__(self, app, *, production, exporters=(), extraction=False):
        super().__init__(app)
        self.production = production
        self.exporters = frozenset(exporters)
        self.extraction = extraction
        self.inflight = {"extract": 0, "export": 0}

    async def dispatch(self, request, call_next):
        path = request.url.path.rstrip("/")
        headers = request.headers

        def reject(code, detail):
            return JSONResponse({"detail": detail}, code, headers={"Cache-Control": "no-store"})

        if self.production:
            user = headers.get("x-staff-user", "")
            if not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", user):
                return reject(401, "Staff authentication required.")
            if headers.get("x-portal-request") != "1" or headers.get("sec-fetch-site", "same-origin") not in ("same-origin", "none"):
                return reject(403, "Use the reception portal.")
            if path.startswith(("/docs", "/openapi.json", "/redoc")):
                return reject(404, "Unavailable.")
        else:
            user = "local"
            local_hosts = {"localhost", "127.0.0.1", "::1", "testserver"}
            origin = headers.get("origin")
            if request.url.hostname not in local_hosts or (origin and urlsplit(origin).hostname not in local_hosts):
                return reject(403, "Development is local only.")

        request.state.staff = user
        request.state.production = self.production
        request.state.can_export = not self.production or user in self.exporters
        request.state.can_extract = not self.production or self.extraction
        action = {"/patients/export": "export", "/extract": "extract"}.get(path)
        if action == "export" and not request.state.can_export:
            audit.warning("portal staff=%s action=export status=403", user)
            return reject(403, "Excel export requires export permission.")
        if action == "extract" and not request.state.can_extract:
            return reject(403, "External processing is disabled.")

        size = headers.get("content-length", "0")
        limit = 31 * 1024 * 1024 if action == "extract" else 64 * 1024
        if not size.isdecimal() or len(size) > 12 or int(size) > limit:
            return reject(413, "Request too large.")
        if action:
            if self.inflight[action] >= {"extract": 2, "export": 1}[action]:
                return reject(429, "Service busy. Please retry shortly.")
            self.inflight[action] += 1
        started = monotonic()
        status = 500
        try:
            response = await call_next(request)
            response.headers["Cache-Control"] = "no-store"
            status = response.status_code
            return response
        finally:
            if action:
                self.inflight[action] -= 1
            if self.production:
                route = getattr(request.scope.get("route"), "path", "unknown")
                audit.info("portal staff=%s method=%s route=%s status=%d duration_ms=%d",
                           user, request.method, route, status, (monotonic() - started) * 1000)


def access_options():
    mode = os.getenv("PORTAL_MODE", "development")
    if mode not in {"development", "production"}:
        raise RuntimeError("Invalid PORTAL_MODE")
    return dict(production=mode == "production",
                exporters=os.getenv("EXPORT_USERS", "").split(","),
                extraction=os.getenv("ALLOW_EXTERNAL_AI") == "true")
