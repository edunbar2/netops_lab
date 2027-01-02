"""The web service behind the learning site."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, AsyncIterator, Awaitable, Callable, Dict, Iterable, List, Literal, Optional, Set

import anyio
from fastapi import FastAPI, HTTPException, Response, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from netops_labs.consoles.telnet import resolve_console_host
from netops_labs.gns3.client import explain_request_error, request_json
from netops_labs.gns3.servers import ServerList
from netops_labs.learning.backup import BackupSchedule
from netops_labs.learning.lab_runner import LabError, LabRunner
from netops_labs.learning.store import BUILDING, DATABASE_NAME, READY, LearningStore
from netops_labs.learning.student_view import GUIDED, StudentView
from netops_labs.web.checkpoints import Checkpoints
from netops_labs.web.consoles import CONNECT_TIMEOUT, Address, ConsoleHub, DeviceConsole
from netops_labs.web.pages import Pages
from netops_labs.web.request_guard import HEALTH_PATH, RequestGuard
from netops_labs.web.screens import relay_screen
from netops_labs.web.work_checks import WorkChecks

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


class Reset(BaseModel):
    device: Optional[str] = None


class NewCheckpoint(BaseModel):
    device: str
    name: str = Field("", max_length=60)


class SkillCheckAnswers(BaseModel):
    """The position of each chosen answer, in the order of the questions. Null means "I'm not sure"."""

    answers: List[Optional[int]] = Field(max_length=500)


class LabQuestionAnswers(BaseModel):
    """The position of each chosen answer, in the order of the questions. Null means "I'm not sure"."""

    answers: List[Optional[int]] = Field(max_length=500)


class Activity:
    """When somebody last started, changed or finished a lab, or typed into one of its devices."""

    last: Optional[datetime] = None

    def note(self) -> None:
        self.last = datetime.now(timezone.utc)


def create_app(
    catalog: Dict[str, Any],
    servers: ServerList,
    settings: Dict[str, Any],
    data_dir: Path,
    pages_dir: Path,
    allowed_hosts: Iterable[str] = (),
    instance: str = "",
    backups: Optional[BackupSchedule] = None,
    build: str = "",
) -> FastAPI:
    store = LearningStore(data_dir / DATABASE_NAME)
    runner = LabRunner(catalog, servers, store, settings, data_dir / "labs", instance)
    student_view = StudentView(catalog, store, settings.get("host_type") or "alpine")
    if store.new_to_tracks:
        student_view.join_tracks_in_use()
    consoles = ConsoleHub()
    # The screens that browsers show now.
    screens: Set[WebSocket] = set()
    activity = Activity()

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        if backups:
            backups.start()
        loop = asyncio.get_running_loop()
        runner.when_ready = lambda session_id, devices: loop.call_soon_threadsafe(
            work_checks.remember_first_settings, session_id, devices
        )
        runner.when_put_back = lambda session_id: loop.call_soon_threadsafe(consoles.note_put_back, session_id)
        runner.resume_removals()
        yield
        runner.stop_removals()
        runner.when_ready = lambda session_id, devices: None
        runner.when_put_back = lambda session_id: None
        if backups:
            backups.stop()
        await work_checks.stop_all()
        await consoles.close_all()

    app = FastAPI(title="NetOps Labs", lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json")
    app.add_middleware(RequestGuard, allowed_hosts=allowed_hosts)

    @app.exception_handler(LabError)
    def explain_lab_error(_request: Any, error: LabError) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, status_code=409)

    def describe(session: Dict[str, Any]) -> Dict[str, Any]:
        view = student_view.session(session, runner.device_states(session))
        view["check"] = student_view.check(session, work_checks.running(session["id"]))
        view["checkpoints"] = store.checkpoints(session["id"])
        device = runner.resetting(session["id"])
        if device:
            # Saved in case the site restarts. While the reset runs, it is not a problem yet.
            view["problems"] = [each for each in view["problems"] if not each.startswith(f"{device}:")]
        return view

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

    def require_path(track_id: str) -> None:
        require("tracks", track_id, "track")
        if not student_view.has_path(track_id):
            raise HTTPException(409, "This track has no path to follow yet.")

    @app.get("/api/my-tracks")
    def list_my_tracks() -> List[Dict[str, Any]]:
        return student_view.my_tracks()

    @app.put("/api/my-tracks/{track_id}", status_code=204)
    def join_track(track_id: str) -> Response:
        require_path(track_id)
        store.join_track(track_id)
        return Response(status_code=204)

    @app.delete("/api/my-tracks/{track_id}", status_code=204)
    def leave_track(track_id: str) -> Response:
        store.leave_track(track_id)
        return Response(status_code=204)

    @app.post("/api/my-tracks/{track_id}/used", status_code=204)
    def use_track(track_id: str) -> Response:
        store.use_track(track_id)
        student_view.viewed = track_id
        return Response(status_code=204)

    @app.get("/api/tracks/{track_id}/skill-check")
    def read_skill_check(track_id: str) -> Dict[str, Any]:
        require("skill_checks", track_id, "skill check for a track")
        return student_view.skill_check(track_id)

    @app.post("/api/tracks/{track_id}/skill-check")
    def take_skill_check(track_id: str, taken: SkillCheckAnswers) -> Dict[str, Any]:
        require("skill_checks", track_id, "skill check for a track")
        try:
            return student_view.take_skill_check(track_id, taken.answers)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.delete("/api/tracks/{track_id}/skill-check", status_code=204)
    def forget_skill_check(track_id: str) -> Response:
        """Drop the result, so that the suggestions follow the path from its beginning again."""
        store.forget_skill_check(track_id)
        return Response(status_code=204)

    @app.get("/api/lessons/{lesson_id}")
    def read_lesson(lesson_id: str) -> Dict[str, Any]:
        require("lessons", lesson_id, "lesson")
        return student_view.lesson(lesson_id)

    @app.post("/api/lessons/{lesson_id}/finish", status_code=204)
    def finish_lesson(lesson_id: str) -> Response:
        require("lessons", lesson_id, "lesson")
        store.finish_lesson(lesson_id)
        student_view.use_item("lesson", lesson_id)
        return Response(status_code=204)

    @app.get("/api/labs/{lab_id}")
    def read_lab(lab_id: str) -> Dict[str, Any]:
        require("scenarios", lab_id, "lab")
        return student_view.lab(lab_id)

    @app.get("/api/search")
    def search_labs(
        q: str = "",
        difficulty: Optional[str] = None,
        type: Optional[str] = None,
        guided: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Search the labs a learner may see.

        Response body: a JSON list, like /api/tracks, of:
          {"kind": "lab", "id": str, "title": str, "minutes": int, "guided": bool,
           "difficulty": "intro"|"easy"|"medium"|"hard", "type": str, "done": bool,
           "track": str|null, "module": str|null}
        `track` is the track id from /api/tracks and `module` is its module title; both are null
        when the lab is not on a track path. Every word of `q` must match the start of a word in
        the title, situation, topic or tags. A result never holds the topic, tags, situation,
        hints, steps or verification commands. Unknown `difficulty`, `type` or `guided` values
        are refused with 422, as unknown values elsewhere in this file are. `guided` is a yes or
        no answer: `yes`, `true`, `on` or `1` keeps only labs with written steps; `no`, `false`,
        `off` or `0` keeps the rest; a `guided` that is empty or left out keeps both.
        """
        try:
            return student_view.search_labs(q=q, difficulty=difficulty, type=type, guided=guided)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.get("/api/sessions")
    def list_sessions() -> List[Dict[str, Any]]:
        return [describe(session) for session in store.current_sessions()]

    @app.post("/api/sessions", status_code=201)
    def start_session(new: NewSession) -> Dict[str, Any]:
        require("scenarios", new.lab_id, "lab")
        if new.mode == GUIDED and not catalog["scenarios"][new.lab_id].get("walkthrough_steps"):
            raise LabError("This lab has no written steps yet. Take it as a challenge.")
        activity.note()
        session = runner.start(new.lab_id, new.mode)
        student_view.use_item("lab", new.lab_id)
        return describe(session)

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
            activity.note()
            store.update_session(session_id, **fields)
        return describe(find_session(session_id))

    @app.post("/api/sessions/{session_id}/check", status_code=202)
    async def check_work(session_id: str) -> Dict[str, Any]:
        """Start to ask the devices whether the lab is solved. `check` in the session then follows it."""
        session = await asyncio.to_thread(find_session, session_id)
        activity.note()
        work_checks.start(session)
        return await asyncio.to_thread(lambda: describe(find_session(session_id)))

    @app.get("/api/sessions/{session_id}/questions")
    def read_lab_questions(session_id: str) -> Dict[str, Any]:
        """The questions this lab asks, without the right answers or the explanations.

        An unknown session is refused with 404. A lab with no questions.md is refused with 409,
        because it has nothing to ask; its Check my work is `/api/sessions/{id}/check` instead.
        """
        session = find_session(session_id)
        if not catalog["scenarios"][session["lab_id"]].get("questions"):
            raise HTTPException(409, "This lab has no questions to answer.")
        return student_view.lab_questions(session)

    @app.post("/api/sessions/{session_id}/questions")
    def answer_lab_questions(session_id: str, given: LabQuestionAnswers) -> Dict[str, Any]:
        """Grade the answers to the lab's questions. Only a right answer comes back explained.

        An unknown session is refused with 404 and a lab without questions with 409. Answers that do
        not fit the questions are refused with 422. A wrong answer is told so, and is not told the
        right one. When every answer is right the lab is saved as solved, the way a checks.json lab
        is saved when its check passes.
        """
        session = find_session(session_id)
        if not catalog["scenarios"][session["lab_id"]].get("questions"):
            raise HTTPException(409, "This lab has no questions to answer.")
        try:
            result = student_view.answer_lab_questions(session, given.answers)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        activity.note()
        return result

    @app.post("/api/sessions/{session_id}/finish")
    async def finish_session(session_id: str, finish: Finish) -> Dict[str, Any]:
        await asyncio.to_thread(find_session, session_id)
        activity.note()
        await work_checks.stop(session_id)
        await asyncio.to_thread(runner.remove, session_id, notes=finish.notes, completed=finish.completed)
        await consoles.close_session(session_id)
        return await asyncio.to_thread(lambda: describe(find_session(session_id)))

    @app.post("/api/sessions/{session_id}/reset", status_code=202)
    async def reset_session(session_id: str, reset: Reset) -> Dict[str, Any]:
        """Start the whole lab over, or with `device`, only that one."""
        await asyncio.to_thread(find_session, session_id)
        activity.note()
        await work_checks.stop(session_id)
        if reset.device:
            await asyncio.to_thread(runner.reset_device, session_id, reset.device)
            await consoles.close_device(session_id, reset.device)
        else:
            await asyncio.to_thread(runner.reset, session_id)
            await consoles.close_session(session_id)
        return await asyncio.to_thread(lambda: describe(find_session(session_id)))

    @app.post("/api/sessions/{session_id}/checkpoints", status_code=201)
    async def save_checkpoint(session_id: str, new: NewCheckpoint) -> Dict[str, Any]:
        """Keep the settings that a device has now. The answer comes once they are read."""
        session = await asyncio.to_thread(find_session, session_id)
        activity.note()
        await checkpoints.save(session, new.device, new.name)
        return await asyncio.to_thread(lambda: describe(find_session(session_id)))

    @app.post("/api/sessions/{session_id}/checkpoints/{checkpoint_id}/put-back", status_code=202)
    async def put_back(session_id: str, checkpoint_id: str) -> Dict[str, Any]:
        """Put one device back to a checkpoint. The other devices keep running."""
        await asyncio.to_thread(find_session, session_id)
        activity.note()
        await work_checks.stop(session_id)
        try:
            device = await asyncio.to_thread(checkpoints.put_back, session_id, checkpoint_id)
        except KeyError as exc:
            raise HTTPException(404, "This checkpoint does not exist.") from exc
        await consoles.close_device(session_id, device)
        return await asyncio.to_thread(lambda: describe(find_session(session_id)))

    @app.post("/api/sessions/{session_id}/discard", status_code=204)
    async def discard_session(session_id: str) -> None:
        await asyncio.to_thread(find_session, session_id)
        activity.note()
        await work_checks.stop(session_id)
        await asyncio.to_thread(runner.discard, session_id)
        await consoles.close_session(session_id)

    def find_console(session_id: str, device: str, kind: str = "telnet") -> Address:
        """Return where a device's text console, or with "vnc" its screen, can be reached."""
        session = store.session(session_id)
        if session["status"] != READY:
            raise LabError("This lab is not running.")
        if device not in session["nodes"]:
            raise LabError(f"This lab has no device called {device}.")
        if runner.resetting(session_id) == device:
            raise LabError(f"{device} is being set up.")
        server = servers.get(session["server_id"])
        node = request_json("GET", server.url, f"/v2/projects/{session['project_id']}/nodes/{session['nodes'][device]}")
        if node.get("console_type") != kind:
            found, wanted = node.get("console_type"), "a screen" if kind == "vnc" else "a text console"
            raise LabError(f"{device} has a {found} console, not {wanted}.")
        return resolve_console_host(node, server.url), int(node["console"])

    work_checks = WorkChecks(
        catalog,
        runner,
        store,
        consoles,
        settings.get("host_type") or "alpine",
        lambda session_id, device: asyncio.to_thread(find_console, session_id, device),
    )
    checkpoints = Checkpoints(catalog, runner, store, work_checks)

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
        await _share_console(socket, console, activity)

    @app.websocket("/api/sessions/{session_id}/screens/{device}")
    async def open_screen(socket: WebSocket, session_id: str, device: str) -> None:
        """Pass a device's VNC screen through to the browser, which draws it with noVNC."""
        await socket.accept()
        try:
            host, port = await asyncio.to_thread(find_console, session_id, device, "vnc")
            reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), CONNECT_TIMEOUT)
        except Exception as exc:
            # The reason travels with the close, because everything else is read as screen data.
            await socket.close(4000, _explain_console_error(device, exc)[:120])
            return
        screens.add(socket)
        try:
            await relay_screen(socket, reader, writer, activity.note)
        finally:
            screens.discard(socket)

    @app.get(HEALTH_PATH, include_in_schema=False)
    def report_health() -> Dict[str, str]:
        """Say that the site and its database work. GNS3 is left out, because a restart would not repair it."""
        store.current_sessions()
        return {"status": "ok"}

    @app.get("/api/status")
    def read_status() -> Dict[str, Any]:
        """Describe this site for its pages, for monitoring, and for whoever updates it.

        `backups` is null without a backup folder. `last_active` is null until somebody has done
        something in a lab since the site started.
        """
        return {
            "instance": instance,
            "build": build,
            "backups": backups.status() if backups else None,
            "activity": {
                "labs_building": sum(session["status"] == BUILDING for session in store.current_sessions()),
                "open_consoles": consoles.open_windows() + len(screens),
                "last_active": activity.last and activity.last.isoformat(timespec="seconds"),
            },
        }

    @app.get("/api/{path:path}", include_in_schema=False)
    def unknown_api_path(path: str) -> None:
        raise HTTPException(404, f"There is nothing at /api/{path}.")

    app.mount("/", Pages(pages_dir))
    return app


