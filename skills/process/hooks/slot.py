#!/usr/bin/env python3
"""Per-slot lifecycle of the loop; exit 2 = refused, reason on stderr.

Exit 1 = usage error, never a refusal. Every value comes from the launch pack.
  slot.py disk <threshold GB> <worktrees dir> <sweep command|-> [<n in flight>…]
  slot.py clear <state.md> <worktrees dir> <s>
  slot.py env        PreToolUse Bash hook: sources <worktrees dir>/slot-<s>.env
  slot.py gate <schema signal regex> <recreate command> <gate command>
  slot.py qa-up <qa-stack.md> <log> <launch command> <port>…
  slot.py qa-probe <dependency>=<command>…
  slot.py qa-down <qa-stack.md>

Launch-pack commands are POSIX shell; they run under bash (Git Bash on
Windows, see _lib.shell_argv).
"""
import json
import os
import re
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import time
import unicodedata
from pathlib import Path, PureWindowsPath

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _lib as L  # noqa: E402

USAGE = "usage: slot.py disk|clear|env|gate|qa-up|qa-probe|qa-down …"
WINDOWS = os.name == "nt"
SLOT_PATH = re.compile(
    r"""[^\s"'=;]*-worktrees[\\/]((slot|issue)-[0-9]+|loop-[0-9]{4}-[0-9]{2}-[0-9]{2}[a-z0-9]*(-[a-z0-9]+)*)""")


# ---------------------------------------------------------------- disk

def free_gb(path) -> int:
    p = Path(path)
    while not p.exists() and p != p.parent:
        p = p.parent
    try:
        return shutil.disk_usage(p).free // 2 ** 30
    except OSError:
        return 0


def disk(threshold, worktrees, sweep, live):
    threshold = int(threshold)
    worktrees = Path(worktrees)

    def roomy():
        return free_gb(worktrees) >= threshold

    if roomy():
        return
    if sweep != "-":
        L.sh(sweep)
    if roomy():
        return
    kept = []  # worktrees git refused to remove, with its reason
    for wt in sorted(worktrees.glob("issue-*")):
        if not wt.is_dir():
            continue
        n = wt.name[len("issue-"):].split("-t", 1)[0]
        if n in live:
            continue
        gitdir = L.git("-C", str(wt), "rev-parse", "--absolute-git-dir").stdout.strip()
        index = Path(gitdir) / "index"
        if gitdir and index.exists() and time.time() - index.stat().st_mtime < 1200 * 60:
            continue
        # Without --force, git refuses a worktree holding uncommitted work.
        # A split issue's env outlives its task worktrees.
        # git's own spelling of the path: on Windows a temp dir may come as an
        # 8.3 short name (RUNNER~1) that `worktree remove` does not match.
        top = L.git("-C", str(wt), "rev-parse", "--show-toplevel").stdout.strip() or str(wt)
        # Run from the main worktree, never from the one being removed:
        # Windows refuses to delete a process's current directory.
        listing = L.git("-C", str(wt), "worktree", "list", "--porcelain").stdout.splitlines()
        main = next((l[len("worktree "):] for l in listing if l.startswith("worktree ")), str(wt))
        removed = L.git("-C", main, "worktree", "remove", top)
        if removed.returncode != 0:
            reason = (removed.stderr.strip().splitlines() or ["?"])[-1]
            kept.append(f"{wt.name} ({reason})")
        elif wt.name == f"issue-{n}":
            (worktrees / f"issue-{n}.env").unlink(missing_ok=True)
    if not roomy():
        detail = f"; kept: {', '.join(kept)}" if kept else ""
        raise L.Refuse(f"disk: {free_gb(worktrees)} GB free < {threshold} GB{detail}{largest_ignored(worktrees)}")


