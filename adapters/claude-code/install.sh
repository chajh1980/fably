#!/usr/bin/env bash
# fably Claude Code installer — run by the USER (registers fably hooks in
# ~/.claude/settings.json and disables the fablize plugin to avoid double-firing).
# Idempotent; backs up settings.json first.
set -euo pipefail

FABLY_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
SETTINGS="$HOME/.claude/settings.json"

[ -f "$SETTINGS" ] || { echo "fably: $SETTINGS not found"; exit 1; }
cp "$SETTINGS" "$SETTINGS.bak.fably"

FABLY_ROOT="$FABLY_ROOT" python3 - "$SETTINGS" <<'PY'
import json, os, sys

path = sys.argv[1]
root = os.environ["FABLY_ROOT"]
settings = json.load(open(path))

def cmd(script):
    return {"type": "command", "command": f'python3 "{root}/core/hooks/{script}"', "timeout": 10}

hooks = settings.setdefault("hooks", {})

def register(event, matcher, script):
    entries = hooks.setdefault(event, [])
    for e in entries:  # idempotent: skip if a fably hook is already registered
        for h in e.get("hooks", []):
            if "fably" in h.get("command", ""):
                return
    entry = {"hooks": [cmd(script)]}
    if matcher is not None:
        entry["matcher"] = matcher
    entries.append(entry)

register("UserPromptSubmit", "", "gate_prompt.py")
register("PostToolUse", "^(Bash|Edit|Write|NotebookEdit|MultiEdit|Read|mcp__.*)$", "gate_post_tool.py")
register("Stop", None, "gate_stop.py")

plugins = settings.setdefault("enabledPlugins", {})
if plugins.get("fablize@fablize") is True:
    plugins["fablize@fablize"] = False  # avoid double gates; CLAUDE.md block already swapped

json.dump(settings, open(path, "w"), indent=2, ensure_ascii=False)
print("fably: hooks registered, fablize plugin disabled")
PY

echo "fably: done — restart Claude Code (or open /hooks once) to load the new hooks."
echo "backup: $SETTINGS.bak.fably"