def _explain_console_error(device: str, error: Exception) -> str:
    if isinstance(error, (OSError, asyncio.TimeoutError)) and not hasattr(error, "response"):
        return f"Could not reach the console of {device}. It may still be starting."
    if isinstance(error, KeyError):
        return "This lab session does not exist, or its server is no longer in the settings."
    return explain_request_error(error)


async def _share_console(socket: WebSocket, console: DeviceConsole, activity: Activity) -> None:
    window = console.open_window()

    async def show_output() -> None:
        while (text := await window.get()) is not None:
            await socket.send_bytes(text)
        await socket.close()

    async def read_input() -> None:
        while True:
            message = await socket.receive_json()
            activity.note()
            if isinstance(message.get("type"), str):
                await console.type(message["type"])
            elif isinstance(message.get("run"), list):
                # Beside this loop, which has to go on reading what the learner types.
                both.start_soon(console.run, [str(command) for command in message["run"]])

    async def until_either_side_closes(share: Callable[[], Awaitable[None]]) -> None:
        # Both errors only mean that the browser is gone.
        with suppress(WebSocketDisconnect, RuntimeError):
            await share()
        both.cancel_scope.cancel()

    try:
        async with anyio.create_task_group() as both:
            both.start_soon(until_either_side_closes, show_output)
            both.start_soon(until_either_side_closes, read_input)
    finally:
        console.close_window(window)
