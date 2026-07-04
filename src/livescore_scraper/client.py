from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from dataclasses import replace
from datetime import datetime
from typing import Any
from urllib.parse import urljoin, urlencode

import requests
from bs4 import BeautifulSoup

from livescore_scraper.models import Fixture


DEFAULT_COMPETITION_URL = "https://www.livescore.com/en/football/international/world-cup-2026/"
DEFAULT_PAGE_URL = f"{DEFAULT_COMPETITION_URL}fixtures/"
DEFAULT_API_BASE_URL = "https://prod-cdn-public-api.livescore.com"
PAGE_TYPES = ("fixtures", "results")

REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/json;q=0.8,*/*;q=0.7",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.livescore.com/",
}


@dataclass(frozen=True)
class PageContext:
    page_url: str
    api_base_url: str
    competition_id: str
    locale: str
    initial_data: dict[str, Any]


class LiveScoreScraper:
    def __init__(
        self,
        competition_url: str = DEFAULT_COMPETITION_URL,
        limit: int = 500,
        timezone_offset: str = "0",
        locale: str | None = None,
        verify_tls: bool = True,
        timeout_seconds: int = 30,
        skip_detail_event_ids: set[str] | None = None,
    ) -> None:
        self.competition_url = normalize_competition_url(competition_url)
        self.limit = limit
        self.timezone_offset = str(timezone_offset)
        self.locale = locale
        self.verify_tls = verify_tls
        self.timeout_seconds = timeout_seconds
        self.last_endpoints: list[str] = []
        self.skip_detail_event_ids = skip_detail_event_ids or set()

        self.session = requests.Session()
        self.session.headers.update(REQUEST_HEADERS)

        if not verify_tls:
            requests.packages.urllib3.disable_warnings()  # type: ignore[attr-defined]

    def scrape(self) -> list[Fixture]:
        fixtures: list[Fixture] = []
        self.last_endpoints = []

        for page_type in PAGE_TYPES:
            fixtures.extend(self.scrape_page(page_type))

        return sorted(fixtures, key=lambda fixture: fixture.kickoff or datetime.max)

    def scrape_page(self, page_type: str, enrich_score_breakdowns: bool = True) -> list[Fixture]:
        if page_type not in PAGE_TYPES:
            raise ValueError(f"Unsupported page type: {page_type}")

        page_url = build_page_url(self.competition_url, page_type)
        html = self._get_text(page_url)
        context = extract_page_context(html, page_url)
        locale = self.locale or context.locale
        endpoint = build_competition_endpoint(
            api_base_url=context.api_base_url,
            competition_id=context.competition_id,
            page_type=page_type,
            timezone_offset=self.timezone_offset,
            limit=self.limit,
            locale=locale,
        )
        self.last_endpoints.append(endpoint)

        payload = self._get_json(endpoint)
        fixtures = parse_compact_payload(
            payload,
            source_endpoint=endpoint,
            page_url=page_url,
            list_type=page_type,
        )
        if not enrich_score_breakdowns:
            return fixtures

        return self._enrich_score_breakdowns(fixtures, context.api_base_url)

    def _enrich_score_breakdowns(self, fixtures: list[Fixture], api_base_url: str) -> list[Fixture]:
        enriched: list[Fixture] = []
        for fixture in fixtures:
            if not _needs_score_breakdown_enrichment(fixture):
                enriched.append(fixture)
                continue
            if fixture.event_id in self.skip_detail_event_ids:
                enriched.append(fixture)
                continue

            endpoint = build_incidents_endpoint(api_base_url, fixture.event_id, self.locale or "en")
            try:
                details = self._get_json(endpoint)
            except requests.RequestException:
                enriched.append(fixture)
                continue

            enriched.append(apply_score_breakdown(fixture, details))

        return enriched

    def _get_text(self, url: str) -> str:
        response = self.session.get(url, timeout=self.timeout_seconds, verify=self.verify_tls)
        response.raise_for_status()
        return response.text

    def _get_json(self, url: str) -> dict[str, Any]:
        response = self.session.get(url, timeout=self.timeout_seconds, verify=self.verify_tls)
        response.raise_for_status()
        return response.json()


def extract_page_context(html: str, page_url: str) -> PageContext:
    soup = BeautifulSoup(html, "html.parser")

    runtime_config = _extract_runtime_config(soup)
    next_data = _extract_next_data(soup)
    page_props = next_data.get("props", {}).get("pageProps", {})
    initial_data = page_props.get("initialData") or {}

    competition_id = page_props.get("competitionId") or _first_section_value(initial_data, "id")
    if not competition_id:
        raise ValueError("Could not find LiveScore competition id in page data.")

    return PageContext(
        page_url=page_url,
        api_base_url=runtime_config.get("PUBLIC_API_URL") or DEFAULT_API_BASE_URL,
        competition_id=str(competition_id),
        locale=next_data.get("locale") or "en",
        initial_data=initial_data,
    )


def normalize_competition_url(url: str) -> str:
    normalized = url.strip()
    for suffix in ("/fixtures/", "/results/", "/fixtures", "/results"):
        if normalized.endswith(suffix):
            normalized = normalized[: -len(suffix)]
            break

    return normalized.rstrip("/") + "/"


def build_page_url(competition_url: str, page_type: str) -> str:
    if page_type not in PAGE_TYPES:
        raise ValueError(f"Unsupported page type: {page_type}")
    return urljoin(normalize_competition_url(competition_url), f"{page_type}/")


def build_competition_endpoint(
    api_base_url: str,
    competition_id: str,
    page_type: str,
    timezone_offset: str,
    limit: int,
    locale: str,
) -> str:
    if page_type not in PAGE_TYPES:
        raise ValueError(f"Unsupported page type: {page_type}")

    endpoint_type = "fixtures-w" if page_type == "fixtures" else "results-w"
    base = api_base_url.rstrip("/")
    query = urlencode({"limit": limit, "locale": locale})
    return f"{base}/v1/api/app/competition/{competition_id}/{endpoint_type}/{timezone_offset}?{query}"


def build_incidents_endpoint(api_base_url: str, event_id: str, locale: str) -> str:
    base = api_base_url.rstrip("/")
    query = urlencode({"locale": locale})
    return f"{base}/v1/api/app/incidents/soccer/{event_id}?{query}"


def parse_compact_payload(
    payload: dict[str, Any],
    source_endpoint: str,
    page_url: str,
    list_type: str = "fixtures",
) -> list[Fixture]:
    fixtures: list[Fixture] = []
    stages = payload.get("Stages") or []

    for stage in stages:
        events = stage.get("Events") or []
        for event in events:
            fixture = parse_compact_event(
                event=event,
                stage=stage,
                payload=payload,
                source_endpoint=source_endpoint,
                page_url=page_url,
                list_type=list_type,
            )
            fixtures.append(fixture)

    return fixtures


def parse_compact_event(
    event: dict[str, Any],
    stage: dict[str, Any],
    payload: dict[str, Any],
    source_endpoint: str,
    page_url: str,
    list_type: str = "fixtures",
) -> Fixture:
    home = _first_team(event.get("T1"))
    away = _first_team(event.get("T2"))
    event_id = _as_text(event.get("Eid"))
    status = normalize_status(event)
    regular_home_score = _regular_time_score(event, home_key="Tr1", regular_key="Tr1OR", status=status)
    regular_away_score = _regular_time_score(event, home_key="Tr2", regular_key="Tr2OR", status=status)
    after_extra_time_home_score = _score_value(event, "Tr1ET")
    after_extra_time_away_score = _score_value(event, "Tr2ET")

    return Fixture(
        sync_state=normalize_sync_state(event, status),
        list_type=list_type,
        competition_id=_as_text(payload.get("CompId") or stage.get("CompId")),
        competition_name=_as_text(payload.get("CompN") or stage.get("CompN") or stage.get("Cnm")),
        competition_country=_as_text(payload.get("CompD") or stage.get("CompD")),
        competition_url_name=_as_text(payload.get("CompUrlName") or stage.get("CompUrlName")),
        category_code=_as_text(payload.get("Ccd") or stage.get("Ccd")),
        category_name=_as_text(payload.get("Cnm") or stage.get("Cnm")),
        category_transliterated_name=_as_text(payload.get("CnmT") or stage.get("CnmT")),
        stage_id=_as_text(stage.get("Sid")),
        stage_name=_as_text(stage.get("Snm") or stage.get("CompST")),
        stage_code=_as_text(stage.get("Scd")),
        event_id=event_id,
        kickoff=parse_livescore_datetime(event.get("Esd")),
        home_team=_as_text(home.get("Nm")),
        away_team=_as_text(away.get("Nm")),
        home_abbr=_as_text(home.get("Abr")),
        away_abbr=_as_text(away.get("Abr")),
        home_team_image=_as_text(home.get("Img")),
        away_team_image=_as_text(away.get("Img")),
        home_team_id=_as_text(home.get("ID")),
        away_team_id=_as_text(away.get("ID")),
        home_score=_score_value(event, "Tr1"),
        away_score=_score_value(event, "Tr2"),
        regular_home_score=regular_home_score,
        regular_away_score=regular_away_score,
        after_extra_time_home_score=after_extra_time_home_score,
        after_extra_time_away_score=after_extra_time_away_score,
        extra_time_home_goals=_score_difference(after_extra_time_home_score, regular_home_score),
        extra_time_away_goals=_score_difference(after_extra_time_away_score, regular_away_score),
        penalty_home_score=_score_value(event, "Trp1"),
        penalty_away_score=_score_value(event, "Trp2"),
        status=status,
        status_raw=_as_text(event.get("Eps")),
        round_info=_as_text(event.get("ErnInf")),
        match_url=build_match_url(page_url, home.get("Nm"), away.get("Nm"), event_id),
        source_endpoint=source_endpoint,
    )


def apply_score_breakdown(fixture: Fixture, details: dict[str, Any]) -> Fixture:
    regular_home_score = _score_value(details, "Tr1OR") or fixture.regular_home_score
    regular_away_score = _score_value(details, "Tr2OR") or fixture.regular_away_score
    after_extra_time_home_score = _score_value(details, "Tr1ET") or fixture.after_extra_time_home_score
    after_extra_time_away_score = _score_value(details, "Tr2ET") or fixture.after_extra_time_away_score
    penalty_home_score = _score_value(details, "Trp1") or fixture.penalty_home_score
    penalty_away_score = _score_value(details, "Trp2") or fixture.penalty_away_score

    return replace(
        fixture,
        regular_home_score=regular_home_score,
        regular_away_score=regular_away_score,
        after_extra_time_home_score=after_extra_time_home_score,
        after_extra_time_away_score=after_extra_time_away_score,
        extra_time_home_goals=_score_difference(after_extra_time_home_score, regular_home_score),
        extra_time_away_goals=_score_difference(after_extra_time_away_score, regular_away_score),
        penalty_home_score=penalty_home_score,
        penalty_away_score=penalty_away_score,
    )


def parse_livescore_datetime(value: Any) -> datetime | None:
    if value in (None, ""):
        return None

    text = str(value)
    try:
        return datetime.strptime(text, "%Y%m%d%H%M%S")
    except ValueError:
        return None


def normalize_status(event: dict[str, Any]) -> str:
    raw_status = _as_text(event.get("Eps"))
    status_id = event.get("Esid")

    if _is_cancelled(raw_status):
        return "Cancelled"
    if _is_postponed(raw_status):
        return "Postponed"
    if raw_status == "NS" or status_id == 1:
        return "Upcoming"
    if raw_status in {"FT", "AET", "AP", "Pen."} or status_id in {6, 7, 11, 12, 13}:
        return "Finished"
    if raw_status in {"HT", "ET"} or raw_status.endswith("'") or status_id == 2:
        return "Live"
    if raw_status:
        return raw_status
    return _as_text(status_id) or "Unknown"


def normalize_sync_state(event: dict[str, Any], status: str) -> str:
    if status == "Finished":
        return "Finalized"
    if status == "Live":
        return "Live"
    if status in {"Cancelled", "Postponed"}:
        return status
    if status == "Upcoming":
        return "Scheduled"
    return status or "Unknown"


def build_match_url(page_url: str, home_team: Any, away_team: Any, event_id: str) -> str:
    competition_url = page_url.rstrip("/")
    for suffix in ("/fixtures", "/results"):
        if competition_url.endswith(suffix):
            competition_url = competition_url[: -len(suffix)]
            break

    slug = f"{_slugify(home_team)}-vs-{_slugify(away_team)}".strip("-")
    if not slug:
        slug = "match"

    return urljoin(competition_url + "/", f"{slug}/{event_id}/")


def _extract_runtime_config(soup: BeautifulSoup) -> dict[str, Any]:
    script = soup.find("script", id="serverToClientVariables")
    if not script or not script.string:
        return {}

    match = re.search(r"window\.__PUBLIC_RUNTIME_CONFIG__\s*=\s*(\{.*?\})\s*;?\s*$", script.string, re.S)
    if not match:
        return {}

    return json.loads(match.group(1))


def _extract_next_data(soup: BeautifulSoup) -> dict[str, Any]:
    script = soup.find("script", id="__NEXT_DATA__")
    if not script or not script.string:
        raise ValueError("Could not find Next.js __NEXT_DATA__ script on the page.")

    return json.loads(script.string)


def _first_section_value(initial_data: dict[str, Any], key: str) -> Any:
    sections = initial_data.get("sections") or []
    if not sections:
        return None
    return sections[0].get(key)


def _first_team(value: Any) -> dict[str, Any]:
    if isinstance(value, list) and value and isinstance(value[0], dict):
        return value[0]
    return {}


def _score_value(event: dict[str, Any], key: str) -> str:
    value = event.get(key)
    if value is None:
        return ""
    return str(value)


def _regular_time_score(event: dict[str, Any], home_key: str, regular_key: str, status: str) -> str:
    regular_score = _score_value(event, regular_key)
    if regular_score:
        return regular_score
    if status == "Finished" and not _score_value(event, "Tr1ET") and not _score_value(event, "Tr2ET"):
        return _score_value(event, home_key)
    return ""


def _score_difference(later_score: str, earlier_score: str) -> str:
    if later_score == "" or earlier_score == "":
        return ""

    try:
        return str(int(later_score) - int(earlier_score))
    except ValueError:
        return ""


def _needs_score_breakdown_enrichment(fixture: Fixture) -> bool:
    if not fixture.event_id or fixture.status != "Finished":
        return False
    return fixture.regular_home_score == "" or fixture.regular_away_score == ""


def _is_cancelled(raw_status: str) -> bool:
    return raw_status.upper() in {"CANC", "CAN", "CANCELLED", "CANCELED", "ABD", "ABAN"}


def _is_postponed(raw_status: str) -> bool:
    return raw_status.upper() in {"POSTP", "POSTP.", "PPD", "PST", "POSTPONED", "SUSP"}


def _as_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value)


def _slugify(value: Any) -> str:
    text = unicodedata.normalize("NFKD", _as_text(value))
    text = text.encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower())
    return text.strip("-")
