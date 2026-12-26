#!/usr/bin/env python3
"""Reads and marks the loop's state.md; exit 2 = refused, reason on stderr.

Exit 1 = usage or unreadable state, never a refusal.
  state.py tick <state.md>            budget marks, then the loop mode
  state.py model <state.md> <serving model id>
  state.py fresh                      skill files changed since the last read
  state.py count <state.md>           progress counter
  state.py merged <findings.md> <n> <report-dir>
                                      registers the lot's unpaid findings;
                                      prints "audit due" from 10 merges
                                      since the last "audited" line
"""
import os
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _lib as L  # noqa: E402

USAGE = "usage: state.py tick|model|fresh|count|merged …"
# The agent is the subagent_type, plugin-scoped or not (`skillead:loop-builder`); STATE.md
SLOT = re.compile(r"^slot [0-9]+: .* (?:[a-z0-9-]+:)?(loop-[a-z-]+) since (\S+) — (.+)$")
TURTLE = "\U0001F422"
FLOOR = (5, 2)  # the oldest Claude model version the loop runs on
TIERS = ("sonnet", "opus", "fable")  # ranked, lowest first


def budget(agent: str) -> int:
    """Budget column (minutes) of the § Agents table of SKILL.md; 0 when none."""
    for line in L.lines(L.SKILL_DIR / "SKILL.md"):
        fields = re.split(r" *\| *", line)
        if len(fields) > 5 and L.bare_agent(fields[2].strip("`")) == L.bare_agent(agent):
            m = re.match(r"\s*([0-9]+)", fields[5])
            return int(m.group(1)) if m else 0
    return 0


def tick(state):
    now = L.now()
    out, marks = [], []
    for line in L.lines(state):
        m = SLOT.match(line)
        if m and TURTLE not in line:
            agent, since, report = m.groups()
            limit = budget(agent)
            spent = int((now - L.parse_iso(since)).total_seconds() // 60)
            if limit > 0 and spent > limit:
                line = f"{line} {TURTLE} {spent}/{limit} min"
                marks.append((report, line))
        out.append(line)
    L.write_text(state, "".join(l + "\n" for l in out))
    # After the rewrite, so a failed tick never logs twice.
    for report, line in marks:
        L.append_line(Path(report) / "slowness.md", line)
    mode = next((l[len("mode: "):] for l in out if l.startswith("mode: ")), "")
    if mode.startswith("pause-until "):
        until = mode[len("pause-until "):]
        if L.parse_iso(until) > now:
            raise L.Refuse(f"paused until {until}")
    elif mode == "drain":
        if any(re.match(r"(slot [0-9]+: |held: )#", l) for l in out):
            raise L.Refuse("draining")
        raise L.Refuse("drained")


def model(state, serving):
    """Stops a Claude session below FLOOR; on Claude Code, also one below the orchestrator's tier."""
    version = re.search(r"(?<!\d)(\d{1,2})(?:[-.](\d{1,2}))?(?!\d)", serving)
    if serving.startswith("claude-") and (not version or tuple(map(int, version.groups("0"))) < FLOOR):
        floor = ".".join(map(str, FLOOR))
        L.append_line(state, f"stopped: model — serving {serving}, floor {floor}")
        raise L.Refuse(f"model — serving {serving}, floor {floor}")
    if os.environ.get("COPILOT_AGENT_SESSION_ID"):
        return  # on Copilot the user picks the model, any tier
    pinned = ""
    candidates = [L.PLUGIN_ROOT / "agents" / "loop-orchestrator.md",
                  L.claude_home() / "agents" / "loop-orchestrator.md"]
    agent = next((a for a in candidates if a.is_file()), None)
    if agent:
        for line in L.lines(agent):
            fields = line.split()
            if len(fields) >= 2 and fields[0] == "model:":
                pinned = fields[1]
                break
    if pinned not in TIERS:
        raise L.Fail(f"model: loop-orchestrator.md pins {pinned or 'nothing'}; set its `model:` to opus or sonnet")
    if set(TIERS[TIERS.index(pinned):]) & set(serving.split("-")):
        return
    L.append_line(state, f"stopped: model — serving {serving}, pinned {pinned}")
    raise L.Refuse(f"model — serving {serving}, pinned {pinned}")


def skill_files():
    for root, dirs, names in os.walk(L.SKILL_DIR):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for name in names:
            if not name.endswith(".pyc"):
                yield Path(root) / name


def fresh():
    mark = L.run_dir() / f"{L.session_id()}.read"
    if not mark.exists():  # the session loaded the skill just before its first call
        mark.parent.mkdir(parents=True, exist_ok=True)
        mark.touch()
        return
    since = mark.stat().st_mtime
    changed = sorted(str(p) for p in skill_files() if p.stat().st_mtime > since)
    if changed:
        mark.touch()
        raise L.Refuse("\n".join(changed))


def count(state):
    text = L.read_text(state)
    m = re.search(r"^planned: ([0-9]+) \(\+([0-9]+)\)$", text, re.M)
    if not m:
        raise L.Fail(f"count: no 'planned: N (+k)' line in {state}")
    finished = sum(1 for l in text.splitlines() if l.startswith("done: "))
    print(f"Counter: {finished} / {m.group(1)} lots (+{m.group(2)} added)")


def registered(reg_lines, key):
    """A closed entry: its key, then the audit's closing mark."""
    for line in reg_lines:
        if line.startswith("- [x] "):
            line = re.sub(r" — (absent @\S+|already #[0-9]+|#[0-9]+)$", "", line)
        line = re.sub(r"^- \[[ x]\] ", "", line)
        if line == key:
            return True
    return False


def merged(reg, n, report_dir):
    reg = Path(reg)
    reg.touch()
    for ship in sorted(Path(report_dir).glob("ship-*.md")):
        for finding in L.section(L.read_text(ship), "Unpaid findings"):
            if not finding.startswith("- "):
                continue
            finding = finding[2:]
            if not registered(L.lines(reg), f"#{n} {finding}"):
                L.append_line(reg, f"- [ ] #{n} {finding}")
    L.append_line(reg, f"merged #{n}")
    since = 0  # merges since the last audit; an `audited` line resets the count
    for line in L.lines(reg):
        if line.startswith("audited"):
            since = 0
        elif line.startswith("merged "):
            since += 1
    if since >= 10:
        print("audit due")


def main(argv):
    mode, args = (argv[0] if argv else ""), argv[1:]
    if mode == "tick" and len(args) == 1:
        tick(args[0])
    elif mode == "model" and len(args) == 2:
        model(*args)
    elif mode == "fresh" and not args:
        fresh()
    elif mode == "count" and len(args) == 1:
        count(args[0])
    elif mode == "merged" and len(args) == 3:
        merged(*args)
    else:
        raise L.Fail(USAGE)


if __name__ == "__main__":
    L.run(main)
