from __future__ import annotations

import argparse
import sys
from pathlib import Path

import requests

from livescore_scraper.client import DEFAULT_PAGE_URL, LiveScoreScraper
from livescore_scraper.export import write_fixtures_xlsx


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
    parser.add_argument("--url", default=DEFAULT_PAGE_URL, help="LiveScore competition fixtures page URL.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Destination .xlsx file.")
    parser.add_argument("--limit", type=int, default=20, help="Maximum fixtures to request from LiveScore.")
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

    if not args.insecure:
        _enable_native_truststore()

    scraper = LiveScoreScraper(
        page_url=args.url,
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

    write_fixtures_xlsx(fixtures, args.output)

    if not args.quiet:
        print(f"Saved {len(fixtures)} fixtures to {args.output}")
        if scraper.last_endpoint:
            print(f"Source endpoint: {scraper.last_endpoint}")

    return 0
