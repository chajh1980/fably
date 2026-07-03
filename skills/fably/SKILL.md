---
name: fably
description: Run the model closer to Fable 5 — the full 5-layer operating spec (completion, communication, autonomy, reporting, code) as routed packs, with a deterministic enforcement floor. Use when starting a multi-step task (2+ sequential stories), long autonomous work, debugging or root-cause investigation, building render/executable artifacts (HTML, SVG, games, charts), or when the user says "fably", "see it through", "verify as you go", "split into goals".
---

# fably — run the model at its own ceiling

> Principle: a harness cannot raise a model's ceiling; it raises the FLOOR — the frequency of disciplined behavior. fably carries the Fable 5 operating spec transcribed from the inside (not reverse-engineered from behavior), routed thinly so instructions do not become context noise, and backed by deterministic hooks that survive instruction dilution.

## Always (baseline — keep resident, keep thin)

Read `${CLAUDE_PLUGIN_ROOT}/core/baseline.md` and apply it. Its hard invariant: at most 12 rule lines; every detail lives in a routed pack, loaded only on signal.

## Routing (smallest matching discipline only)

- **2+ sequential stories** → run the goal loop. State persists in `./.fably/` (resume with `status`):
  ```bash
  python3 ${CLAUDE_PLUGIN_ROOT}/core/goals.py create --brief "<summary>" \
    --goal "title::verifiable objective" --goal "title::..."   # last goal = verification story
  python3 ${CLAUDE_PLUGIN_ROOT}/core/goals.py next
  python3 ${CLAUDE_PLUGIN_ROOT}/core/goals.py checkpoint --id G001 --status complete --evidence "..." [--verify-cmd "<cmd>"]
  ```
  The engine EXECUTES `--verify-cmd` itself and refuses completion unless it exits 0 — a claim cannot pass the gate, only a run can. The final story requires it; intermediate stories accept it (verify per change).
- **Debugging / unknown cause** → `${CLAUDE_PLUGIN_ROOT}/core/packs/investigation.txt`
- **Review, or a change with reach beyond the edited lines** → `${CLAUDE_PLUGIN_ROOT}/core/packs/direction.txt` (directed propagation — walk the routes a stronger model walks spontaneously)
- **Render/executable artifact** → `${CLAUDE_PLUGIN_ROOT}/core/packs/grounding.txt`
- **Long autonomous work** → `${CLAUDE_PLUGIN_ROOT}/core/packs/autonomy.txt`
- **Substantial user-facing report** → `${CLAUDE_PLUGIN_ROOT}/core/packs/communication.txt` + `reporting.txt`
- **Code edits** → `core/packs/code.txt` (also auto-injected by the PostToolUse hook on the first code edit)

## At the capability ceiling (escalate honestly)

Stuck on the same problem 2+ times, or the task needs out-of-spec discovery: that is capability, not procedure. In order — (1) recommend the user raise reasoning effort (`/effort xhigh` on Claude Code; `model_reasoning_effort` on Codex); (2) if the blocker is a bounded slice, delegate just that slice to a background agent at maximum effort and resume with its result; (3) hand off to a stronger model with the evidence package; (4) report the limit and name where a human must step in. Never fake progress at a wall.

## Install

Claude Code plugin: hooks register automatically. Always-on block: append `core/baseline.md` (with `__FABLY_ROOT__` replaced by the plugin root) to project or global CLAUDE.md. Codex: see `adapters/codex/`.
