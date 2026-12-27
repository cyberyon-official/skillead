#!/usr/bin/env python3
"""Reads and marks the loop's state.md; exit 2 = refused, reason on stderr.

Exit 1 = usage or unreadable state, never a refusal.
  state.py tick <state.md>            phase times, budget marks, then the loop mode
  state.py model <state.md> <serving model id>
                                      checks the session's model, then checks
                                      and lists the models declared per role
  state.py fresh                      skill files changed since the last read
  state.py count <state.md> [<report-dir>…]
                                      phase times, progress counter, then
                                      the agent times of each report dir
  state.py merged <findings.md> <n> <report-dir>
                                      registers the lot's unpaid findings;
                                      prints "audit due" from 10 merges
                                      since the last "audited" line
"""
import os
import re
import sys
from datetime import timedelta
from itertools import combinations
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _lib as L  # noqa: E402

USAGE = "usage: state.py tick|model|fresh|count|merged …"
TURTLE = "\U0001F422"
# The agent is the subagent_type, plugin-scoped or not (`skillead:loop-builder`); STATE.md
SLOT = re.compile(r"^(?:slot [0-9]+|queued): (?P<issue>#\S+) (?:!\S+ \S+ )?(?P<phase>.+?) "
                  r"(?:[a-z0-9-]+:)?(?P<agent>loop-[a-z-]+) since (?P<since>\S+)(?: until (?P<until>\S+))?"
                  rf" — (?P<report>.+?)(?: {TURTLE} .*)?$")
RUN = re.compile(r"^- (?P<role>.+?), (?P<phase>.+): (?P<since>\S+) → (?P<until>.+)$")  # a line of times.md
PAIRING = ("Pairing: the Navigator's turns, plus the Builder's turns after a dispute, already in the agent time. "
           "An estimate, neither a minimum nor a maximum: the Builder's test runs in its normal turns are not counted, "
           "its turns after a dispute include normal coding, and the test writing saved elsewhere is not deducted.")
FLOOR = (5, 2)  # the oldest Claude model version the loop runs on
TIERS = ("sonnet", "opus", "fable")  # ranked, lowest first
MODELS = ("haiku", *TIERS)  # what a project may declare for a role


def budget(agent: str) -> int:
    """Budget column (minutes) of the § Agents table of SKILL.md; 0 when none."""
    for line in L.lines(L.SKILL_DIR / "SKILL.md"):
        fields = re.split(r" *\| *", line)
        if len(fields) > 5 and L.bare_agent(fields[2].strip("`")) == L.bare_agent(agent):
            m = re.match(r"\s*([0-9]+)", fields[5])
            return int(m.group(1)) if m else 0
    return 0


def record(state_lines):
    """Copies the start and end of each phase in `state_lines` to its lot's times.md."""
    for line in state_lines:
        m = SLOT.match(line)
        if not m or m["issue"].startswith("#closing") or not Path(m["report"]).is_dir():
            continue
        times = Path(m["report"]) / "times.md"
        heading = f"# Agent times of issue {m['issue']}: start → end of each phase, UTC, pauses included"
        entries = L.lines(times) if times.exists() else [heading]
        role = m["agent"][len("loop-"):].replace("-", " ").capitalize()
        run = f"- {role}, {m['phase']}: {m['since']} → "
        at = next((i for i, entry in enumerate(entries) if entry.startswith(run)), len(entries))
        entries[at:at + 1] = [run + (m["until"] or "not recorded")]
        L.write_text(times, "".join(entry + "\n" for entry in entries))


def run_duration(run):
    """A run's duration; None when a time is missing or wrong."""
    try:
        duration = L.parse_iso(run["until"]) - L.parse_iso(run["since"])
    except L.Fail:
        return None
    return duration if duration >= timedelta() else None


def summed(durations, missing=False):
    known = [duration for duration in durations if duration is not None]
    shown = [str(sum(known, timedelta()))] if known else []
    if missing or len(known) < len(durations):
        shown.append("incomplete")
    return ", ".join(shown) or "none"


