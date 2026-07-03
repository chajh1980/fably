#!/usr/bin/env python3
"""fably core test suite — gate v2, unified stop hook, goals v2 executing gate."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core" / "gate"))
sys.path.insert(0, str(ROOT / "core" / "hooks"))

from classify_task import classify_prompt  # noqa: E402
from parse_tool_result import (  # noqa: E402
    detect_failure,
    is_verification_command,
    verification_record,
)
from verify_state import MAX_STOP_BLOCKS, should_block_stop  # noqa: E402


class TestClassifierBilingual(unittest.TestCase):
    CASES = [
        # Korean assessment requests must not be classified as work.
        ("뭘 고쳐야할지 분석해줘", "quick"),
        ("이 코드 어떻게 생각해?", "quick"),
        ("플러그인 비교해서 알려줘", "quick"),
        # Korean action verbs missing from fablize 2.1.0.
        ("로그인 화면 만들어줘", "normal"),
        ("설정 바꿔줘", "normal"),
        ("기능 추가해줘", "normal"),
        ("버그 고쳐줘", "normal"),
        # Deep / risk signals.
        ("배포 스크립트 수정해줘", "deep"),
        ("끝까지 구현해줘", "deep"),
        # English behavior preserved.
        ("fix the failing test", "normal"),
        ("analyze the plugin and compare", "quick"),
        ("implement the plan end-to-end", "deep"),
    ]

    def test_modes(self):
        for prompt, want in self.CASES:
            got, _ = classify_prompt(prompt)
            self.assertEqual(got, want, f"{prompt!r}: got {got}, want {want}")

    def test_risk_flags(self):
        _, risks = classify_prompt("DB 마이그레이션 후 배포해줘")
        self.assertIn("database", risks)
        self.assertIn("production", risks)


class TestParseToolResult(unittest.TestCase):
    def test_write_content_is_not_a_failure(self):
        """The false positive observed live against fablize 2.1.0: writing a
        file whose CONTENT contains failure words must not register."""
        event = {
            "tool_name": "Write",
            "tool_input": {"file_path": "/x/pack.txt",
                           "content": "If tests fail, report the failure with error: output."},
            "tool_response": "File created successfully at: /x/pack.txt",
        }
        self.assertIsNone(detect_failure(event))

    def test_missing_tool_response_is_not_a_failure(self):
        event = {"tool_name": "Write",
                 "tool_input": {"file_path": "/x/a.txt", "content": "error: failed"}}
        self.assertIsNone(detect_failure(event))

    def test_real_failure_still_detected(self):
        event = {"tool_name": "Bash", "tool_input": {"command": "pytest"},
                 "tool_response": {"stdout": "1 failed, 0 passed", "exit_code": 1}}
        self.assertIsNotNone(detect_failure(event))

    def test_mcp_screenshot_counts_as_verification(self):
        event = {"tool_name": "mcp__Claude_Preview__preview_screenshot",
                 "tool_input": {}, "tool_response": "image rendered"}
        record = verification_record(event)
        self.assertIsNotNone(record)
        self.assertTrue(record["success"])

    def test_image_read_counts_as_observation(self):
        event = {"tool_name": "Read", "tool_input": {"file_path": "/tmp/shot.png"},
                 "tool_response": "(image content)"}
        record = verification_record(event)
        self.assertIsNotNone(record)
        self.assertTrue(record["success"])

    def test_plain_read_is_not_verification(self):
        event = {"tool_name": "Read", "tool_input": {"file_path": "/tmp/a.py"},
                 "tool_response": "code"}
        self.assertIsNone(verification_record(event))

    def test_goals_bookkeeping_excluded(self):
        self.assertFalse(is_verification_command(
            "python3 core/goals.py checkpoint --verify-cmd pytest"))

    def test_grounding_commands_included(self):
        self.assertTrue(is_verification_command(
            "chrome --headless --screenshot=/tmp/a.png http://localhost"))
        self.assertTrue(is_verification_command("rsvg-convert -o out.png in.svg"))
        self.assertTrue(is_verification_command("pytest -q"))


class TestVerifyState(unittest.TestCase):
    def ledger(self, **kw):
        base = {"task_mode": "deep", "changed_files_seen": True, "change_kinds": ["code"],
                "verification_results": [], "stop_blocks": 0}
        base.update(kw)
        return base

    def test_deep_changed_unverified_blocks(self):
        block, reason = should_block_stop(self.ledger())
        self.assertTrue(block)
        self.assertTrue(reason)

    def test_deep_verified_passes(self):
        block, _ = should_block_stop(self.ledger(
            verification_results=[{"command": "pytest", "success": True}]))
        self.assertFalse(block)

    def test_observation_satisfies_gate(self):
        block, _ = should_block_stop(self.ledger(
            verification_results=[{"command": "observe:mcp__x__preview_screenshot", "success": True}]))
        self.assertFalse(block)

    def test_quick_never_blocks(self):
        block, _ = should_block_stop(self.ledger(task_mode="quick"))
        self.assertFalse(block)

    def test_docs_only_passes(self):
        block, _ = should_block_stop(self.ledger(change_kinds=["docs"]))
        self.assertFalse(block)

    def test_max_blocks_respected(self):
        block, _ = should_block_stop(self.ledger(stop_blocks=MAX_STOP_BLOCKS))
        self.assertFalse(block)


class TestUnifiedStopPromise(unittest.TestCase):
    def check(self, text):
        import gate_stop
        return gate_stop.PROMISE_RE.search(text[-400:]) and not gate_stop.ASKS_USER_RE.search(text[-400:])

    def test_english_promise_detected(self):
        self.assertTrue(self.check("The analysis is done. I'll now implement the fix."))

    def test_korean_promise_detected(self):
        self.assertTrue(self.check("분석이 끝났습니다. 이제 수정을 진행하겠습니다."))
        self.assertTrue(self.check("다음으로 테스트를 작성해볼게요."))

    def test_korean_question_passes(self):
        self.assertFalse(self.check("수정을 진행할까요?"))
        self.assertFalse(self.check("원하시면 이어서 구현하겠습니다."))

    def test_completed_report_passes(self):
        self.assertFalse(self.check("모든 테스트가 통과했습니다. 작업이 완료되었습니다."))
        self.assertFalse(self.check("All tests passed and the task is complete."))


class TestGoalsExecutingGate(unittest.TestCase):
    def run_goals(self, cwd, *args):
        return subprocess.run(
            [sys.executable, str(ROOT / "core" / "goals.py"), *args],
            cwd=cwd, capture_output=True, text=True)

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.run_goals(self.dir, "create", "--brief", "t",
                       "--goal", "a::do a", "--goal", "v::verify")
        self.run_goals(self.dir, "next")

    def test_empty_evidence_refused(self):
        result = self.run_goals(self.dir, "checkpoint", "--id", "G001",
                                "--status", "complete", "--evidence", "")
        self.assertNotEqual(result.returncode, 0)

    def test_final_story_requires_and_runs_verify_cmd(self):
        self.run_goals(self.dir, "checkpoint", "--id", "G001",
                       "--status", "complete", "--evidence", "ok")
        self.run_goals(self.dir, "next")
        # Without verify-cmd: refused.
        no_cmd = self.run_goals(self.dir, "checkpoint", "--id", "G002",
                                "--status", "complete", "--evidence", "ok")
        self.assertNotEqual(no_cmd.returncode, 0)
        # Failing verify-cmd: engine runs it and refuses.
        failing = self.run_goals(self.dir, "checkpoint", "--id", "G002",
                                 "--status", "complete", "--evidence", "ok",
                                 "--verify-cmd", "exit 3")
        self.assertNotEqual(failing.returncode, 0)
        self.assertIn("stays in_progress", failing.stdout)
        # Passing verify-cmd: completes, exit code recorded.
        passing = self.run_goals(self.dir, "checkpoint", "--id", "G002",
                                 "--status", "complete", "--evidence", "ok",
                                 "--verify-cmd", "echo verified-output")
        self.assertEqual(passing.returncode, 0)
        plan = json.loads((Path(self.dir) / ".fably" / "goals.json").read_text())
        final = plan["goals"][-1]
        self.assertEqual(final["verify"]["exit_code"], 0)
        self.assertIn("verified-output", final["verify"]["output_tail"])

    def test_intermediate_story_accepts_verify_cmd(self):
        result = self.run_goals(self.dir, "checkpoint", "--id", "G001",
                                "--status", "complete", "--evidence", "ok",
                                "--verify-cmd", "true")
        self.assertEqual(result.returncode, 0)
        plan = json.loads((Path(self.dir) / ".fably" / "goals.json").read_text())
        self.assertEqual(plan["goals"][0]["verify"]["exit_code"], 0)


class TestPacksExist(unittest.TestCase):
    PACKS = ["completion", "investigation", "grounding",
             "communication", "autonomy", "reporting", "code", "direction"]

    def test_all_packs_present_and_nonempty(self):
        for name in self.PACKS:
            path = ROOT / "core" / "packs" / f"{name}.txt"
            self.assertTrue(path.is_file(), f"missing pack: {name}")
            self.assertGreater(len(path.read_text()), 400, f"pack too thin: {name}")

    def test_baseline_thinness_invariant(self):
        """The always-on block must stay thin — count rule lines (bullets)."""
        text = (ROOT / "core" / "baseline.md").read_text()
        rule_lines = [l for l in text.splitlines() if l.strip().startswith("- ")]
        self.assertLessEqual(len(rule_lines), 12,
                             "baseline.md exceeded its 12-rule-line invariant")


if __name__ == "__main__":
    unittest.main()
