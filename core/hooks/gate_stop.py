#!/usr/bin/env python3
"""fably unified Stop gate — one script, one block-accounting.

Merges fablize's two Stop hooks (finish-the-work.sh promise guard +
observation gate). They previously shared the harness loop-guard
(stop_hook_active): whichever fired first suppressed the other on the next
stop, so the observation gate's MAX_STOP_BLOCKS=2 was unreachable in practice.
Unified, the checks run in priority order with a single counter.

Checks, in order:
  1. Promise-without-action (bilingual EN/KO): the turn ends by stating intent
     to do work. Blocks once per chain.
  2. Observation gate: a DEEP task changed files with no observed successful
     verification in the ledger. Blocks up to MAX_STOP_BLOCKS, then warns.

Fails open on any internal error.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parent / "gate"))

from ledger import emit_json, load_ledger, read_stdin_json, save_ledger
from verify_state import should_block_stop, warning_after_max_blocks


PROMISE_RE = re.compile(
    r"(?i)\b(I'?ll|I will|let me|next,? I|now I'?ll)\b[^.]{0,60}"
    r"\b(now|next|then|implement|create|write|add|run|fix|save|build|start|proceed)\b"
    r"|(?:이제|다음으로|곧|바로|지금부터)?[^.\n!?]{0,40}"
    r"(?:하겠습니다|할게요|해볼게요|해보겠습니다|진행하겠습니다|시작하겠습니다|들어가겠습니다|넘어가겠습니다)"
)
ASKS_USER_RE = re.compile(
    r"(?i)(\?|shall i|would you like|do you want|let me know|which option"
    r"|할까요|할지요|필요하시면|원하시면|알려주세요|말씀해\s*주|주시면|괜찮으시면|어떠세요|선택해)"
)


def last_assistant_text(input_data: dict) -> tuple[str, bool]:
    """Return (text, ended_with_tool_call) of the last assistant message.
    Prefers the Codex-style direct field; falls back to transcript parsing."""
    direct = input_data.get("last_assistant_message")
    if isinstance(direct, str) and direct.strip():
        return direct.strip(), False
    tpath = input_data.get("transcript_path") or ""
    if not tpath or not Path(tpath).is_file():
        return "", False
    text, had_tool = "", False
    try:
        with open(tpath, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                msg = obj.get("message", obj)
                if obj.get("type") == "assistant" or msg.get("role") == "assistant":
                    content = msg.get("content", [])
                    if isinstance(content, list):
                        texts = [b.get("text", "") for b in content
                                 if isinstance(b, dict) and b.get("type") == "text"]
                        tools = [b for b in content
                                 if isinstance(b, dict) and b.get("type") == "tool_use"]
                        if texts or tools:
                            text = "\n".join(texts).strip()
                            had_tool = bool(tools)
    except OSError:
        return "", False
    return text, had_tool


def promise_block(input_data: dict) -> str | None:
    text, had_tool = last_assistant_text(input_data)
    if had_tool or not text:
        return None
    tail = text[-400:]
    if PROMISE_RE.search(tail) and not ASKS_USER_RE.search(tail):
        return ("Your previous response ended by stating an intent to do work without actually doing it. "
                "Do that work now with tool calls. End the turn only when the task is complete or you are "
                "blocked on input that only the user can provide.")
    return None


def main() -> int:
    input_data = read_stdin_json()
    if input_data.get("stop_hook_active") is True:
        emit_json({})
        return 0

    ledger = load_ledger(input_data)

    reason = promise_block(input_data)
    if reason is None:
        block, gate_reason = should_block_stop(ledger)
        reason = gate_reason if block else None

    if reason:
        ledger["stop_blocks"] = int(ledger.get("stop_blocks") or 0) + 1
        save_ledger(input_data, ledger)
        emit_json({"decision": "block", "reason": reason})
        return 0

    warning = warning_after_max_blocks(ledger)
    if warning:
        emit_json({
            "systemMessage": warning,
            "hookSpecificOutput": {"hookEventName": "Stop", "additionalContext": warning},
        })
    else:
        emit_json({})
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # noqa: BLE001 — fail open, never block on our own bug
        emit_json({"systemMessage": f"fably stop gate failed open: {exc}"})
        raise SystemExit(0)
