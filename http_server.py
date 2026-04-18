#!/usr/bin/env python3
"""
MCP1 HTTP server.

Wraps DoggiMCP in MCP Streamable HTTP transport (FastMCP).
Requires header: X-API-Key: <value of MCP_API_KEY env var>

Run locally:
    MCP_API_KEY=test python3 http_server.py
    # health: curl http://localhost:8000/health
    # mcp:    curl -H "X-API-Key: test" http://localhost:8000/mcp
"""

import os
import sys

# ── Guard: refuse to start without an API key ─────────────────────────────────
API_KEY = os.environ.get("MCP_API_KEY", "").strip()
if not API_KEY:
    sys.stderr.write(
        "FATAL: MCP_API_KEY env var is not set.\n"
        "Generate one:  python3 -c \"import secrets; print(secrets.token_urlsafe(32))\"\n"
        "Then:          export MCP_API_KEY=<the value>\n"
    )
    sys.exit(1)

from starlette.middleware.base import BaseHTTPMiddleware  # noqa: E402
from starlette.requests import Request                    # noqa: E402
from starlette.responses import JSONResponse              # noqa: E402
from starlette.routing import Route                       # noqa: E402

from server import DoggiMCP                              # noqa: E402

# ── Business logic ─────────────────────────────────────────────────────────────
doggi = DoggiMCP()


# ── FastMCP setup ──────────────────────────────────────────────────────────────
try:
    from fastmcp import FastMCP
except ImportError:
    sys.stderr.write(
        "fastmcp not installed. Run:  pip install -r requirements.txt\n"
    )
    sys.exit(1)

mcp = FastMCP("MCP1-Doggi")


@mcp.tool(description="Lesson content by number")
def get_lesson(lesson_num: int) -> str:
    return doggi.get_lesson(lesson_num)


@mcp.tool(description="North star framework")
def get_framework() -> str:
    return doggi.get_framework()


@mcp.tool(description="Doggi triggers, red flags, strengths")
def get_archetype_triggers() -> str:
    return doggi.get_archetype_triggers()


@mcp.tool(description="Coaching style for lesson")
def get_coaching_intervention(lesson_num: int) -> str:
    return doggi.get_coaching_intervention(lesson_num)


@mcp.tool(description="Where the client is now")
def get_progress_state() -> str:
    return doggi.get_progress_state()


@mcp.tool(description="Match user text against triggers")
def analyze_response(user_response: str, lesson_num: int) -> str:
    return doggi.analyze_response(user_response, lesson_num)


@mcp.tool(description="Next lesson number")
def next_lesson(current_lesson: int) -> str:
    return doggi.next_lesson(current_lesson)


# ── Auth middleware ────────────────────────────────────────────────────────────
class APIKeyAuth(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.url.path == "/health":
            return await call_next(request)
        if request.headers.get("x-api-key") != API_KEY:
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        return await call_next(request)


async def health(_request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok"})


# ── Build ASGI app: try both FastMCP API variants ─────────────────────────────
def build_app():
    """
    FastMCP's HTTP API has changed across versions.
    We try the newer form first, fall back to the older one,
    and give a clear error if neither exists.
    """
    # FastMCP >= 2.x: http_app(transport="streamable-http")
    if hasattr(mcp, "http_app"):
        base = mcp.http_app(transport="streamable-http")
    # FastMCP ~1.x: streamable_http_app()
    elif hasattr(mcp, "streamable_http_app"):
        base = mcp.streamable_http_app()
    else:
        sys.stderr.write(
            "ERROR: This version of FastMCP doesn't expose http_app or "
            "streamable_http_app.\n"
            "Run: pip install --upgrade fastmcp\n"
        )
        sys.exit(1)

    # Inject auth and health route
    base.add_middleware(APIKeyAuth)
    base.router.routes.insert(0, Route("/health", health, methods=["GET"]))
    return base


app = build_app()

# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    print(f"MCP1 starting on port {port}")
    print(f"Health: http://localhost:{port}/health")
    print(f"MCP:    http://localhost:{port}/mcp  (needs X-API-Key header)")
    uvicorn.run(app, host="0.0.0.0", port=port)
