#!/usr/bin/env python3
"""Runs Claude Code's PreToolUse hooks on Copilot CLI calls (ADR 0003, ADR 0004).

  guard.py [powershell]    `powershell`: the command text is PowerShell, not Bash
"""
import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = {path.stem: path for path in ROOT.glob("skills/*/hooks/*.py")}
HERE_STRING = re.compile(r"@(['\"])[ \t]*\r?\n(.*?)\r?\n\1@", re.S)
# With one of these, a here-string may be commands.
RUNS_TEXT = re.compile(r"\b(?:bash|sh\.exe|printenv|iex|invoke-expression)\b", re.I)
# Commands that only read or print text.
READ = (r"(?:get-content|gc|cat|type|select-string|sls|findstr|get-childitem|gci|dir|ls|get-item|test-path|get-command"
        r"|write-output|write-host|echo|where-object|where|\?|select-object|select|sort-object|sort|measure-object"
        r"|measure|out-string|format-table|format-list|(?:foreach-object|%)(?=\s*\{))(?![^\s{|;])")
# PowerShell also closes a quote with a typographic one.
STRING = r"""(?:'[^'\u2018-\u201f]*'|"(?:[^"`$\u2018-\u201f]|\$(?!\())*")"""
TEST = rf"\$_[\w.]*(?:\s+-\w+\s+(?:{STRING}|\d+))?"
ARGS = rf"(?:2>\$null|{STRING}|\{{\s*{TEST}(?:\s+-(?:and|or)\s+{TEST})*\s*\}}|[^'\"`#;|&<>(){{}}\r\n\u2018-\u201f])*"
READS = rf"\s*(?:{READ}|(?:git|cd|set-location)(?=\s)){ARGS}(?:\|\s*{READ}{ARGS})*"
# A command made of such reads alone: nothing in it can run the text they name.
ONLY_READS = re.compile(rf"{READS}(?:(?:;|&&|\|\||\r?\n){READS})*[\s;]*", re.I)
# The here-string Git Bash runs: $env:X = @'…'@; … printenv X
GIT_BASH = re.compile(r"\$\{?env:(\w+)\}?\s*=\s*@(['\"])[ \t]*\r?\n(?=.*\bprintenv\s+\1\b)", re.S | re.I)
# RENDEZVOUS.md's launcher, alone: PowerShell expands nothing in it.
GIT_BASH_ONLY = re.compile(r"\$env:SH = @'\r?\n((?:(?!\n'@).)*?)\r?\n'@; "
                           r"& \"\$\(git --exec-path\)/\.\./\.\./\.\./bin/bash\.exe\" -c '\. <\(printenv SH\)'\s*", re.S)


def as_bash(command: str) -> str:
    """The Bash readings of a PowerShell command: refused as soon as one of them is."""
    command = command.replace("\0", "")
    if launcher := GIT_BASH_ONLY.fullmatch(command):
        return launcher[1]
    bodies = []
    command = HERE_STRING.sub(lambda here: bodies.append(here[2]) or "''", command)
    runs_text = RUNS_TEXT.search(command)
    command = re.sub(r"`\r?\n", " ", command).replace("\\", "/")
    command = re.sub(r"\$(\w+)\s*=\s*(?=['\"])", r"\1=", command)
    # A line break after `=` stays: PowerShell runs the next line.
    command = re.sub(r"\$(?:\{[\w:]+\}|[\w:]+)\s*=[^\S\r\n]*([\r\n]?)\s*",
                     lambda assigned: "\n" if assigned[1] else "", command)
    as_echo = re.sub(rf"(?<![\w./$-]){READ}", "echo", command, flags=re.I)
    if ONLY_READS.fullmatch(command):
        readings = [as_echo]
    else:
        # `'…' | iex` runs the text, `python (gci x)` the file: keep both the pipe and the names.
        piped = re.sub(r"\|\s*&", "| ", as_echo)
        readings = [command, re.sub(r"\|\s*(?:iex|invoke-expression)\b", "| bash", piped, flags=re.I)]
    if runs_text:
        readings += bodies
    # One heredoc each: a quote or a `$(` of one cannot hide the next.
    ends = ["E" * (len(reading) + 1) for reading in readings]  # longer than any line of the reading
    return "\n".join(f"bash <<{end}\n{reading}\n\n{end}" for end, reading in zip(ends, readings))


def registered(tool_name: str):
    """The scripts Claude Code runs before this tool, with their arguments."""
    hooks = json.loads((ROOT / ".claude-plugin" / "hooks.json").read_text(encoding="utf-8"))
    for entry in hooks["hooks"]["PreToolUse"]:
        if re.fullmatch(entry["matcher"], tool_name):
            for hook in entry["hooks"]:
                _bash, _launcher, name, *args = shlex.split(hook["command"])
                yield [str(SCRIPTS[name]), *args]


def main() -> None:
    call = json.load(sys.stdin.buffer)
    tool_input = call["tool_input"]
    command = tool_input.get("command")
    powershell = sys.argv[1:] == ["powershell"] and call["tool_name"] == "Bash"
    if call["tool_name"].endswith("create_issue"):
        # The guard recognises an MCP tool by this prefix.
        call["tool_name"] = "mcp__" + call["tool_name"]
    elif call["tool_name"] == "Agent":
        tool_input["subagent_type"] = tool_input.get("agent_type")
    elif powershell:
        tool_input["command"] = as_bash(command)
    # The loop is marked in the parent's session.
    call["session_id"] = call.get("parent_agent_id") or call["session_id"]

    answer = None
    for script in registered(call["tool_name"]):
        verdict = subprocess.run([sys.executable, "-B", *script], input=json.dumps(call).encode(), capture_output=True)
        if verdict.returncode == 2:
            # Copilot drops the reason of a bare exit 2.
            print(json.dumps({"permissionDecision": "deny",
                              "permissionDecisionReason": verdict.stderr.decode("utf-8", "replace").strip()}))
            return
        if verdict.stdout:
            answer = json.loads(verdict.stdout)
    if answer and powershell:
        form = GIT_BASH.search(command)
        if not form:
            return  # plain PowerShell cannot load a Bash env file
        updated = answer["hookSpecificOutput"]["updatedInput"]
        env_line = updated["command"].removesuffix(tool_input["command"])
        updated["command"] = command[:form.end()] + env_line + command[form.end():]
    if answer:
        print(json.dumps(answer))


if __name__ == "__main__":
    main()
