#!/usr/bin/env python3
"""Parse tool inputs/outputs into compact ledger facts (fably observation gate).

fablize 2.1.0 lineage (MIT), revised:
  - detect_failure scans ONLY the tool_response — never the tool_input. The
    original fell back to scanning the whole hook input, so Writing a file
    whose CONTENT contained words like "failure" registered as a tool failure
    (observed live against fablize 2.1.0 on 2026-07-03).
  - Verification recognition widened to the channels the grounding pack
    actually recommends: headless/screenshot commands, SVG rasterizers, and
    MCP browser/preview observation tools; Read of an image file counts as
    observing a rendered artifact.
  - goals.py bookkeeping calls are excluded from verification commands.
  - "done" removed from SUCCESS_RE (matched incidental output).
"""

from __future__ import annotations

import re
from typing import Any

from ledger import classify_path_kind, redact


VERIFY_RE = re.compile(
    r"(?i)\b("
    r"pytest|unittest|go\s+test|cargo\s+test|npm\s+test|pnpm\s+test|yarn\s+test|bun\s+test|"
    r"mvn\s+test|gradle\s+test|rspec|vitest|jest|playwright|cypress|"
    r"make\s+test|go\s+vet|"
    r"lint|eslint|ruff|flake8|mypy|pyright|tsc|typecheck|"
    r"build|check|validate|verify|json\.tool|py_compile|curl|"
    r"headless|--screenshot|screencap|rsvg-convert|resvg|render_check"
    r")\b"
)
BOOKKEEPING_RE = re.compile(r"(?i)goals\.py|\.fably/|\.fablize/")
FAILURE_RE = re.compile(
    r"(?i)(command not found|no such file or directory|traceback|syntaxerror|failed|failure|"
    r"\berror:|\b[1-9][0-9]*\s+errors?\b|exit code [1-9]|exited with code [1-9]|"
    r"tests? failed|build failed|lint failed)"
)
SUCCESS_RE = re.compile(r"(?i)\b(passed|success|succeeded|0 failed|build completed|valid)\b")
MUTATING_BASH_RE = re.compile(
    r"(?i)\b(apply_patch|python\s+.*\s+-m\s+compileall|chmod|mkdir|mv|cp|rm|touch|"
    r"npm\s+run\s+build|pnpm\s+build|yarn\s+build)\b"
)
# Observation tools: MCP browser/preview tools and screenshot readers. Seeing
# the rendered artifact is the verification modality the grounding pack asks
# for, so it must land in the ledger like a test run would.
OBSERVE_TOOL_RE = re.compile(
    r"(?i)(screenshot|snapshot|preview_|browser|read_page|get_page_text|console|render|"
    r"get_screenshot|computer)"
)
IMAGE_EXT_RE = re.compile(r"(?i)\.(png|jpe?g|gif|webp|bmp)$")
FILE_TOOLS = {"Edit", "Write", "NotebookEdit", "MultiEdit"}


def response_text(value: Any, limit: int = 4000) -> str:
    parts: list[str] = []

    def walk(item: Any) -> None:
        if len(" ".join(parts)) > limit:
            return
        if isinstance(item, str):
            parts.append(item)
        elif isinstance(item, dict):
            for key in ("stdout", "stderr", "output", "message", "text", "content", "error", "summary"):
                if key in item:
                    walk(item[key])
            if not parts:
                for child in item.values():
                    walk(child)
        elif isinstance(item, list):
            for child in item[:20]:
                walk(child)

    walk(value)
    return redact(" ".join(parts), limit)


def command_from_input(input_data: dict[str, Any]) -> str:
    tool_input = input_data.get("tool_input")
    if isinstance(tool_input, dict):
        return str(tool_input.get("command") or tool_input.get("description") or "")
    if isinstance(tool_input, str):
        return tool_input
    return ""


def exit_success(input_data: dict[str, Any], text: str) -> bool | None:
    candidates = [input_data, input_data.get("tool_response")]
    for candidate in candidates:
        if isinstance(candidate, dict):
            for key in ("success", "ok"):
                if isinstance(candidate.get(key), bool):
                    return bool(candidate[key])
            for key in ("exit_code", "exitCode", "returncode", "status"):
                value = candidate.get(key)
                if isinstance(value, int):
                    return value == 0
                if isinstance(value, str) and value.isdigit():
                    return int(value) == 0
    if FAILURE_RE.search(text):
        return False
    if SUCCESS_RE.search(text):
        return True
    return None


