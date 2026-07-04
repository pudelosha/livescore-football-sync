from __future__ import annotations

import argparse
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from livescore_scraper.cli import DEFAULT_OUTPUT, main as sync_main
from livescore_scraper.client import DEFAULT_COMPETITION_URL


DEFAULT_INTERVALS = {
    "schedule": 3600,
    "live": 60,
    "finalize": 60,
    "results": 86400,
}


@dataclass
class SyncTask:
    mode: str
    interval_seconds: int
    next_run_at: float = 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run LiveScore schedule/live/finalize/results syncs sequentially with service-like intervals."
    )
    parser.add_argument(
        "url",
        nargs="?",
        default=DEFAULT_COMPETITION_URL,
        help="LiveScore competition base URL.",
    )
    parser.add_argument(
        "--url",
        dest="url_option",
        help="Compatibility alias for the positional LiveScore competition base URL.",
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Destination .xlsx file.")
    parser.add_argument("--limit", type=int, default=500, help="Maximum rows to request per LiveScore page type.")
    parser.add_argument("--timezone-offset", default="0", help="LiveScore API timezone offset value.")
    parser.add_argument("--locale", default=None, help="LiveScore locale. Defaults to the page locale.")
    parser.add_argument("--insecure", action="store_true", help="Disable TLS verification.")
    parser.add_argument("--quiet", action="store_true", help="Only print errors.")
    parser.add_argument("--schedule-interval-seconds", type=int, default=DEFAULT_INTERVALS["schedule"])
    parser.add_argument("--live-interval-seconds", type=int, default=DEFAULT_INTERVALS["live"])
    parser.add_argument("--finalize-interval-seconds", type=int, default=DEFAULT_INTERVALS["finalize"])
    parser.add_argument("--results-interval-seconds", type=int, default=DEFAULT_INTERVALS["results"])
    parser.add_argument(
        "--lock-retry-seconds",
        type=int,
        default=30,
        help="How long to wait before retrying when the workbook is locked.",
    )
    parser.add_argument(
        "--duration-hours",
        type=float,
        default=None,
        help="Stop after this many hours. Omit to run until Ctrl+C.",
    )
    parser.add_argument(
        "--max-cycles",
        type=int,
        default=None,
        help="Stop after this many scheduler cycles. Useful for testing.",
    )
    parser.add_argument(
        "--no-immediate-results",
        action="store_true",
        help="Do not run the daily results reconciliation immediately at startup.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    tasks = _build_tasks(args)
    started_at = time.monotonic()
    cycle = 0

    if not args.quiet:
        print("Parent sync started.")
        print(f"Output workbook: {args.output}")
        print("Press Ctrl+C to stop.")

    try:
        while True:
            cycle += 1
            if _should_stop(args, started_at, cycle):
                return 0

            if not _workbook_is_writable(args.output):
                if not args.quiet:
                    print(
                        f"{_timestamp()} workbook is locked or not writable: {args.output}. "
                        f"Retrying in {args.lock_retry_seconds}s."
                    )
                time.sleep(max(args.lock_retry_seconds, 1))
                continue

            now = time.monotonic()
            due_tasks = [task for task in tasks if task.next_run_at <= now]
            if not due_tasks:
                time.sleep(_seconds_until_next_task(tasks))
                continue

            for task in due_tasks:
                if _should_stop(args, started_at, cycle):
                    return 0
                exit_code = _run_task(task.mode, args)
                task.next_run_at = time.monotonic() + task.interval_seconds
                if exit_code == 4:
                    if not args.quiet:
                        print(f"{_timestamp()} workbook became locked during {task.mode}; will retry later.")
                    break
                if exit_code != 0:
                    return exit_code
    except KeyboardInterrupt:
        if not args.quiet:
            print("\nParent sync stopped by user.")
        return 0


def _build_tasks(args: argparse.Namespace) -> list[SyncTask]:
    now = time.monotonic()
    tasks = [
        SyncTask("schedule", max(args.schedule_interval_seconds, 1), now),
        SyncTask("live", max(args.live_interval_seconds, 1), now),
        SyncTask("finalize", max(args.finalize_interval_seconds, 1), now),
        SyncTask("results", max(args.results_interval_seconds, 1), now),
    ]
    if args.no_immediate_results:
        for task in tasks:
            if task.mode == "results":
                task.next_run_at = now + task.interval_seconds
    return tasks


def _run_task(mode: str, args: argparse.Namespace) -> int:
    if not args.quiet:
        print(f"{_timestamp()} running {mode} sync")

    argv = [
        args.url_option or args.url,
        "--mode",
        mode,
        "--output",
        str(args.output),
        "--limit",
        str(args.limit),
        "--timezone-offset",
        str(args.timezone_offset),
    ]
    if args.locale:
        argv.extend(["--locale", args.locale])
    if args.insecure:
        argv.append("--insecure")
    if args.quiet:
        argv.append("--quiet")

    return sync_main(argv)


def _workbook_is_writable(output_path: Path) -> bool:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if not output_path.exists():
        return True

    try:
        with output_path.open("r+b"):
            return True
    except OSError:
        return False


def _seconds_until_next_task(tasks: list[SyncTask]) -> float:
    next_run_at = min(task.next_run_at for task in tasks)
    return max(min(next_run_at - time.monotonic(), 5), 0.5)


def _should_stop(args: argparse.Namespace, started_at: float, cycle: int) -> bool:
    if args.max_cycles is not None and cycle > args.max_cycles:
        return True
    if args.duration_hours is None:
        return False
    return time.monotonic() - started_at >= args.duration_hours * 3600


def _timestamp() -> str:
    return datetime.now().isoformat(timespec="seconds")
