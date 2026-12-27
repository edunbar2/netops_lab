"""The web service behind the learning site."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncIterator, Dict, Iterable, List, Literal, Optional

from fastapi import FastAPI, HTTPException, Response, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field

from netops_labs.consoles.telnet import resolve_console_host
from netops_labs.gns3.client import explain_request_error, request_json
from netops_labs.gns3.servers import ServerList
from netops_labs.learning.lab_runner import LabError, LabRunner
from netops_labs.learning.store import READY, LearningStore
from netops_labs.learning.student_view import GUIDED, StudentView
from netops_labs.web.consoles import Address, ConsoleHub, DeviceConsole
from netops_labs.web.request_guard import RequestGuard

Mode = Literal["guided", "challenge"]


class NewSession(BaseModel):
    lab_id: str
    mode: Mode = GUIDED


class SessionChange(BaseModel):
    mode: Optional[Mode] = None
    step: Optional[int] = Field(None, ge=0)
    hints_shown: Optional[int] = Field(None, ge=0)
    notes: Optional[str] = Field(None, max_length=20_000)


class Finish(BaseModel):
    notes: str = Field("", max_length=20_000)
    completed: bool


def create_app(
    catalog: Dict[str, Any],
    servers: ServerList,
    settings: Dict[str, Any],
    data_dir: Path,
    pages_dir: Path,
    allowed_hosts: Iterable[str] = (),
) -> FastAPI:
    store = LearningStore(data_dir / "learning.sqlite3")
    runner = LabRunner(catalog, servers, store, settings, data_dir / "labs")
    student_view = StudentView(catalog, store, settings.get("host_type") or "alpine")
    consoles = ConsoleHub()

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        yield
        await consoles.close_all()

    app = FastAPI(title="NetOps Labs", lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json")
    app.add_middleware(RequestGuard, allowed_hosts=allowed_hosts)

    @app.exception_handler(LabError)
    def explain_lab_error(_request: Any, error: LabError) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, status_code=409)

    def describe(session: Dict[str, Any]) -> Dict[str, Any]:
        return student_view.session(session, runner.device_states(session))

    def find_session(session_id: str) -> Dict[str, Any]:
        try:
            return store.session(session_id)
        except KeyError as exc:
            raise HTTPException(404, "This lab session does not exist.") from exc

    def require(part: str, item_id: str, name: str) -> None:
        if item_id not in catalog[part]:
            raise HTTPException(404, f"There is no {name} called {item_id}.")

    @app.get("/api/tracks")
    def list_tracks() -> List[Dict[str, Any]]:
        return student_view.tracks()

    @app.get("/api/tracks/{track_id}")
    def read_track(track_id: str) -> Dict[str, Any]:
        require("tracks", track_id, "track")
        return student_view.track(track_id)

    @app.get("/api/lessons/{lesson_id}")
    def read_lesson(lesson_id: str) -> Dict[str, Any]:
        require("lessons", lesson_id, "lesson")
        return student_view.lesson(lesson_id)

    @app.post("/api/lessons/{lesson_id}/finish", status_code=204)
    def finish_lesson(lesson_id: str) -> Response:
        require("lessons", lesson_id, "lesson")
        store.finish_lesson(lesson_id)
        return Response(status_code=204)

    @app.get("/api/labs/{lab_id}")
    def read_lab(lab_id: str) -> Dict[str, Any]:
        require("scenarios", lab_id, "lab")
        return student_view.lab(lab_id)

    @app.get("/api/sessions")
    def list_sessions() -> List[Dict[str, Any]]:
        return [describe(session) for session in store.current_sessions()]

    @app.post("/api/sessions", status_code=201)
    def start_session(new: NewSession) -> Dict[str, Any]:
        require("scenarios", new.lab_id, "lab")
        if new.mode == GUIDED and not catalog["scenarios"][new.lab_id].get("walkthrough_steps"):
            raise LabError("This lab has no written steps yet. Take it as a challenge.")
        return describe(runner.start(new.lab_id, new.mode))

    @app.get("/api/sessions/{session_id}")
    def read_session(session_id: str) -> Dict[str, Any]:
        return describe(find_session(session_id))

    @app.patch("/api/sessions/{session_id}")
    def change_session(session_id: str, change: SessionChange) -> Dict[str, Any]:
        session = find_session(session_id)
        fields = change.model_dump(exclude_none=True)
        if fields.get("mode") == GUIDED and not catalog["scenarios"][session["lab_id"]].get("walkthrough_steps"):
            raise LabError("This lab has no written steps yet.")
        if fields:
            store.update_session(session_id, **fields)
        return describe(find_session(session_id))

    @app.post("/api/sessions/{session_id}/finish")
    async def finish_session(session_id: str, finish: Finish) -> Dict[str, Any]:
        await asyncio.to_thread(find_session, session_id)
        await asyncio.to_thread(runner.remove, session_id, notes=finish.notes, completed=finish.completed)
        await consoles.close_session(session_id)
        return await asyncio.to_thread(lambda: describe(find_session(session_id)))

    def find_console(session_id: str, device: str) -> Address:
        session = store.session(session_id)
        if session["status"] != READY:
            raise LabError("This lab is not running.")
        if device not in session["nodes"]:
            raise LabError(f"This lab has no device called {device}.")
        server = servers.get(session["server_id"])
        node = request_json("GET", server.url, f"/v2/projects/{session['project_id']}/nodes/{session['nodes'][device]}")
        if node.get("console_type") != "telnet":
            raise LabError(f"{device} has a screen instead of a text console. The site cannot show it yet.")
        return resolve_console_host(node, server.url), int(node["console"])

    @app.websocket("/api/sessions/{session_id}/consoles/{device}")
    async def open_console(socket: WebSocket, session_id: str, device: str) -> None:
        """Send terminal bytes to the browser. It answers with {"type": text} or {"run": [commands]}."""
        await socket.accept()
        try:
            console = await consoles.connect(
                session_id, device, lambda: asyncio.to_thread(find_console, session_id, device)
            )
        except Exception as exc:
            await socket.send_json({"error": _explain_console_error(device, exc)})
            await socket.close()
            return
        await _share_console(socket, console)

    @app.get("/api/{path:path}", include_in_schema=False)
    def unknown_api_path(path: str) -> None:
        raise HTTPException(404, f"There is nothing at /api/{path}.")

    # Requests only choose from this list. A path that someone sends never reaches the disk.
    pages = {
        file.relative_to(pages_dir).as_posix(): file
        for file in pages_dir.rglob("*")
        if file.is_file() and not file.is_symlink()
    }

    @app.get("/{path:path}", include_in_schema=False)
    def read_page(path: str) -> Response:
        """Serve the built site. Its pages are all drawn by index.html."""
        file = pages.get(path) or pages.get("index.html")
        if file is None:
            return PlainTextResponse(
                "The site has not been built yet. Run 'npm ci' and 'npm run build' in web/, then start it again.", 503
            )
        # Files under _app/immutable have their version in their name.
        keep = (
            "public, max-age=31536000, immutable"
            if path.startswith("_app/immutable/") and path in pages
            else "no-cache"
        )
        return FileResponse(file, headers={"cache-control": keep})

    return app


def _explain_console_error(device: str, error: Exception) -> str:
    if isinstance(error, (OSError, asyncio.TimeoutError)) and not hasattr(error, "response"):
        return f"Could not reach the console of {device}. It may still be starting."
    if isinstance(error, KeyError):
        return "This lab session does not exist, or its server is no longer in the settings."
    return explain_request_error(error)


async def _share_console(socket: WebSocket, console: DeviceConsole) -> None:
    window = console.open_window()

    async def show_output() -> None:
        while (text := await window.get()) is not None:
            await socket.send_bytes(text)
        await socket.close()

    async def read_input() -> None:
        while True:
            message = await socket.receive_json()
            if isinstance(message.get("type"), str):
                await console.type(message["type"])
            elif isinstance(message.get("run"), list):
                await console.run([str(command) for command in message["run"]])

    tasks = [asyncio.create_task(show_output()), asyncio.create_task(read_input())]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        console.close_window(window)
        for task in tasks:
            task.cancel()
        for result in await asyncio.gather(*tasks, return_exceptions=True):
            if isinstance(result, Exception) and not isinstance(result, (WebSocketDisconnect, RuntimeError)):
                raise result
