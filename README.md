# aw-watcher-iterm2

Track how much time you spend in each project from your terminal, in [ActivityWatch](https://activitywatch.net/).

ActivityWatch's window watcher only sees iTerm2's window title, which looks like `1. Default (less)` and says nothing about where you are working. This watcher reads the working directory straight out of the focused iTerm2 session and reports it as a project, so terminal time shows up next to your editor time.

## Requirements

- macOS
- iTerm2
- ActivityWatch, running
- [uv](https://docs.astral.sh/uv/)

iTerm2's shell integration is not needed.

## Install

```bash
git clone https://github.com/shge/aw-watcher-iterm2.git
cd aw-watcher-iterm2
uv tool install .
```

This puts `aw-watcher-iterm2` in `~/.local/bin`, which is one of the directories aw-qt scans for watchers.

## First run

macOS records automation approval per responsible process, and a background process cannot raise the prompt. Run the watcher in the foreground once and approve both dialogs, for System Events and for iTerm2:

```bash
aw-watcher-iterm2 --verbose
```

A line appears every five seconds:

```
2026-08-28 01:50:03,120 DEBUG {'project': 'aw-watcher-iterm2', 'file': 'Fixing the parser', 'language': 'claude'}
```

Press Ctrl-C to stop.

## Start it with ActivityWatch

Add the watcher to `autostart_modules` in `~/Library/Application Support/activitywatch/aw-qt/aw-qt.toml`:

```toml
[aw-qt]
autostart_modules = ["aw-server", "aw-watcher-afk", "aw-watcher-window", "aw-watcher-iterm2"]
```

Read the current value first and keep every module already there, including any other third-party watcher you added earlier.

Restart ActivityWatch and the watcher starts with it. You can also toggle it from the tray icon under Modules. Note that aw-qt starts modules but does not restart one that crashes.

## What gets recorded

Events go to the bucket `aw-watcher-iterm2_<hostname>` with the event type `app.editor.activity`, which is the type ActivityWatch's built-in Editor Activity view reads.

| Field | Value |
| --- | --- |
| `project` | Name of the git repository root, or of the directory itself outside git |
| `file` | Terminal title the running program set, or `iTerm2` when it set none |
| `language` | Foreground command, with wrappers such as `caffeinate` skipped |

A leading status glyph is stripped from the title, so an animated spinner does not turn one continuous session into a stream of one-off events.

Nothing is sent while iTerm2 is not the focused application, so time spent in other apps never lands in this bucket.

## Options

| Flag | Default | Description |
| --- | --- | --- |
| `--poll-time SECONDS` | `5.0` | Seconds between samples |
| `--host HOST` | aw-client config | aw-server host |
| `--port PORT` | aw-client config | aw-server port |
| `--testing` | off | Connect to the aw-server testing instance |
| `--verbose` | off | Log every sample that is sent |

## Verify

Check that events are arriving:

```bash
curl -s "http://localhost:5600/api/0/buckets/aw-watcher-iterm2_$(hostname)/events?limit=5" \
  | python3 -m json.tool
```

Then open <http://localhost:5600/> and find the Editor Activity section on the Activity page. Projects lists your repositories by time spent, and Files lists what each session was titled.

## How it works

Every poll, a single `osascript` call asks System Events for the focused application and, when that is iTerm2, asks iTerm2 for the current session's `path`, `jobName`, `jobPid` and `terminalWindowName`. iTerm2 resolves `path` from the process itself, which is why no shell integration is required.

`jobName` reports the deepest descendant of the foreground process group, so a program that spawns a helper shows up as that helper. The watcher walks up the process tree past known wrappers to recover the command you actually ran.

## Uninstall

```bash
uv tool uninstall aw-watcher-iterm2
```

Then drop `"aw-watcher-iterm2"` from `autostart_modules` and restart ActivityWatch.

## License

MIT