def largest_ignored(worktrees):
    """The end of the disk refusal; empty when folders are declared or none is found."""
    try:
        if L.load_profile().get("build_output"):
            return ""
    except L.Fail:
        return ""  # the disk refusal must stay an exit 2
    sizes = []
    for tree in worktrees.glob("slot-*"):
        if not tree.is_dir():
            continue
        listing = L.sh("git ls-files -o -i --exclude-standard --directory -z | xargs -0 du -sk --", cwd=tree,
                       stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8", errors="replace")
        for kilobytes, folder in re.findall(r"^([0-9]+)\t(.+)/$", listing.stdout, re.MULTILINE):
            sizes.append((int(kilobytes), f"{tree.name}/{folder}"))
    if not sizes:
        return ""
    kilobytes, folder = max(sizes)
    size = f"{kilobytes // 2 ** 20} GB" if kilobytes >= 2 ** 20 else f"{kilobytes // 2 ** 10} MB"
    return (f"; largest ignored folder: {folder} ({size}) — if it is build output, "
            f'declare it in "build_output" of .claude/{L.PROFILE_NAME}')


# ---------------------------------------------------------------- build output

def git_error(result) -> str:
    return "Git failed: " + (result.stderr.strip().splitlines() or ["no reason given"])[0]


def folded(path) -> str:
    """The path as a disk that ignores case compares it; `/` ends it."""
    return unicodedata.normalize("NFC", path).casefold() + "/"


def clear(state, worktrees, slot):
    """Deletes the declared build output folders of a free slot."""
    if not re.fullmatch("[0-9]+", slot):
        raise L.Fail(USAGE)
    tree = Path(worktrees, f"slot-{slot}")
    if not tree.is_dir():
        return
    declared = L.load_profile().get("build_output", [])
    if not isinstance(declared, list) or not all(isinstance(path, str) for path in declared):
        raise L.Refuse(f'"build_output" of .claude/{L.PROFILE_NAME} is not a list of folders: '
                       'write it as ["target"]')
    if not declared:
        return
    held = L.lines(state) if Path(state).is_file() else []
    if [line for line in held if line.startswith(f"slot {slot}:")] != [f"slot {slot}: free"]:
        raise L.Refuse(f"slot {slot} not cleared: a lot holds the slot, "
                       f"or {state} does not say `slot {slot}: free`")
    # Without its .git, a repository around it would answer.
    prefix = L.git("rev-parse", "--show-prefix", cwd=tree)
    if prefix.returncode or prefix.stdout.strip():
        reason = (git_error(prefix) if prefix.returncode else
                  "it is not a Git worktree of its own, create it again")
        raise L.Refuse(f"{tree.name} not cleared: {reason}")
    listed = L.git("ls-files", "-z", cwd=tree)
    if listed.returncode:
        raise L.Refuse(f"{tree.name} not cleared: {git_error(listed)}")
    tracked = [folded(file) for file in listed.stdout.split("\0") if file]

    refused = []
    for path in declared:
        name = Path(os.path.normpath(path)).as_posix()
        folder = tree / name
        if PureWindowsPath(path).anchor:
            rule = "absolute path, write it relative to the worktree"
        elif ".." in PureWindowsPath(path).parts:
            rule = "it leaves the worktree, name a folder inside it"
        elif not os.path.lexists(folder):
            continue
        elif Path(os.path.realpath(folder)) != Path(os.path.realpath(worktrees), tree.name, name):
            rule = "it goes through a link or is not its exact name, name the real folder"
        elif not folder.is_dir():
            rule = "not a folder, name the folder that holds it"
        # Git's own `icase` compares only ASCII letters.
        elif name == "." or any(file.startswith(folded(name)) for file in tracked):
            rule = "it holds files Git tracks, name a folder without any"
        elif (ignored := L.git("check-ignore", "-q", "--", f"./{name}", cwd=tree)).returncode > 1:
            rule = git_error(ignored)
        elif ignored.returncode:
            rule = "not ignored by Git, add it to .gitignore if it is build output"
        else:
            # Without core.longpaths, Git for Windows keeps paths over 260 characters.
            # Never -X: for `cache/sub`, it deletes all of an ignored `cache`.
            cleaned = L.git("-c", "core.longpaths=true", "--literal-pathspecs", "clean", "-ffdxq", "--", name,
                            cwd=tree)
            if not os.path.lexists(folder):
                continue
            if cleaned.returncode:
                print(f"{tree.name}/{name} not deleted: {git_error(cleaned)} — "
                      "the loop tries again when the next lot leaves the slot")
                continue
            rule = ("Git deleted nothing: check its spelling, upper and lower case included, "
                    "and that no parent folder is a Git repository of its own")
        refused.append(f'build_output "{path}" left in {tree.name}: {rule}')
    if refused:
        raise L.Refuse("\n".join(refused))


# ---------------------------------------------------------------- env hook

def env_hook():
    data = L.hook_input()
    tool = L.tool_input(data)
    command = str(tool.get("command") or "")
    cwd = str(data.get("cwd") or "")
    slot = None
    for line in command.splitlines() + [cwd]:
        m = SLOT_PATH.search(line)
        if m:
            slot = m.group(0)
            break
    if not slot:
        return
    if slot.startswith("~/"):
        slot = str(Path.home() / slot[2:])
    elif slot.startswith("$HOME/"):
        slot = str(Path.home() / slot[6:])
    elif not os.path.isabs(slot) and not slot.startswith("/"):
        slot = str(Path(cwd) / slot)
    env = Path(slot + ".env")
    if not env.is_file():
        return
    # No permissionDecision: the rewritten command meets the user's policy.
    prefix = f"set -a; . {shlex.quote(env.as_posix())}; set +a; "
    updated = dict(tool, command=prefix + command)
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                             "updatedInput": updated}}, ensure_ascii=False))