def show_times(report_dir):
    """Prints a lot's agent time, total, per role and in pairing, then its tests that did not run."""
    times = Path(report_dir) / "times.md"
    runs = [m for m in map(RUN.match, L.lines(times)) if m] if times.is_file() else []
    measured, pairing = {}, []  # role → durations; durations of the pairing turns
    for run in runs:
        duration = run_duration(run)
        measured.setdefault(run["role"], []).append(duration)
        if run["role"] == "Navigator" or run["role"] == "Builder" and run["phase"].endswith("-disputed"):
            pairing.append(duration)
    starts_at_contract = bool(runs) and (runs[0]["role"], runs[0]["phase"]) == ("Builder", "contract")
    every = [duration for durations in measured.values() for duration in durations]
    known = [duration for duration in every if duration is not None]
    total = str(sum(known, timedelta())) if known else "incomplete"
    partial = "" if starts_at_contract and len(known) == len(every) else " (partial)"
    print(f"{Path(report_dir).name}: agent time {total}{partial}, pauses included")
    for role, durations in measured.items():
        print(f"- {role}: {summed(durations)}")
    if not starts_at_contract:
        print("- Earlier phases: incomplete")
    print(f"- Pairing, estimate: {summed(pairing, missing=not starts_at_contract)}")
    tests = Path(report_dir) / "tests.md"
    for line in L.section(L.read_text(tests), "Not run") if tests.is_file() else []:
        if line.strip():
            print(f"- Not run during the lot: {line.strip().removeprefix('- ')}")


def tick(state):
    now = L.now()
    state_lines = L.lines(state)
    record(state_lines)
    out, marks = [], []
    for line in state_lines:
        m = SLOT.match(line)
        if m and not m["until"] and TURTLE not in line:
            limit = budget(m["agent"])
            spent = int((now - L.parse_iso(m["since"])).total_seconds() // 60)
            if limit > 0 and spent > limit:
                line = f"{line} {TURTLE} {spent}/{limit} min"
                marks.append((m["report"], line))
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
        if any(re.match(r"(slot [0-9]+: |queued: |held: contract )#", l) for l in out):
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
        return  # no tier is enforced on Copilot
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


def roles():
    """Checks and lists the model the profile declares for each role."""
    on_copilot = os.environ.get("COPILOT_AGENT_SESSION_ID")
    try:
        declared = L.load_profile().get("models", {})
    except L.Fail:
        if on_copilot:
            return
        raise
    if declared == {}:
        return
    if on_copilot:
        print("The models this project declares per role are not applied on Copilot CLI: "
              "set your own with `/subagents`.")
        return
    agents = "\n".join(L.section(L.read_text(L.SKILL_DIR / "SKILL.md"), "Agents"))
    rows = re.findall(r"^\| ([^|(]+?)(?: \([^|]*\))? \| `skillead:([^`]+)` \| ([a-z]+) · ", agents, re.M)
    defaults = {role: tier for role, _, tier in rows}
    if isinstance(declared, dict):
        faults = [f"unknown role {role!r}" for role in declared if role not in defaults]
        faults += [f"unknown model {name!r} for {role!r}" for role, name in declared.items() if name not in MODELS]
        faults += [f"{one} and {other} are one agent: declare one model for both"
                   for (one, agent, _), (other, same, _) in combinations(rows, 2)
                   if agent == same and one in declared and other in declared and declared[one] != declared[other]]
    else:
        faults = [f"{declared!r} is not an object of role to model"]
    if faults:
        raise L.Refuse(f"`models` in the project's profile (`.claude/{L.PROFILE_NAME}`, or `LOOP_PROFILE`): "
                       f"{', '.join(faults)}; correct or remove the entry. "
                       f"Roles: {', '.join(defaults)}. Models: {', '.join(MODELS)}. "
                       "The Orchestrator is the session itself: set its model with `/model` or the `model` setting.")
    for role, name in declared.items():
        print(f"{role}: declared {name}, default {defaults[role]}")
    if os.environ.get("CLAUDE_CODE_SUBAGENT_MODEL_FORCE", "").lower() in ("1", "true", "yes", "on"):
        print("The declaration has no effect: CLAUDE_CODE_SUBAGENT_MODEL_FORCE runs every subagent on one model. "
              "Unset it to apply the declaration.")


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


def count(state, *report_dirs):
    text = L.read_text(state)
    record(text.splitlines())
    m = re.search(r"^planned: ([0-9]+) \(\+([0-9]+)\)$", text, re.M)
    if not m:
        raise L.Fail(f"count: no 'planned: N (+k)' line in {state}")
    finished = sum(1 for l in text.splitlines() if l.startswith("done: "))
    print(f"Counter: {finished} / {m.group(1)} lots (+{m.group(2)} added)")
    for report_dir in report_dirs:
        show_times(report_dir)
    if report_dirs:
        print(PAIRING)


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
        roles()
    elif mode == "fresh" and not args:
        fresh()
    elif mode == "count" and args:
        count(*args)
    elif mode == "merged" and len(args) == 3:
        merged(*args)
    else:
        raise L.Fail(USAGE)


if __name__ == "__main__":
    L.run(main)
