from __future__ import annotations

import argparse
import sys
from pathlib import Path

import requests

from livescore_scraper.client import DEFAULT_COMPETITION_URL, LiveScoreScraper
from livescore_scraper.export import upsert_fixtures_xlsx


DEFAULT_OUTPUT = Path("data/livescore_world_cup_2026_fixtures.xlsx")


def _enable_native_truststore() -> bool:
    try:
        import truststore
    except ImportError:
        return False

    truststore.inject_into_ssl()
    return True


def build_parser() -> argparse.ArgumentParser:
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
    parser.add_argument("--limit", type=int, default=200, help="Maximum rows to request per LiveScore page type.")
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
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    competition_url = args.url_option or args.url

    if not args.insecure:
        _enable_native_truststore()

    scraper = LiveScoreScraper(
        competition_url=competition_url,
        limit=args.limit,
        timezone_offset=args.timezone_offset,
        locale=args.locale,
        verify_tls=not args.insecure,
    )

    try:
        fixtures = scraper.scrape()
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
