"""Command line entry point."""

import argparse
import logging
import sys

from .watcher import run

DEFAULT_POLL_TIME = 5.0


def main() -> int:
    """Parse arguments and start the watcher."""
    parser = argparse.ArgumentParser(
        prog="aw-watcher-iterm2",
        description=(
            "Report the working directory of the focused iTerm2 session to "
            "ActivityWatch as a project."
        ),
    )
    parser.add_argument(
        "--poll-time",
        type=float,
        default=DEFAULT_POLL_TIME,
        metavar="SECONDS",
        help=f"seconds between samples (default: {DEFAULT_POLL_TIME})",
    )
    parser.add_argument(
        "--host",
        default=None,
        help="aw-server host (default: taken from the aw-client config)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="aw-server port (default: taken from the aw-client config)",
    )
    parser.add_argument(
        "--testing",
        action="store_true",
        help="connect to the aw-server testing instance",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="log every sample that is sent",
    )
    args = parser.parse_args()

    if args.poll_time <= 0:
        parser.error("--poll-time must be greater than zero")

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    return run(
        poll_time=args.poll_time,
        host=args.host,
        port=args.port,
        testing=args.testing,
    )


if __name__ == "__main__":
    sys.exit(main())
