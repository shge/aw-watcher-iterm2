"""Recover the command a user actually ran from iTerm2's reported job."""

import os
import subprocess

# Commands that stay in the foreground process group while running the real
# program as a child. iTerm2 reports the deepest descendant as jobName, so a
# program that spawns `caffeinate` is reported as `caffeinate`. Walking past
# these recovers the command the user actually ran.
WRAPPER_COMMANDS = frozenset(
    {
        "caffeinate",
        "doas",
        "env",
        "nohup",
        "script",
        "stdbuf",
        "sudo",
        "time",
        "timeout",
        "watch",
        "xargs",
    }
)

# Reaching one of these means the walk has gone past the job itself, so there is
# nothing more specific left to report.
SHELL_COMMANDS = frozenset({"bash", "fish", "login", "screen", "sh", "tmux", "zsh"})

MAX_ANCESTOR_DEPTH = 8

_PS_TIMEOUT = 2.0


def resolve_job_name(job_pid: int, reported_name: str) -> str:
    """Return the foreground command, skipping wrapper processes.

    iTerm2 reports the deepest descendant of the foreground process group, so a
    program that spawns a helper such as `caffeinate` is reported as that helper
    rather than itself. Walking up the tree past known wrappers recovers the
    real name; stopping at a shell keeps the reported name for a wrapper that
    was genuinely run on its own.
    """
    pid = job_pid
    for _ in range(MAX_ANCESTOR_DEPTH):
        info = _process_info(pid)
        if info is None:
            break
        parent_pid, command = info
        if command in SHELL_COMMANDS:
            break
        if command not in WRAPPER_COMMANDS:
            return command
        pid = parent_pid
    return reported_name


def _process_info(pid: int) -> tuple[int, str] | None:
    """Return (parent pid, command name) for a pid, or None if it is unreadable."""
    try:
        result = subprocess.run(
            ["ps", "-p", str(pid), "-o", "ppid=,comm="],
            capture_output=True,
            text=True,
            timeout=_PS_TIMEOUT,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return None

    if result.returncode != 0:
        return None

    fields = result.stdout.strip().split(None, 1)
    if len(fields) != 2 or not fields[0].isdigit():
        return None

    return int(fields[0]), _command_name(fields[1])


def _command_name(comm: str) -> str:
    """Normalise a `ps comm` value into a bare command name.

    `ps` reports an absolute path for some processes (`/bin/zsh`) and prefixes
    login shells with a dash (`-zsh`).
    """
    return os.path.basename(comm.strip()).lstrip("-")
