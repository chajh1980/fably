#!/usr/bin/env python3
"""fably observation gate — PostToolUse.

Records observed evidence after each tool call: file changes (and kind),
verification runs and rendered-artifact observations (MCP browser/preview
tools, image Reads), and tool failures. Two context injections:
  - code-discipline pack pointer, once per turn, on the first code-file edit
    (a prompt-time router cannot know code will be touched; this hook can).
  - silent-recovery guard: a repeating failure class must be disclosed.
Fails open.
"""

from __future__ import annotations

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parent / "gate"))

from ledger import add_unique, emit_json, read_stdin_json, update_ledger
from parse_tool_result import (
    changed_kinds,
    command_from_input,
    detect_failure,
    repeated_failure,
    verification_record,
)

CODE_PACK = _HERE.parent / "packs" / "code.txt"


def main() -> int:
    input_data = read_stdin_json()
    kinds = changed_kinds(input_data)
    failure = detect_failure(input_data)
    verification = verification_record(input_data)
    command = command_from_input(input_data)

    first_code_edit = {"value": False}

    def apply(ledger):
        if kinds:
            ledger["changed_files_seen"] = True
            if "code" in kinds and not ledger.get("code_pack_injected"):
                ledger["code_pack_injected"] = True
                first_code_edit["value"] = True
            add_unique(ledger, "change_kinds", kinds)
        if verification:
            ledger["verification_results"].append(verification)
            if command:
                ledger["verification_commands"].append(verification["command"])
        if failure:
            ledger["failures"].append(failure)

    ledger = update_ledger(input_data, apply)

    contexts: list[str] = []
    if first_code_edit["value"] and CODE_PACK.is_file():
        contexts.append(
            f"fably: first code edit this turn — apply the code discipline in {CODE_PACK} "
            "(match surrounding style; comments only for constraints code cannot show; "
            "no out-of-scope refactors; verify per change)."
        )

    repeat = repeated_failure(ledger.get("failures", [])) if failure else None
    if repeat:
        _sig, count = repeat
        contexts.append(
            f"fably: the same class of failure has repeated {count} times. "
            "Stop retrying silently — report it briefly (what failed / recovery "
            "already tried / next path)."
        )
    elif failure:
        contexts.append(
            "fably gate observed a tool failure. Do not report completion until it is "
            "fixed, isolated as a known baseline, or explicitly documented."
        )

    if contexts:
        emit_json(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PostToolUse",
                    "additionalContext": "\n".join(contexts),
                }
            }
        )
    else:
        emit_json({})
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # noqa: BLE001 — fail open
        emit_json({"systemMessage": f"fably gate post-tool hook failed open: {exc}"})
        raise SystemExit(0)
