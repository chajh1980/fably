# fably — Codex CLI adapter (Phase 3)

Codex's hook contract mirrors Claude Code's (stdin JSON with `prompt` / `tool_name` / `tool_input` / `tool_response` / `transcript_path` / `stop_hook_active`; `{"decision":"block"}`; `hookSpecificOutput.additionalContext`), so the core gate scripts run unchanged. This adapter maps the harness-specific edges.

## Install

1. **Always-on block** — append `core/baseline.md` to `~/.codex/AGENTS.md` (or the project `AGENTS.md`), replacing `__FABLY_ROOT__` with this repo's absolute path.
2. **Hooks** — copy `hooks.json` here into `~/.codex/hooks.json` (or merge into the `[hooks]` section of `~/.codex/config.toml`), fixing absolute paths.
3. **Skill trigger** — copy `prompts/fably.md` to `~/.codex/prompts/fably.md`; invoke with `/fably`.
4. **Reasoning effort** — set `model_reasoning_effort = "high"` in `~/.codex/config.toml` (the capability-extraction default; escalate to `xhigh` per SKILL.md §ceiling).

## Codex-specific mappings (to verify live before relying on them — see VERIFY.md)

| Claude Code | Codex | Handled by |
|---|---|---|
| `Edit`/`Write` file edits | `apply_patch` | `parse_tool_result.py` `MUTATING_BASH_RE` catches `apply_patch`; PostToolUse matcher below includes it |
| `Bash` tool name | `shell` (docs show `Bash` in examples — **verify live**) | matcher includes both |
| CLAUDE.md | AGENTS.md | install step 1 |
| Context dilution in long sessions | `PostCompact` hook re-injects `baseline.md` | `postcompact_reinject.py` (this adapter) |
| AskUserQuestion onboarding | none — run install steps manually | this README |

## GPT-adaptation notes

- Packs are already written in imperative rule form (not "Fable does X" narration) so they land as instructions on a non-Claude model.
- Start hook-heavy and instruction-light: the deterministic floor (stop gate, executing verification gate) is model-agnostic; instruction-layer effect on GPT is unproven until measured (see `measure/`, Phase 4).
- `PostCompact` re-injection is the main dilution counter and exists only on Codex — wire it first.
