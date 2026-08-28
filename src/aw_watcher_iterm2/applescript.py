"""Read the focused iTerm2 session through a single osascript call."""

import re
import subprocess
from dataclasses import dataclass

# Launching osascript costs 50-150 ms; bound it so a stalled Apple Event
# cannot hold up the polling loop.
_TIMEOUT = 3.0

# Returned in place of session data when there is nothing worth recording.
_NOT_FRONT = "NOT_FRONT"
_NO_WINDOW = "NO_WINDOW"

# macOS error code for an Apple Event rejected by the privacy system.
_TCC_DENIED = "-1743"

# Programs such as Claude Code and codex prefix the terminal title with an
# animated status glyph. Left in place it changes every few seconds, which would
# defeat heartbeat merging and fill the bucket with single-sample events.
_STATUS_PREFIX = re.compile(r"^[^\w\s]+\s+")

# The front-app check and every session variable travel in one round trip,
# so a poll costs one process launch rather than four.
#
# The fields are joined outside the iTerm2 tell block on purpose: inside it,
# `tab` resolves to iTerm2's own tab class rather than the tab character, and
# the separator ends up as the literal text "tab".
_SCRIPT = """
tell application "System Events"
  set frontApp to name of first application process whose frontmost is true
end tell
if frontApp is not "iTerm2" then return "NOT_FRONT"
set sessionPath to ""
set sessionJob to ""
set sessionPid to ""
set sessionTitle to ""
tell application "iTerm2"
  if (count of windows) is 0 then return "NO_WINDOW"
  tell current session of current window
    set sessionPath to variable named "path"
    set sessionJob to variable named "jobName"
    set sessionPid to variable named "jobPid"
    set sessionTitle to variable named "terminalWindowName"
    if sessionTitle is missing value then set sessionTitle to ""
  end tell
end tell
return sessionPath & tab & sessionJob & tab & sessionPid & tab & sessionTitle
"""


class PermissionDenied(Exception):
    """macOS refused the Apple Event because automation was never approved."""


@dataclass(frozen=True)
class SessionInfo:
    """The parts of an iTerm2 session this watcher reports on."""

    path: str
    job_name: str
    job_pid: int
    # Title the running program set through an OSC escape, empty when it set none.
    title: str


def read_session() -> SessionInfo | None:
    """Return the focused iTerm2 session, or None when there is nothing to record.

    `path` is available without iTerm2's shell integration because iTerm2 reads
    the working directory from the process itself.
    """
    try:
        result = subprocess.run(
            ["osascript", "-e", _SCRIPT],
            capture_output=True,
            text=True,
            timeout=_TIMEOUT,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return None

    if result.returncode != 0:
        if _TCC_DENIED in result.stderr:
            raise PermissionDenied(result.stderr.strip())
        return None

    # Only the trailing newline goes: a session with no title ends the output
    # with an empty field, and strip() would take that separator with it.
    output = result.stdout.rstrip("\n")
    if output in (_NOT_FRONT, _NO_WINDOW):
        return None

    fields = output.split("\t")
    if len(fields) != 4:
        return None

    path, job_name, job_pid, title = fields
    if not path or not job_pid.isdigit():
        return None

    return SessionInfo(
        path=path,
        job_name=job_name,
        job_pid=int(job_pid),
        title=_STATUS_PREFIX.sub("", title.strip()),
    )
