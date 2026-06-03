from typing import Iterable, Set, Callable
from fastapi import Request
from starlette.responses import JSONResponse, Response
from starlette.middleware.base import BaseHTTPMiddleware


# ==========================================================
# 🔹 Middleware
# ==========================================================

class AllowedHostsMiddleware(BaseHTTPMiddleware):
    """
    Middleware to restrict requests to specific allowed hosts.
    Supports wildcard "*" to allow all hosts.
    """

    def __init__(self, app, allowed_hosts: Iterable[str]):
        super().__init__(app)

        # Normalize hosts (lowercase, no port)
        self.allowed_hosts: Set[str] = {
            host.lower() for host in allowed_hosts
        }

    async def dispatch(
        self,
        request: Request,
        call_next: Callable
    ) -> Response:

        # --------------------------------------------------
        # 1️⃣ Allow Preflight Requests
        # --------------------------------------------------
        if request.method == "OPTIONS":
            return await call_next(request)

        # --------------------------------------------------
        # 2️⃣ Extract Host (Ignore Port)
        # --------------------------------------------------
        raw_host = request.headers.get("host", "")
        host = raw_host.split(":")[0].lower()

        # --------------------------------------------------
        # 3️⃣ Validate Host
        # --------------------------------------------------
        if "*" not in self.allowed_hosts and host not in self.allowed_hosts:
            return JSONResponse(
                content={"detail": "Host not allowed"},
                status_code=400
            )

        # --------------------------------------------------
        # 4️⃣ Continue Request Chain
        # --------------------------------------------------
        return await call_next(request)