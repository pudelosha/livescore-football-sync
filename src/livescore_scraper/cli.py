from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path

import requests

from livescore_scraper.client import DEFAULT_COMPETITION_URL, LiveScoreScraper
from livescore_scraper.export import read_match_records, upsert_fixtures_xlsx
from livescore_scraper.models import Fixture


DEFAULT_OUTPUT = Path("data/livescore_world_cup_2026_fixtures.xlsx")
SYNC_MODES = ("full", "schedule", "live", "finalize", "results")


def _enable_native_truststore() -> bool:
    try:
        import truststore
    except ImportError:
        return False

    truststore.inject_into_ssl()
    return True


def build_parser(
    default_mode: str = "full",
    expose_mode: bool = True,
    default_interval_seconds: int | None = None,
) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Scrape LiveScore World Cup 2026 fixtures/results and export them to XLSX."
    )
    parser.add_argument(
        "url",
        nargs="?",
        default=DEFAULT_COMPETITION_URL,
        help="LiveScore competition base URL, for example https://www.livescore.com/en/football/international/world-cup-2026/",
    )
    parser.add_argument(
        "--url",
        dest="url_option",
        help="Compatibility alias for the positional LiveScore competition base URL.",
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Destination .xlsx file.")
    if expose_mode:
        parser.add_argument(
            "--mode",
            choices=SYNC_MODES,
            default=default_mode,
            help=(
                "Sync mode: full=fixtures+results, schedule=fixtures only, live=competition fixtures only, "
                "finalize=fixtures+results for closing due matches, results=results only."
            ),
        )
    parser.add_argument("--limit", type=int, default=500, help="Maximum rows to request per LiveScore page type.")
    parser.add_argument(
        "--timezone-offset",
        default="0",
        help="LiveScore API timezone offset value. Use 0 to match the public page defaults.",
    )
    parser.add_argument("--locale", default=None, help="LiveScore locale. Defaults to the page locale.")
    parser.add_argument(
        "--insecure",
        action="store_true",
        help="Disable TLS verification if local certificate validation fails.",
    )
    parser.add_argument("--quiet", action="store_true", help="Only print errors.")
    parser.add_argument(
        "--loop",
        action="store_true",
        help="Keep running this sync like a simple hosted service.",
    )
    parser.add_argument(
        "--interval-seconds",
        type=int,
        default=default_interval_seconds,
        help="Delay between loop runs. Used only with --loop.",
    )
    parser.add_argument(
        "--max-runs",
        type=int,
        default=None,
        help="Stop after this many loop iterations. Useful for testing service behavior.",
    )
    return parser


def main(
    argv: list[str] | None = None,
    default_mode: str = "full",
    expose_mode: bool = True,
    default_interval_seconds: int | None = None,
) -> int:
    args = build_parser(default_mode, expose_mode, default_interval_seconds).parse_args(argv)
    if not expose_mode:
        args.mode = default_mode

    if args.loop:
        return _run_loop(args)

    return _run_once(args)


def _run_loop(args: argparse.Namespace) -> int:
    interval_seconds = args.interval_seconds
    if interval_seconds is None or interval_seconds < 1:
        print("--loop requires --interval-seconds greater than 0.", file=sys.stderr)
        return 5

    run_number = 0
    while True:
        run_number += 1
        if not args.quiet:
            print(f"Starting {args.mode} sync run #{run_number} at {datetime.now().isoformat(timespec='seconds')}")

        exit_code = _run_once(args)
        if exit_code != 0:
            return exit_code

        if args.max_runs is not None and run_number >= args.max_runs:
            return 0

        time.sleep(interval_seconds)


def _run_once(args: argparse.Namespace) -> int:
    competition_url = args.url_option or args.url

    if not args.insecure:
        _enable_native_truststore()

    existing_records = read_match_records(args.output)
    skip_detail_event_ids = _detail_event_ids_already_enriched(existing_records)

    scraper = LiveScoreScraper(
        competition_url=competition_url,
        limit=args.limit,
        timezone_offset=args.timezone_offset,
        locale=args.locale,
        verify_tls=not args.insecure,
        skip_detail_event_ids=skip_detail_event_ids,
    )

    try:
        fixtures = _scrape_for_mode(scraper, args.mode)
    except requests.exceptions.SSLError as exc:
        print(
            "TLS certificate verification failed. Install dependencies with "
            '`python -m pip install -e ".[dev]"` or rerun with `--insecure`.',
            file=sys.stderr,
        )
        print(f"Details: {exc}", file=sys.stderr)
        return 2
    except requests.RequestException as exc:
        print(f"LiveScore request failed: {exc}", file=sys.stderr)
        return 3

    try:
        result = upsert_fixtures_xlsx(fixtures, args.output)
    except PermissionError:
        print(
            f"Could not write {args.output}. Close the workbook if it is open and run the sync again.",
            file=sys.stderr,
        )
        return 4

    if not args.quiet:
        print(
            f"Synced {len(fixtures)} LiveScore rows to {args.output} "
            f"({result.inserted} inserted, {result.updated} updated, {result.unchanged} unchanged; "
            f"{result.total} total in workbook)."
        )
        for endpoint in scraper.last_endpoints:
            print(f"Source endpoint: {endpoint}")

    return 0


def _scrape_for_mode(scraper: LiveScoreScraper, mode: str) -> list[Fixture]:
    if mode == "full":
        return scraper.scrape()
    if mode == "schedule":
        fixtures = scraper.scrape_page("fixtures", enrich_score_breakdowns=False)
        results = scraper.scrape_page("results", enrich_score_breakdowns=False)
        return sorted(fixtures + results, key=lambda fixture: fixture.kickoff or datetime.max)
    if mode == "live":
        return scraper.scrape_page("fixtures", enrich_score_breakdowns=False)
    if mode == "results":
        return scraper.scrape_page("results", enrich_score_breakdowns=True)
    if mode == "finalize":
        fixtures = scraper.scrape_page("fixtures", enrich_score_breakdowns=False)
        results = scraper.scrape_page("results", enrich_score_breakdowns=True)
        return sorted(fixtures + results, key=lambda fixture: fixture.kickoff or datetime.max)

    raise ValueError(f"Unsupported sync mode: {mode}")


def _detail_event_ids_already_enriched(records: dict[str, dict[str, object]]) -> set[str]:
    enriched: set[str] = set()
    for event_id, record in records.items():
        if record.get("Regular Time Home") and record.get("Regular Time Away"):
            enriched.add(event_id)
    return enriched