# ---------------------------------------------------------------- gate

def gate(signal_re, recreate, command):
    for attempt in (1, 2):
        run = L.sh(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        log = run.stdout.decode("utf-8", "replace")
        tail = log.splitlines()[-40:]
        if tail:
            print("\n".join(tail))
        sys.stdout.flush()
        code = run.returncode
        if not (code != 0 and re.search(signal_re, log)):
            return 1 if code == 2 else code  # a gate's own 2 is a red, not a refusal
        if attempt == 2:
            raise L.Refuse("BLOCKED: schema mismatch after recreate")
        if L.sh(recreate, stdout=sys.stderr).returncode != 0:
            raise L.Refuse(f"BLOCKED: recreate failed: {recreate}")
    return 0


# ---------------------------------------------------------------- QA stack

def listening(port) -> bool:
    """A listener on the port, IPv4 or IPv6 loopback."""
    for family, host in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
        try:
            with socket.socket(family, socket.SOCK_STREAM) as s:
                s.settimeout(0.5)
                if s.connect_ex((host, int(port))) == 0:
                    return True
        except OSError:
            continue
    return False


def field(stack, key):
    return [l.split()[1] for l in L.lines(stack) if len(l.split()) >= 2 and l.split()[0] == key + ":"]


def qa_up(stack, log, launch, ports):
    for port in ports:
        if listening(port):
            raise L.Refuse(f"qa-up: port {port} already held")
    kwargs = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if WINDOWS \
        else {"start_new_session": True}  # the stack gets its own process group
    with open(log, "wb") as out:
        proc = subprocess.Popen(L.shell_argv(launch), stdout=out, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL, **kwargs)
    L.write_text(stack, f"pgid: {proc.pid}\n" + "".join(f"port: {p}\n" for p in ports)
                 + f"log: {log}\n")


def qa_probe(probes):
    for probe in probes:
        name, _, command = probe.partition("=")
        if L.sh(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode != 0:
            raise L.Refuse(f"qa-probe: {name} failed")


def group_alive(pgid) -> bool:
    if WINDOWS:
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pgid}"], capture_output=True, text=True)
        return str(pgid) in out.stdout
    try:
        os.killpg(pgid, 0)
        return True
    except (ProcessLookupError, PermissionError):
        return False


def kill_group(pgid, force=False):
    if WINDOWS:
        subprocess.run(["taskkill", "/T", "/PID", str(pgid)] + (["/F"] if force else []),
                       capture_output=True)
        return
    try:
        os.killpg(pgid, signal.SIGKILL if force else signal.SIGTERM)
    except (ProcessLookupError, PermissionError):
        pass


def qa_down(stack):
    if not Path(stack).is_file():
        return
    pgids = field(stack, "pgid")
    if pgids and pgids[0].isdigit():
        pgid = int(pgids[0])
        if group_alive(pgid):
            kill_group(pgid)
            for _ in range(10):
                if not group_alive(pgid):
                    break
                time.sleep(0.5)
            kill_group(pgid, force=True)
    # The kernel frees a dead process's listener asynchronously: give it a
    # few seconds before calling the port held (a slow runner needs them).
    for port in field(stack, "port"):
        for _ in range(20):
            if not listening(port):
                break
            time.sleep(0.25)
        else:
            raise L.Refuse(f"qa-down: port {port} still held")


def main(argv):
    mode, args = (argv[0] if argv else ""), argv[1:]
    if mode == "disk" and len(args) >= 3:
        disk(args[0], args[1], args[2], args[3:])
    elif mode == "clear" and len(args) == 3:
        clear(*args)
    elif mode == "env":
        env_hook()
    elif mode == "gate" and len(args) == 3:
        return gate(*args)
    elif mode == "qa-up" and len(args) >= 4:
        qa_up(args[0], args[1], args[2], args[3:])
    elif mode == "qa-probe":
        qa_probe(args)
    elif mode == "qa-down" and len(args) == 1:
        qa_down(args[0])
    else:
        raise L.Fail(USAGE)


if __name__ == "__main__":
    L.run(main)
