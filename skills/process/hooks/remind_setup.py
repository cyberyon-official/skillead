#!/usr/bin/env python3
"""Session-start hook: names /skillead:setup when an update calls for it."""
import hashlib
import json
import os
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _lib as L  # noqa: E402
sys.path.insert(0, str(L.PLUGIN_ROOT / "skills" / "setup"))
from new_project import installed_reference, reference  # noqa: E402

MESSAGE = ("skillead: the installed version may hold changes to the files it gave this project, such as a corrected"
           " check. The project does not get them by itself. Type /skillead:setup to see them: it writes only what"
           " you approve.")


def project_key(folder: str) -> str:
    """The same for every worktree of a project."""
    location = str(Path(folder).resolve())
    try:
        found = L.git("rev-parse", "--git-common-dir", "--show-prefix", cwd=folder)
    except OSError:  # no git on this machine
        found = None
    if found and found.returncode == 0:
        common, _, prefix = found.stdout.partition("\n")
        location = f"{Path(folder, common).resolve()}\n{prefix.strip()}"
    return hashlib.sha256(location.encode("utf-8")).hexdigest()


def main(argv: list) -> None:
    folder = L.hook_input().get("cwd")
    if not folder:
        return
    try:
        instructions = Path(folder, "CLAUDE.md").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return
    agent_loop = L.section(instructions, "Agent loop")
    if not agent_loop:
        return
    forge = re.search(r"(?m)^- Forge: (\w+)", "\n".join(agent_loop))
    line = installed_reference(forge[1] if forge else None)

    # Empty, it would build a path inside the project.
    data = os.environ.get("CLAUDE_PLUGIN_DATA")
    memory = Path(data, "setup-reminder", project_key(folder)) if data else None
    last_shown = ""
    if memory:
        try:
            last_shown = memory.read_text(encoding="utf-8", errors="replace")
        except OSError:
            pass  # as if never shown

    version, digest = reference(line)
    current, shown = reference(instructions), reference(last_shown)
    if current and shown and shown[0] < current[0]:
        shown = None  # setup ran since that message
    for known in (current, shown):
        if known and (known[1] == digest or known[0] >= version):
            return
    print(json.dumps({"type": "progress", "message": MESSAGE} if "copilot" in argv else {"systemMessage": MESSAGE}))
    if memory:
        try:
            memory.parent.mkdir(parents=True, exist_ok=True)
            L.write_text(memory, line + "\n")
        except OSError:
            pass  # the message may repeat


if __name__ == "__main__":
    L.run(main)
