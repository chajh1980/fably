# /fably — run the model at its own ceiling (Codex custom prompt)

Apply the fably operating mode for this task. Read `__FABLY_ROOT__/core/baseline.md` and follow it; route to the detailed packs only on matching signal (smallest matching discipline only):

- 2+ sequential stories → run the goal loop with `python3 __FABLY_ROOT__/core/goals.py` (create → next → checkpoint with evidence → the engine EXECUTES `--verify-cmd` and refuses completion unless it exits 0). State persists in `./.fably/`; resume with `status`.
- Debugging / unknown cause / review → read and follow `__FABLY_ROOT__/core/packs/investigation.txt`.
- Render/executable artifact (HTML, SVG, game, UI, chart) → read and follow `__FABLY_ROOT__/core/packs/grounding.txt`.
- Long autonomous work → `__FABLY_ROOT__/core/packs/autonomy.txt`.
- Substantial user-facing report → `__FABLY_ROOT__/core/packs/communication.txt` and `reporting.txt`.
- Code edits → `__FABLY_ROOT__/core/packs/code.txt`.

At a capability wall (stuck 2+ times, or discovery you are not producing): recommend raising `model_reasoning_effort`, delegate the bounded stuck slice to a subagent at maximum effort, or report the limit honestly. Never fake progress.
