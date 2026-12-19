"""Simple, Spreadsheet-Style Error Analysis Dashboard for Agent-Builder.

Zero external dependencies (Python 3.10+ standard library only).
Run:
    python dashboard/app.py
Open:
    http://127.0.0.1:8000
"""

from __future__ import annotations

import ast
import json
import os
import sys
import threading
import uuid
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

REPO_ROOT = Path(__file__).resolve().parent.parent
PARSE_DIR = REPO_ROOT / "examples" / "parse"
GENERATED_DIR = REPO_ROOT / "generated_agents"
DASHBOARD_DIR = Path(__file__).resolve().parent
STATIC_DIR = DASHBOARD_DIR / "static"
DATA_DIR = DASHBOARD_DIR / "data"
TRACKER_FILE = DATA_DIR / "tracker.json"

DEFAULT_COLUMNS = [
    {"id": "research_major", "label": "Research Major"},
    {"id": "domain_architect", "label": "Domain Architect"},
    {"id": "ai_language_engineer", "label": "AI Language Eng"},
    {"id": "ai_engineer", "label": "AI Engineer"},
    {"id": "coding_agent", "label": "Coding Agent"},
    {"id": "qa_agent", "label": "QA Agent"},
    {"id": "qc_spec_reviewer", "label": "QC Spec Review"},
    {"id": "qc_gatekeeper", "label": "QC Gatekeeper"},
    {"id": "team_coordinator", "label": "Coordinator / Timeout"},
]

DEFAULT_COMPONENT_TAGS = [
    "Idea Prompt",
    "Model / Fallback",
    "Agent_Builder/core.py",
    "Agent_Builder/experts.py",
    "Agent_Builder/tools.py",
    "Agent_Builder/llm.py",
    "Timeout / Iterations",
    "HITL Gate",
    "Output Schema",
]

_STORE_LOCK = threading.Lock()


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def default_tracker_data() -> dict[str, Any]:
    now = utc_now_iso()
    return {
        "version": 2,
        "updated_at": now,
        "columns": [dict(c) for c in DEFAULT_COLUMNS],
        "component_tags": list(DEFAULT_COMPONENT_TAGS),
        "runs": [
            {
                "id": "run-1",
                "run_number": 1,
                "name": "Run 1",
                "created_at": now,
                "updated_at": now,
                "components_fixed": [],
                "fix_notes": "",
                "result_summary": "",
                "rows": {},
            }
        ],
    }


