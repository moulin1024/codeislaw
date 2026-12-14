"""Standalone Browser Courtroom Server (`codeislaw courtroom --port 8765`).

Serves the exact same bundled `courtroom.html` used by the Antigravity MCP App,
bridging UI actions over local HTTP (`POST /api/tool/{name}`) so OpenCode TUI
users and conference projectors get the full interactive Legal Topography UI.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse
from starlette.routing import Route

from codeislaw.mcp_server import (
    app_compile_precedent,
    app_decide_amendment,
    app_get_landscape,
    app_run_formal_court,
    courtroom_html,
)


def create_courtroom_web_app(default_repo: str = "") -> Starlette:
    """Create the ASGI Starlette app serving the interactive Courtroom Dashboard."""

    async def index(_request: Request) -> HTMLResponse:
        return HTMLResponse(courtroom_html())

    async def healthz(_request: Request) -> JSONResponse:
        return JSONResponse({"status": "ok", "default_repo": default_repo})

    async def call_tool(request: Request) -> JSONResponse:
        tool_name = request.path_params["tool_name"]
        try:
            body: dict[str, Any] = await request.json()
        except Exception:
            body = {}

        repo_path = str(body.get("repo_path") or "")
        if not repo_path and default_repo:
            repo_path = default_repo

        try:
            if tool_name == "app_get_landscape":
                res = app_get_landscape(repo_path=repo_path)
            elif tool_name == "app_run_formal_court":
                res = app_run_formal_court(
                    repo_path=repo_path,
                    run_tests=bool(body.get("run_tests", False)),
                )
            elif tool_name == "app_compile_precedent":
                res = app_compile_precedent(
                    repo_path=repo_path,
                    article_id=str(body["article_id"]),
                    holding=body["holding"],
                    case_summary=str(body["case_summary"]),
                    ruling_principle=str(body["ruling_principle"]),
                )
            elif tool_name == "app_decide_amendment":
                res = app_decide_amendment(
                    repo_path=repo_path,
                    amendment_id=str(body["amendment_id"]),
                    decision=body["decision"],
                    sovereign=str(body.get("sovereign") or "human_sovereign"),
                )
            else:
                return JSONResponse({"error": f"Unknown courtroom tool: {tool_name}"}, status_code=404)
        except Exception as exc:
            return JSONResponse({"error": f"{type(exc).__name__}: {exc}"}, status_code=400)

        text_parts = [c.text for c in (res.content or []) if hasattr(c, "text")]
        return JSONResponse(
            {
                "summary": "\n".join(text_parts),
                "structuredContent": res.structured_content,
            }
        )

    return Starlette(
        routes=[
            Route("/", index, methods=["GET"]),
            Route("/healthz", healthz, methods=["GET"]),
            Route("/api/tool/{tool_name:str}", call_tool, methods=["POST"]),
        ]
    )


def serve_courtroom(
    repo: str = "",
    host: str = "127.0.0.1",
    port: int = 8765,
) -> None:
    """Launch Uvicorn serving the browser Courtroom Dashboard."""
    import uvicorn

    resolved = str(Path(repo).expanduser().resolve()) if (repo and repo != "__preview__") else repo
    asgi_app = create_courtroom_web_app(default_repo=resolved)
    uvicorn.run(asgi_app, host=host, port=port, log_level="info")