def is_verification_command(command: str) -> bool:
    if BOOKKEEPING_RE.search(command or ""):
        return False
    return bool(VERIFY_RE.search(command or ""))


def detect_failure(input_data: dict[str, Any]) -> dict[str, Any] | None:
    # tool_response ONLY: the tool_input of a Write/Edit is user-authored file
    # content, and matching failure words inside it produced false positives.
    tool_response = input_data.get("tool_response")
    if tool_response is None:
        return None
    text = response_text(tool_response)
    success = exit_success(input_data, text)
    if success is False or (success is None and FAILURE_RE.search(text)):
        return {"kind": "tool-result", "summary": redact(text or command_from_input(input_data), 240)}
    return None


def changed_paths(input_data: dict[str, Any]) -> list[str]:
    tool_name = str(input_data.get("tool_name") or "")
    tool_input = input_data.get("tool_input")
    paths: list[str] = []
    if isinstance(tool_input, dict):
        file_path = tool_input.get("file_path")
        if file_path:
            paths.append(str(file_path))
    if tool_name in FILE_TOOLS:
        return paths or ["edit"]
    return paths


def changed_kinds(input_data: dict[str, Any]) -> list[str]:
    paths = changed_paths(input_data)
    if paths:
        return sorted({classify_path_kind(path.strip()) for path in paths})
    tool_name = str(input_data.get("tool_name") or "")
    command = command_from_input(input_data)
    if tool_name in {"Bash", "shell"} and MUTATING_BASH_RE.search(command):
        return ["other"]
    return []


def observation_record(input_data: dict[str, Any]) -> dict[str, Any] | None:
    """A rendered-artifact observation: an MCP browser/preview tool call, or a
    Read of an image file (screenshot review). Recorded as verification so the
    Stop gate does not punish a turn that grounded itself through the browser
    instead of a test command."""
    tool_name = str(input_data.get("tool_name") or "")
    tool_input = input_data.get("tool_input")
    file_path = str(tool_input.get("file_path") or "") if isinstance(tool_input, dict) else ""

    is_mcp_observation = tool_name.startswith("mcp__") and OBSERVE_TOOL_RE.search(tool_name)
    is_image_read = tool_name == "Read" and IMAGE_EXT_RE.search(file_path)
    if not (is_mcp_observation or is_image_read):
        return None

    text = response_text(input_data.get("tool_response"), 1000)
    failed = bool(FAILURE_RE.search(text))
    return {
        "command": redact(f"observe:{tool_name}" + (f" {file_path}" if file_path else ""), 220),
        "success": not failed,
        "summary": redact(text, 220),
    }


def verification_record(input_data: dict[str, Any]) -> dict[str, Any] | None:
    observed = observation_record(input_data)
    if observed:
        return observed
    command = command_from_input(input_data)
    if not command or not is_verification_command(command):
        return None
    text = response_text(input_data.get("tool_response", input_data), 1000)
    success = exit_success(input_data, text)
    return {
        "command": redact(command, 220),
        "success": bool(success) if success is not None else None,
        "summary": redact(text, 220),
    }


def _failure_signature(summary: str) -> str:
    """Normalize a failure summary into a stable class key: paths and numbers
    vary between occurrences of the same failure, so collapse them."""
    s = (summary or "").lower()
    s = re.sub(r"[/\\][^\s]+", " path ", s)
    s = re.sub(r"\d+", "#", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s[:80]


def repeated_failure(failures: list[dict[str, Any]], threshold: int = 2) -> tuple[str, int] | None:
    """If the most recent failure's class occurred `threshold`+ times, return
    (signature, count). Drives the silent-recovery guard."""
    if not failures:
        return None
    sig = _failure_signature(failures[-1].get("summary", ""))
    if not sig:
        return None
    count = sum(1 for f in failures if _failure_signature(f.get("summary", "")) == sig)
    return (sig, count) if count >= threshold else None