def _save_tracker_unlocked(data: dict[str, Any]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    data["updated_at"] = utc_now_iso()
    tmp_path = TRACKER_FILE.with_suffix(".json.tmp")
    payload = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    tmp_path.write_text(payload, encoding="utf-8")
    os.replace(tmp_path, TRACKER_FILE)


def load_tracker() -> dict[str, Any]:
    with _STORE_LOCK:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if not TRACKER_FILE.exists():
            data = default_tracker_data()
            _save_tracker_unlocked(data)
            return data
        try:
            raw = json.loads(TRACKER_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            raw = default_tracker_data()
        # Upgrade or initialize if schema is v1 or malformed
        if not isinstance(raw, dict) or raw.get("version") != 2 or not isinstance(raw.get("runs"), list):
            raw = default_tracker_data()
            _save_tracker_unlocked(raw)
        raw.setdefault("columns", [dict(c) for c in DEFAULT_COLUMNS])
        raw.setdefault("component_tags", list(DEFAULT_COMPONENT_TAGS))
        if not raw["runs"]:
            raw["runs"] = default_tracker_data()["runs"]
        return raw


def save_tracker(data: dict[str, Any]) -> None:
    with _STORE_LOCK:
        _save_tracker_unlocked(data)


def infer_category(persona_id: str) -> str:
    lower = persona_id.lower()
    if "cv_" in lower or lower.startswith("cv") or "phd_cv" in lower:
        return "CV Analyzer"
    if "job_hunting" in lower:
        return "Job Hunting"
    if "game_dev" in lower:
        return "Game Dev"
    return "Other"


def parse_script_metadata(py_path: Path) -> dict[str, Any]:
    persona_id = py_path.stem
    title = persona_id.replace("_", " ").title()
    models: dict[str, str] = {}

    try:
        source = py_path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(py_path))
    except (OSError, SyntaxError):
        return {
            "id": persona_id,
            "title": title,
            "category": infer_category(persona_id),
            "script_path": str(py_path.relative_to(REPO_ROOT)).replace("\\", "/"),
            "models": models,
        }

    doc = ast.get_docstring(tree)
    if doc:
        first_line = doc.strip().splitlines()[0].strip()
        if first_line:
            title = first_line

    str_consts: dict[str, str] = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                    str_consts[target.id] = node.value.value

    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and (
                    target.id.endswith("AGENT_MODELS") or target.id.endswith("CLAUDE_MODELS")
                ):
                    if isinstance(node.value, ast.Dict):
                        parsed_models: dict[str, str] = {}
                        for k_node, v_node in zip(node.value.keys, node.value.values):
                            if isinstance(k_node, ast.Constant) and isinstance(k_node.value, str):
                                if isinstance(v_node, ast.Constant) and isinstance(v_node.value, str):
                                    parsed_models[k_node.value] = v_node.value
                                elif isinstance(v_node, ast.Name) and v_node.id in str_consts:
                                    parsed_models[k_node.value] = str_consts[v_node.id]
                        if parsed_models:
                            models = parsed_models

    return {
        "id": persona_id,
        "title": title,
        "category": infer_category(persona_id),
        "script_path": str(py_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "models": models,
    }


def scan_live_artifacts(persona_id: str) -> dict[str, Any]:
    out_dir = GENERATED_DIR / persona_id
    artifacts_file = out_dir / "run_artifacts.json"
    info: dict[str, Any] = {
        "has_artifacts_file": artifacts_file.exists(),
        "artifact_keys": [],
        "generated_py_count": 0,
        "detected_cells": {},
        "last_modified": None,
    }

    if out_dir.exists():
        info["generated_py_count"] = sum(
            1 for p in out_dir.rglob("*.py") if "__pycache__" not in p.parts
        )

    if not artifacts_file.exists():
        return info

    try:
        mtime = datetime.fromtimestamp(artifacts_file.stat().st_mtime, tz=timezone.utc).astimezone()
        info["last_modified"] = mtime.isoformat(timespec="seconds")
        data = json.loads(artifacts_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        info["detected_cells"]["team_coordinator"] = f"JSON parse error: {exc}"
        return info

    artifacts = data.get("artifacts", {})
    if isinstance(artifacts, dict):
        info["artifact_keys"] = sorted(artifacts.keys())

        def _as_dict(val: Any) -> dict[str, Any]:
            if isinstance(val, dict):
                return val
            if isinstance(val, str):
                try:
                    parsed = json.loads(val)
                    return parsed if isinstance(parsed, dict) else {}
                except Exception:
                    return {}
            return {}

        # Linear-pipeline QC & coding checks
        spec_audit = _as_dict(artifacts.get("qc_spec_audit"))
        if spec_audit:
            verdict = str(spec_audit.get("verdict", "")).upper()
            gaps = spec_audit.get("gaps") or []
            if verdict == "FAIL" or gaps:
                first_gap = ""
                if isinstance(gaps, list) and gaps:
                    g0 = gaps[0]
                    first_gap = (
                        f": {g0.get('id', '')} {g0.get('issue') or g0.get('description') or ''}"
                        if isinstance(g0, dict)
                        else f": {g0}"
                    )
                info["detected_cells"]["qc_spec_reviewer"] = (
                    f"{verdict or 'GAPS'} ({len(gaps)} gap(s)){first_gap}"[:140]
                )

        gate_audit = _as_dict(artifacts.get("qc_gatekeeper_audit"))
        if gate_audit and gate_audit.get("passed") is False:
            failed_flags = [
                k for k in ("dynamic_agent_creation_blocked", "has_environment_boundary",
                            "gate1_post_research_agents_approved", "gate2_pre_coding_loops_approved")
                if gate_audit.get(k) is False
            ]
            info["detected_cells"]["qc_gatekeeper"] = (
                f"Gatekeeper FAIL ({', '.join(failed_flags) or 'see audit'})"[:140]
            )

        stages_executed = data.get("stages_executed") or []
        if isinstance(stages_executed, list) and "coding_agent" in stages_executed and info["generated_py_count"] == 0:
            info["detected_cells"]["coding_agent"] = "coding_agent ran but 0 .py files generated"

    last_mem = data.get("last_memory", [])
    if isinstance(last_mem, list):
        for mem in last_mem:
            if not isinstance(mem, dict):
                continue
            status = str(mem.get("status", "")).lower()
            content = mem.get("content", "")
            content_str = json.dumps(content, ensure_ascii=False) if isinstance(content, (dict, list)) else str(content)
            lower = content_str.lower()

            if status in ("timeout", "max_iterations") or (
                mem.get("type") == "status" and ("timeout ceiling" in lower or "max_iterations" in lower)
            ):
                info["detected_cells"]["team_coordinator"] = str(content)[:140]

            if isinstance(content, dict):
                inner = content.get("result", {})
                if isinstance(inner, dict):
                    agent = inner.get("agent")
                    res_text = str(inner.get("result", ""))
                    res_lower = res_text.lower()
                    inner_status = str(inner.get("status", "")).lower()
                    if agent and (
                        "max_iterations" in res_lower
                        or "timeout ceiling" in res_lower
                        or inner_status in ("timeout", "max_iterations")
                        or inner.get("success") is False
                    ):
                        info["detected_cells"][str(agent)] = res_text[:140]

    return info


def scan_personas() -> list[dict[str, Any]]:
    scripts = sorted(PARSE_DIR.glob("*.py")) if PARSE_DIR.exists() else []
    result: list[dict[str, Any]] = []
    for py_path in scripts:
        if py_path.name.startswith("__"):
            continue
        meta = parse_script_metadata(py_path)
        meta["live"] = scan_live_artifacts(meta["id"])
        result.append(meta)
    return result


def build_state() -> dict[str, Any]:
    tracker = load_tracker()
    personas = scan_personas()
    return {
        "tracker_file": str(TRACKER_FILE),
        "updated_at": tracker.get("updated_at"),
        "columns": tracker.get("columns", [dict(c) for c in DEFAULT_COLUMNS]),
        "component_tags": tracker.get("component_tags", list(DEFAULT_COMPONENT_TAGS)),
        "runs": tracker.get("runs", []),
        "personas": personas,
    }


def create_new_run(name: str | None = None) -> dict[str, Any]:
    tracker = load_tracker()
    runs = tracker.setdefault("runs", [])
    next_num = max((int(r.get("run_number", 0)) for r in runs), default=0) + 1
    now = utc_now_iso()
    run = {
        "id": f"run-{uuid.uuid4().hex[:8]}",
        "run_number": next_num,
        "name": (name or "").strip() or f"Run {next_num}",
        "created_at": now,
        "updated_at": now,
        "components_fixed": [],
        "fix_notes": "",
        "result_summary": "",
        "rows": {},
    }
    runs.append(run)
    save_tracker(tracker)
    return run


def update_run_meta(run_id: str, payload: dict[str, Any]) -> dict[str, Any] | None:
    tracker = load_tracker()
    for run in tracker.get("runs", []):
        if run.get("id") != run_id:
            continue
        if "name" in payload and str(payload["name"]).strip():
            run["name"] = str(payload["name"]).strip()
        if "fix_notes" in payload:
            run["fix_notes"] = str(payload["fix_notes"])
        if "result_summary" in payload:
            run["result_summary"] = str(payload["result_summary"])
        if "components_fixed" in payload and isinstance(payload["components_fixed"], list):
            clean = []
            for t in payload["components_fixed"]:
                s = str(t).strip()
                if s and s not in clean:
                    clean.append(s)
            run["components_fixed"] = clean
            gtags = tracker.setdefault("component_tags", list(DEFAULT_COMPONENT_TAGS))
            for s in clean:
                if s not in gtags:
                    gtags.append(s)
        run["updated_at"] = utc_now_iso()
        save_tracker(tracker)
        return run
    return None


def update_cell(run_id: str, persona_id: str, payload: dict[str, Any]) -> dict[str, Any] | None:
    tracker = load_tracker()
    for run in tracker.get("runs", []):
        if run.get("id") != run_id:
            continue
        rows = run.setdefault("rows", {})
        row = rows.setdefault(persona_id, {"checked": False, "cells": {}})
        cells = row.setdefault("cells", {})
        if "checked" in payload:
            row["checked"] = bool(payload["checked"])
        if "col_id" in payload:
            col_id = str(payload["col_id"])
            val = str(payload.get("value", "")).strip()
            if val:
                cells[col_id] = val
            else:
                cells.pop(col_id, None)
        run["updated_at"] = utc_now_iso()
        save_tracker(tracker)
        return row
    return None


def autofill_run_from_disk(run_id: str) -> dict[str, Any] | None:
    tracker = load_tracker()
    personas = scan_personas()
    filled_count = 0
    for run in tracker.get("runs", []):
        if run.get("id") != run_id:
            continue
        rows = run.setdefault("rows", {})
        for p in personas:
            detected = p["live"].get("detected_cells", {})
            if not detected:
                continue
            row = rows.setdefault(p["id"], {"checked": False, "cells": {}})
            cells = row.setdefault("cells", {})
            for col_id, msg in detected.items():
                if not cells.get(col_id):
                    cells[col_id] = msg
                    filled_count += 1
        run["updated_at"] = utc_now_iso()
        save_tracker(tracker)
        return {"run": run, "filled_count": filled_count}
    return None


def delete_run(run_id: str) -> bool:
    tracker = load_tracker()
    runs = tracker.get("runs", [])
    if len(runs) <= 1:
        return False
    new_runs = [r for r in runs if r.get("id") != run_id]
    if len(new_runs) == len(runs):
        return False
    tracker["runs"] = new_runs
    save_tracker(tracker)
    return True


def add_column(label: str) -> list[dict[str, str]]:
    clean = label.strip()
    tracker = load_tracker()
    cols = tracker.setdefault("columns", [dict(c) for c in DEFAULT_COLUMNS])
    col_id = clean.lower().replace(" ", "_").replace("/", "_")
    if clean and not any(c["id"] == col_id for c in cols):
        cols.append({"id": col_id, "label": clean})
        save_tracker(tracker)
    return cols


def delete_column(col_id: str) -> list[dict[str, str]]:
    tracker = load_tracker()
    cols = tracker.setdefault("columns", [dict(c) for c in DEFAULT_COLUMNS])
    if len(cols) > 1:
        cols = [c for c in cols if c["id"] != col_id]
        tracker["columns"] = cols
        save_tracker(tracker)
    return cols


def add_tag(tag: str) -> list[str]:
    clean = tag.strip()
    tracker = load_tracker()
    tags = tracker.setdefault("component_tags", list(DEFAULT_COMPONENT_TAGS))
    if clean and clean not in tags:
        tags.append(clean)
        save_tracker(tracker)
    return tags


def delete_tag(tag: str) -> list[str]:
    tracker = load_tracker()
    tags = tracker.setdefault("component_tags", list(DEFAULT_COMPONENT_TAGS))
    if tag in tags:
        tags = [t for t in tags if t != tag]
        tracker["component_tags"] = tags
        save_tracker(tracker)
    return tags


class DashboardHandler(BaseHTTPRequestHandler):
    server_version = "AgentBuilderErrorSheet/2.0"

    def log_message(self, format: str, *args: Any) -> None:
        sys.stderr.write(f"[dashboard] {self.address_string()} - {format % args}\n")

    def _send_json(self, status: int, data: Any) -> None:
        body = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, path: Path, content_type: str) -> None:
        if not path.exists() or not path.is_file():
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
            return
        body = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0:
            return {}
        try:
            data = json.loads(self.rfile.read(length).decode("utf-8"))
            return data if isinstance(data, dict) else {}
        except json.JSONDecodeError:
            return {}

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            self._send_file(STATIC_DIR / "index.html", "text/html; charset=utf-8")
            return
        if path == "/static/styles.css":
            self._send_file(STATIC_DIR / "styles.css", "text/css; charset=utf-8")
            return
        if path == "/static/app.js":
            self._send_file(STATIC_DIR / "app.js", "application/javascript; charset=utf-8")
            return
        if path == "/api/state":
            self._send_json(HTTPStatus.OK, build_state())
            return
        if path == "/api/tracker-json":
            self._send_json(HTTPStatus.OK, load_tracker())
            return
        self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown route: {path}"})

    def do_POST(self) -> None:
        parts = [unquote(p) for p in urlparse(self.path).path.strip("/").split("/") if p]
        payload = self._read_json_body()

        if parts == ["api", "runs"]:
            run = create_new_run(payload.get("name"))
            self._send_json(HTTPStatus.CREATED, {"run": run})
            return

        if len(parts) == 4 and parts[0] == "api" and parts[1] == "runs" and parts[3] == "autofill":
            res = autofill_run_from_disk(parts[2])
            if res is None:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Run not found"})
                return
            self._send_json(HTTPStatus.OK, res)
            return

        if parts == ["api", "columns"]:
            label = str(payload.get("label", "")).strip()
            if not label:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Column label required"})
                return
            self._send_json(HTTPStatus.OK, {"columns": add_column(label)})
            return

        if parts == ["api", "tags"]:
            tag = str(payload.get("tag", "")).strip()
            if not tag:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Tag required"})
                return
            self._send_json(HTTPStatus.OK, {"component_tags": add_tag(tag)})
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Unknown route"})

    def do_PUT(self) -> None:
        parts = [unquote(p) for p in urlparse(self.path).path.strip("/").split("/") if p]
        payload = self._read_json_body()

        # PUT /api/runs/<run_id>
        if len(parts) == 3 and parts[0] == "api" and parts[1] == "runs":
            run = update_run_meta(parts[2], payload)
            if run is None:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Run not found"})
                return
            self._send_json(HTTPStatus.OK, {"run": run})
            return

        # PUT /api/runs/<run_id>/cells/<persona_id>
        if len(parts) == 5 and parts[0] == "api" and parts[1] == "runs" and parts[3] == "cells":
            row = update_cell(parts[2], parts[4], payload)
            if row is None:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Run not found"})
                return
            self._send_json(HTTPStatus.OK, {"row": row})
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Unknown route"})

    def do_DELETE(self) -> None:
        parts = [unquote(p) for p in urlparse(self.path).path.strip("/").split("/") if p]

        if len(parts) == 3 and parts[0] == "api" and parts[1] == "runs":
            ok = delete_run(parts[2])
            if not ok:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Cannot delete last remaining run"})
                return
            self._send_json(HTTPStatus.OK, {"deleted": True})
            return

        if len(parts) == 3 and parts[0] == "api" and parts[1] == "columns":
            self._send_json(HTTPStatus.OK, {"columns": delete_column(parts[2])})
            return

        if len(parts) == 3 and parts[0] == "api" and parts[1] == "tags":
            self._send_json(HTTPStatus.OK, {"component_tags": delete_tag(parts[2])})
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Unknown route"})


def main() -> None:
    host = os.environ.get("DASHBOARD_HOST", "127.0.0.1")
    port = int(os.environ.get("DASHBOARD_PORT", "8000"))
    load_tracker()
    httpd = ThreadingHTTPServer((host, port), DashboardHandler)
    print(f"Agent-Builder Error Sheet running at http://{host}:{port}")
    print(f"Data file: {TRACKER_FILE}")
    print("Press Ctrl+C to stop.")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
