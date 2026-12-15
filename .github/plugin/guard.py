#!/usr/bin/env python3
"""Runs the issue-creation guard on Copilot CLI calls (ADR 0003).

  guard.py [powershell]    `powershell`: the command text is PowerShell, not Bash
"""
import json
import re
import subprocess
import sys
from pathlib import Path

GUARD = Path(__file__).resolve().parents[2] / "skills" / "issue" / "hooks" / "guard_issue_create.py"


def as_bash(command: str) -> str:
    """Rewrites the PowerShell forms the Bash parser misreads."""
    command = re.sub(r"@(['\"])[ \t]*\r?\n.*?\r?\n\1@", "''", command, flags=re.S)
    command = re.sub(r"`\r?\n", " ", command)
    command = re.sub(r"\$(\w+)\s*=\s*(?=['\"])", r"\1=", command)
    return re.sub(r"\$[\w:]+\s*=\s*", "", command)


def main() -> None:
    call = json.load(sys.stdin.buffer)
    if call["tool_name"].endswith("create_issue"):
        # The guard recognises an MCP tool by this prefix.
        call["tool_name"] = "mcp__" + call["tool_name"]
    elif sys.argv[1:] == ["powershell"]:
        call["tool_input"]["command"] = as_bash(call["tool_input"]["command"])
    verdict = subprocess.run([sys.executable, "-B", str(GUARD)], input=json.dumps(call).encode(), capture_output=True)
    if verdict.returncode == 2:
        # Copilot drops the reason of a bare exit 2.
        print(json.dumps({"permissionDecision": "deny",
                          "permissionDecisionReason": verdict.stderr.decode("utf-8", "replace").strip()}))


if __name__ == "__main__":
    main()
