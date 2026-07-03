#!/usr/bin/env python3
"""fably PostCompact hook (Codex only) — re-inject the baseline after compaction.

Compaction is where resident instructions dilute: the always-on block lives in
AGENTS.md (re-read per session, not per compaction), and on a non-Claude model
the instruction layer decays fastest in long sessions. Codex's PostCompact
event is the one place to counter this, so re-emit the thin baseline as
additional context right after the conversation is compacted. Fails open.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

BASELINE = Path(__file__).resolve().parent.parent.parent / "core" / "baseline.md"


def main() -> int:
    sys.stdin.read()  # consume hook input; content unused
    if not BASELINE.is_file():
        print(json.dumps({}))
        return 0
    text = BASELINE.read_text(encoding="utf-8").replace(
        "__FABLY_ROOT__", str(BASELINE.parent.parent)
    )
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PostCompact",
            "additionalContext": (
                "fably: conversation was compacted — the operating baseline below "
                "remains in force for the rest of the session.\n\n" + text
            ),
        }
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:  # noqa: BLE001 — fail open
        print(json.dumps({}))
        raise SystemExit(0)
