"""Poll the focused iTerm2 session and report it to ActivityWatch."""

import logging
import signal
import threading
from datetime import UTC, datetime
from types import FrameType

from aw_client import ActivityWatchClient
from aw_core.models import Event

from . import applescript, project
from .applescript import PermissionDenied
from .job import resolve_job_name

logger = logging.getLogger(__name__)

CLIENT_NAME = "aw-watcher-iterm2"

# Matching aw-webui's `bucketsEditor` getter, which selects buckets purely by
# this type, puts our events into the built-in Editor Activity view.
EVENT_TYPE = "app.editor.activity"

# Stands in for the file field when the running program sets no terminal
# title. aw-webui's timeline dereferences e.data.file without a guard on
# app.editor.* buckets, so the key can never be left out.
TITLE_FALLBACK = "iTerm2"

_PERMISSION_HINT = (
    "macOS denied the Apple Event. Automation approval is recorded per "
    "responsible process, so a background launch cannot raise the prompt. Run "
    "this watcher once from a terminal, approve the prompts for both iTerm2 and "
    "System Events, then start it again."
)


def compute_pulsetime(poll_time: float) -> float:
    """Leave enough slack that scheduling jitter cannot break the heartbeat chain.

    Mirrors the margin aw-watcher-window applies to its own poll interval.
    """
    return max(poll_time * 1.5, poll_time + 1.0)


def run(
    poll_time: float,
    host: str | None,
    port: int | None,
    testing: bool,
) -> int:
    """Run the polling loop until a termination signal arrives."""
    pulsetime = compute_pulsetime(poll_time)
    stop = threading.Event()

    def handle_signal(signum: int, frame: FrameType | None) -> None:
        logger.info("Received signal %d, shutting down", signum)
        stop.set()

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    client = ActivityWatchClient(CLIENT_NAME, host=host, port=port, testing=testing)
    bucket_id = f"{client.client_name}_{client.client_hostname}"

    # Registered before the queue thread starts: it creates the registered
    # buckets on its first connection attempt and does not revisit the list
    # until the connection drops, so a later registration is never acted on.
    # Queued so a watcher that outlives or precedes aw-server keeps its data.
    client.create_bucket(bucket_id, EVENT_TYPE, queued=True)

    with client:
        logger.info(
            "Reporting to %s every %.1fs (pulsetime %.1fs)",
            bucket_id,
            poll_time,
            pulsetime,
        )

        while not stop.is_set():
            try:
                _poll_once(client, bucket_id, pulsetime)
            except PermissionDenied:
                logger.error(_PERMISSION_HINT)
                return 1
            stop.wait(poll_time)

    logger.info("Stopped")
    return 0


def _poll_once(
    client: ActivityWatchClient,
    bucket_id: str,
    pulsetime: float,
) -> None:
    """Send one heartbeat, unless iTerm2 is not the focused application."""
    session = applescript.read_session()
    if session is None:
        # Sending nothing lets the previous event lapse once pulsetime passes,
        # which is what keeps time spent in other applications out of the bucket.
        return

    # The terminal title is what a program such as Claude Code uses to announce
    # the task at hand, which makes it the most informative thing to put in the
    # file field. Plain shells set no title, and the field still has to be
    # present, so those fall back to the application name.
    data = {
        "project": project.resolve(session.path),
        "file": session.title or TITLE_FALLBACK,
        "language": resolve_job_name(session.job_pid, session.job_name),
    }

    client.heartbeat(
        bucket_id,
        Event(timestamp=datetime.now(UTC), data=data),
        pulsetime=pulsetime,
        queued=True,
    )
    logger.debug("%s", data)
