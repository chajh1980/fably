#!/usr/bin/env python3
"""fably goal engine — multi-story loop with an EXECUTING verification gate.

fablize 2.1.0 lineage (MIT). Key revision: the engine no longer trusts a
reported verification. `--verify-cmd` is executed by the engine itself
(subprocess), and the checkpoint completes only if the command exits 0. The
observed exit code and output tail become the evidence — a claim cannot pass
the gate, only a run can. `--verify-cmd` is also accepted (and executed) on
any intermediate story, supporting verify-per-change instead of verify-once-
at-the-end.

Usage:
  goals.py create --brief "..." --goal "title::objective" [--goal ...]
  goals.py next
  goals.py checkpoint --id G001 --status complete|failed|blocked --evidence "..."
                      [--verify-cmd "<command to run>"] [--verify-note "<context>"]
                      # --verify-cmd is REQUIRED (and executed) on the final story
  goals.py status
State directory: ./.fably/ (run from the repo root)
"""
import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

DIR = Path(".fably")
GOALS = DIR / "goals.json"
LEDGER = DIR / "ledger.jsonl"
VERIFY_TIMEOUT = 600


def now():
    return datetime.now(timezone.utc).isoformat()


def log(event, **kw):
    DIR.mkdir(exist_ok=True)
    with open(LEDGER, "a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": now(), "event": event, **kw}, ensure_ascii=False) + "\n")


def load():
    if not GOALS.exists():
        sys.exit("fably: no plan — run `create` from the repo root first.")
    return json.loads(GOALS.read_text(encoding="utf-8"))


def save(plan):
    DIR.mkdir(exist_ok=True)
    GOALS.write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")


def run_verify(cmd):
    """Execute the verification command and return an observed record."""
    try:
        proc = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=VERIFY_TIMEOUT)
        tail = ((proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")).strip()[-400:]
        return {"cmd": cmd, "exit_code": proc.returncode, "output_tail": tail, "ran_at": now()}
    except subprocess.TimeoutExpired:
        return {"cmd": cmd, "exit_code": -1, "output_tail": f"timeout after {VERIFY_TIMEOUT}s", "ran_at": now()}


def cmd_create(a):
    if GOALS.exists() and not a.force:
        sys.exit("fably: a plan already exists. Check it with `status`, or replace it with --force.")
    goals = []
    for i, g in enumerate(a.goal, 1):
        if "::" not in g:
            sys.exit(f"fably: --goal format is 'title::objective' — invalid: {g}")
        title, obj = g.split("::", 1)
        goals.append({"id": f"G{i:03d}", "title": title.strip(), "objective": obj.strip(),
                      "status": "pending", "evidence": None, "verify": None})
    if not goals:
        sys.exit("fably: at least one --goal is required.")
    save({"brief": a.brief, "created": now(), "goals": goals})
    log("plan_created", brief=a.brief, count=len(goals))
    print(f"fably: plan created — {len(goals)} stories")
    for g in goals:
        print(f"  {g['id']} {g['title']}: {g['objective']}")


def cmd_next(a):
    plan = load()
    active = [g for g in plan["goals"] if g["status"] == "in_progress"]
    if active:
        g = active[0]
    else:
        pending = [g for g in plan["goals"] if g["status"] == "pending"]
        if not pending:
            print("fably: all stories complete ✓"); return
        g = pending[0]
        g["status"] = "in_progress"
        save(plan); log("story_started", id=g["id"], title=g["title"])
    is_final = g["id"] == plan["goals"][-1]["id"]
    print(f"=== fably handoff — {g['id']} {g['title']}")
    print(f"Objective: {g['objective']}")
    print("Rule: work this story only. Produce evidence as you go.")
    if is_final:
        print("★ Final story — completion requires --verify-cmd; the engine RUNS it and gates on exit 0.")
    print(f"On completion: goals.py checkpoint --id {g['id']} --status complete --evidence \"<evidence>\""
          + (" --verify-cmd \"<command>\"" if is_final else " [--verify-cmd \"<command>\"]"))


def cmd_checkpoint(a):
    plan = load()
    g = next((x for x in plan["goals"] if x["id"] == a.id), None)
    if not g:
        sys.exit(f"fably: {a.id} not found.")
    if g["status"] != "in_progress":
        sys.exit(f"fably: {a.id} is not active ({g['status']}) — activate it with `next` first.")
    verify = None
    if a.status == "complete":
        if not (a.evidence and a.evidence.strip()):
            sys.exit("fably: a complete checkpoint requires non-empty --evidence.")
        is_final = g["id"] == plan["goals"][-1]["id"]
        if is_final and not (a.verify_cmd and a.verify_cmd.strip()):
            sys.exit("fably: the final story cannot complete without --verify-cmd — the engine runs it (verification gate).")
        if a.verify_cmd and a.verify_cmd.strip():
            verify = run_verify(a.verify_cmd.strip())
            if a.verify_note:
                verify["note"] = a.verify_note
            log("verify_ran", id=g["id"], **verify)
            if verify["exit_code"] != 0:
                print(f"fably: verification FAILED (exit {verify['exit_code']}) — {a.id} stays in_progress.")
                print(f"  cmd: {verify['cmd']}")
                print(f"  output tail: {verify['output_tail']}")
                sys.exit(1)
    g["status"] = a.status
    g["evidence"] = a.evidence
    g["verify"] = verify
    save(plan)
    log("checkpoint", id=g["id"], status=a.status, evidence=a.evidence, verify=verify)
    if verify:
        print(f"fably: verification passed (exit 0) — {verify['cmd']}")
    print(f"fably: {g['id']} → {a.status}")
    remaining = [x for x in plan["goals"] if x["status"] in ("pending", "in_progress")]
    print("fably: all stories complete ✓" if not remaining else f"fably: {len(remaining)} stories left — continue with `next`.")


def cmd_status(a):
    plan = load()
    done = sum(1 for g in plan["goals"] if g["status"] == "complete")
    print(f"fably: {done}/{len(plan['goals'])} complete — {plan['brief']}")
    mark = {"complete": "✓", "in_progress": "▶", "pending": "·", "failed": "✗", "blocked": "■"}
    for g in plan["goals"]:
        verified = " [verified]" if g.get("verify") and g["verify"].get("exit_code") == 0 else ""
        print(f"  {mark.get(g['status'],'?')} {g['id']} [{g['status']}]{verified} {g['title']}")


def main():
    p = argparse.ArgumentParser(prog="goals.py")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("create"); c.add_argument("--brief", required=True)
    c.add_argument("--goal", action="append", default=[]); c.add_argument("--force", action="store_true")
    sub.add_parser("next")
    k = sub.add_parser("checkpoint"); k.add_argument("--id", required=True)
    k.add_argument("--status", required=True, choices=["complete", "failed", "blocked"])
    k.add_argument("--evidence", default=""); k.add_argument("--verify-cmd", dest="verify_cmd", default="")
    k.add_argument("--verify-note", dest="verify_note", default="")
    sub.add_parser("status")
    a = p.parse_args()
    {"create": cmd_create, "next": cmd_next, "checkpoint": cmd_checkpoint, "status": cmd_status}[a.cmd](a)


if __name__ == "__main__":
    main()
