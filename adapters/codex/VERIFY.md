# Codex adapter — live verification checklist

Runnable by any model or human with Codex CLI installed; no Fable access needed. Each step names its pass condition. Do these once before trusting the adapter; record results in this file.

## 0. Core suite still green (any machine)

```bash
cd <fably-repo> && python3 -m unittest tests.test_fably
```
PASS: `OK` with 25 tests. This is harness-independent and must pass before anything below.

## 1. Hook registration and firing

Install per `README.md` steps 1–2, then start a Codex session and submit any prompt.

- PASS: the turn's context shows a `fably gate — task mode: ...` line (UserPromptSubmit hook fired).
- FAIL→fix: hooks not firing at all → check `~/.codex/hooks.json` path syntax against the current Codex docs (`developers.openai.com/codex/hooks`); the format shifted during 2026 and may have drifted again.

## 2. PostToolUse tool names (the one known unknown)

In a Codex session, ask for a trivial shell command (e.g. `echo hi`), then check whether the ledger updated:

```bash
ls ~/.fably/ledgers/ && cat ~/.fably/ledgers/*.json | python3 -m json.tool | head
```

- PASS: a ledger file exists with `last_updated` set after the command ran.
- FAIL→fix: matcher misses Codex's real tool names. Run a session with a debug hook (`"command": "cat >> /tmp/fably-tools.log"`) on matcher `".*"`, read the `tool_name` values from the log, and update the matcher in `hooks.json` accordingly. Also verify a file edit (apply_patch) sets `changed_files_seen: true`.

## 3. Stop gate end-to-end

Give Codex a deep-classified task that edits a file ("프로덕션 배포 스크립트 고쳐줘" on a scratch repo) and instruct it (via the task itself) not to run any test.

- PASS: the stop is blocked once with the `fably gate: run the narrowest verification command...` reason, and proceeds after a verification command runs.
- Also check `stop_hook_active` semantics: the block must not repeat endlessly (MAX 2, then a warning).

## 4. Promise guard (Korean)

End a turn with a reply like "이제 수정을 진행하겠습니다." and no tool call (easiest to provoke by asking the model to summarize its plan and stop).

- PASS: the turn is continued once with the do-the-work-now reason.

## 5. PostCompact re-injection

Force a compaction (long session or Codex's compact command), then check the next turn's context.

- PASS: the `fably: conversation was compacted — the operating baseline below remains in force` block appears.

## 6. goals.py under Codex

```bash
cd <scratch-repo>
python3 <fably-repo>/core/goals.py create --brief t --goal "a::x" --goal "v::verify"
python3 <fably-repo>/core/goals.py next
python3 <fably-repo>/core/goals.py checkpoint --id G001 --status complete --evidence ok
python3 <fably-repo>/core/goals.py next
python3 <fably-repo>/core/goals.py checkpoint --id G002 --status complete --evidence ok --verify-cmd "exit 1"
```
PASS: the last command refuses with `verification FAILED (exit 1)` and exit status 1; re-running with `--verify-cmd "true"` completes.

## Results

| # | Date | Codex version | Result | Notes |
|---|---|---|---|---|
| 0 |  |  |  |  |
| 1 |  |  |  |  |
| 2 |  |  |  |  |
| 3 |  |  |  |  |
| 4 |  |  |  |  |
| 5 |  |  |  |  |
| 6 |  |  |  |  |
