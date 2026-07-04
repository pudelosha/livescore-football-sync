from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

from openpyxl import Workbook
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from livescore_scraper.models import Fixture


MATCH_HEADERS = [
    "Sync State",
    "List Type",
    "Competition ID",
    "Competition",
    "Competition Type",
    "Competition Code",
    "Category Code",
    "Category Name",
    "Category Transliterated Name",
    "Stage",
    "Stage Code",
    "Event ID",
    "Date",
    "Time",
    "Home Team",
    "Home Team ID",
    "Home Team Abbr",
    "Home Team Image",
    "Away Team",
    "Away Team ID",
    "Away Team Abbr",
    "Away Team Image",
    "Home Score",
    "Away Score",
    "Regular Time Home",
    "Regular Time Away",
    "After Extra Time Home",
    "After Extra Time Away",
    "Extra Time Home Goals",
    "Extra Time Away Goals",
    "Penalty Home",
    "Penalty Away",
    "Status",
    "Raw Status",
    "Round Info",
    "Match URL",
    "Source Endpoint",
]

HEADERS = MATCH_HEADERS

TOURNAMENT_HEADERS = [
    "Competition ID",
    "Tournament Name",
    "Competition Type",
    "Competition Code",
    "Category Code",
    "Category Name",
    "Category Transliterated Name",
    "Source Endpoint",
]

TEAM_HEADERS = [
    "Team ID",
    "Team Name",
    "Abbr",
    "Image",
    "Competition ID",
    "Competition",
]

PRESERVE_IF_INCOMING_EMPTY = {
    "Regular Time Home",
    "Regular Time Away",
    "After Extra Time Home",
    "After Extra Time Away",
    "Extra Time Home Goals",
    "Extra Time Away Goals",
    "Penalty Home",
    "Penalty Away",
}


class UpsertResult(NamedTuple):
    inserted: int
    updated: int
    unchanged: int
    total: int


def write_fixtures_xlsx(fixtures: list[Fixture], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    records = [_fixture_record(fixture) for fixture in fixtures]
    workbook = _build_workbook_from_records(records)
    workbook.save(output_path)


def upsert_fixtures_xlsx(fixtures: list[Fixture], output_path: Path) -> UpsertResult:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    records = _read_existing_records(output_path)
    inserted = 0
    updated = 0
    unchanged = 0

    for fixture in fixtures:
        incoming = _fixture_record(fixture)
        event_id = incoming["Event ID"]
        current = records.get(event_id)

        if current is None:
            records[event_id] = incoming
            inserted += 1
        elif _normalized_record(current) != _normalized_record(_merge_record(current, incoming)):
            records[event_id] = _merge_record(current, incoming)
            updated += 1
        else:
            unchanged += 1

    ordered_records = sorted(records.values(), key=_record_sort_key)
    _write_records_xlsx(ordered_records, output_path)

    return UpsertResult(inserted=inserted, updated=updated, unchanged=unchanged, total=len(records))


def _fixture_record(fixture: Fixture) -> dict[str, object]:
    kickoff_date = fixture.kickoff.date().isoformat() if fixture.kickoff else ""
    kickoff_time = fixture.kickoff.strftime("%H:%M") if fixture.kickoff else ""

    return dict(
        zip(
            HEADERS,
            [
                fixture.sync_state,
                fixture.list_type,
                fixture.competition_id,
                fixture.competition_name,
                fixture.competition_country,
                fixture.competition_url_name,
                fixture.category_code,
                fixture.category_name,
                fixture.category_transliterated_name,
                fixture.stage_name,
                fixture.stage_code,
                fixture.event_id,
                kickoff_date,
                kickoff_time,
                fixture.home_team,
                fixture.home_team_id,
                fixture.home_abbr,
                fixture.home_team_image,
                fixture.away_team,
                fixture.away_team_id,
                fixture.away_abbr,
                fixture.away_team_image,
                fixture.home_score,
                fixture.away_score,
                fixture.regular_home_score,
                fixture.regular_away_score,
                fixture.after_extra_time_home_score,
                fixture.after_extra_time_away_score,
                fixture.extra_time_home_goals,
                fixture.extra_time_away_goals,
                fixture.penalty_home_score,
                fixture.penalty_away_score,
                fixture.status,
                fixture.status_raw,
                fixture.round_info,
                fixture.match_url,
                fixture.source_endpoint,
            ],
        )
    )


def _fixture_row(fixture: Fixture) -> list[object]:
    record = _fixture_record(fixture)
    return [record[header] for header in HEADERS]


def _read_existing_records(output_path: Path) -> dict[str, dict[str, object]]:
    if not output_path.exists():
        return {}

    workbook = load_workbook(output_path, read_only=True, data_only=True)
    worksheet = workbook["Matches"] if "Matches" in workbook.sheetnames else workbook.active
    rows = list(worksheet.iter_rows(values_only=True))
    if not rows:
        return {}

    headers = ["" if value is None else str(value) for value in rows[0]]
    records: dict[str, dict[str, object]] = {}
    for row in rows[1:]:
        raw_record = {
            header: _cell_value(row[index]) if index < len(row) else ""
            for index, header in enumerate(headers)
            if header
        }
        event_id = str(raw_record.get("Event ID", "")).strip()
        if not event_id:
            continue

        record = {header: raw_record.get(header, "") for header in HEADERS}
        if not record["Sync State"]:
            record["Sync State"] = _sync_state_from_legacy_record(record)
        if not record["List Type"]:
            record["List Type"] = "fixtures"
        records[event_id] = record

    return records


def read_match_records(output_path: Path) -> dict[str, dict[str, object]]:
    return _read_existing_records(output_path)


def _write_records_xlsx(records: list[dict[str, object]], output_path: Path) -> None:
    workbook = _build_workbook_from_records(records)
    workbook.save(output_path)


def _build_workbook_from_records(records: list[dict[str, object]]) -> Workbook:
    workbook = Workbook()
    tournament_sheet = workbook.active
    tournament_sheet.title = "Tournament"
    teams_sheet = workbook.create_sheet("Teams")
    matches_sheet = workbook.create_sheet("Matches")

    _write_tournament_sheet(tournament_sheet, records)
    _write_teams_sheet(teams_sheet, records)
    _write_matches_sheet(matches_sheet, records)

    return workbook


def _write_tournament_sheet(worksheet, records: list[dict[str, object]]) -> None:
    worksheet.append(TOURNAMENT_HEADERS)
    for record in _tournament_records(records):
        worksheet.append([record.get(header, "") for header in TOURNAMENT_HEADERS])
    _finish_sheet(worksheet)


def _write_teams_sheet(worksheet, records: list[dict[str, object]]) -> None:
    worksheet.append(TEAM_HEADERS)
    for record in _team_records(records):
        worksheet.append([record.get(header, "") for header in TEAM_HEADERS])
    _finish_sheet(worksheet)


def _write_matches_sheet(worksheet, records: list[dict[str, object]]) -> None:
    worksheet.append(HEADERS)
    for record in records:
        worksheet.append([record.get(header, "") for header in HEADERS])
    _finish_sheet(worksheet)


def _finish_sheet(worksheet) -> None:
    _format_header(worksheet)
    _autosize_columns(worksheet)
    worksheet.freeze_panes = "A2"
    worksheet.auto_filter.ref = worksheet.dimensions


def _tournament_records(records: list[dict[str, object]]) -> list[dict[str, object]]:
    tournaments: dict[str, dict[str, object]] = {}
    for record in records:
        competition_id = str(record.get("Competition ID", "") or "")
        if not competition_id:
            continue
        tournament = {
            "Competition ID": competition_id,
            "Tournament Name": _tournament_name(record),
            "Competition Type": record.get("Competition Type", ""),
            "Competition Code": record.get("Competition Code", ""),
            "Category Code": record.get("Category Code", ""),
            "Category Name": record.get("Category Name", ""),
            "Category Transliterated Name": record.get("Category Transliterated Name", ""),
            "Source Endpoint": record.get("Source Endpoint", ""),
        }
        existing = tournaments.get(competition_id)
        if existing is None or _is_preferred_tournament_record(existing, tournament):
            tournaments[competition_id] = tournament
    return sorted(tournaments.values(), key=lambda record: str(record.get("Competition ID", "")))


def _is_preferred_tournament_record(existing: dict[str, object], incoming: dict[str, object]) -> bool:
    existing_source = str(existing.get("Source Endpoint", ""))
    incoming_source = str(incoming.get("Source Endpoint", ""))
    return "fixtures-w" in incoming_source and "fixtures-w" not in existing_source


def _tournament_name(record: dict[str, object]) -> object:
    category_name = record.get("Category Name", "")
    competition_type = record.get("Competition Type", "")
    competition = record.get("Competition", "")
    if category_name and category_name != competition_type:
        return category_name
    return competition or category_name


def _team_records(records: list[dict[str, object]]) -> list[dict[str, object]]:
    teams: dict[str, dict[str, object]] = {}
    for record in records:
        for side in ("Home", "Away"):
            team_id = str(record.get(f"{side} Team ID", "") or "")
            team_name = str(record.get(f"{side} Team", "") or "")
            if not team_id and not team_name:
                continue
            key = team_id or team_name
            if key in teams:
                continue
            teams[key] = {
                "Team ID": team_id,
                "Team Name": team_name,
                "Abbr": record.get(f"{side} Team Abbr", ""),
                "Image": record.get(f"{side} Team Image", ""),
                "Competition ID": record.get("Competition ID", ""),
                "Competition": record.get("Competition", ""),
            }
    return sorted(teams.values(), key=lambda record: (str(record.get("Team Name", "")), str(record.get("Team ID", ""))))


def _normalized_record(record: dict[str, object]) -> dict[str, str]:
    return {header: str(record.get(header, "") or "") for header in HEADERS}


def _merge_record(current: dict[str, object], incoming: dict[str, object]) -> dict[str, object]:
    merged = dict(incoming)
    for header in PRESERVE_IF_INCOMING_EMPTY:
        if not merged.get(header) and current.get(header):
            merged[header] = current[header]
    return merged


def _sync_state_from_legacy_record(record: dict[str, object]) -> str:
    status = str(record.get("Status", "") or "")
    if status == "Finished":
        return "Finalized"
    if status == "Live":
        return "Live"
    if status == "Upcoming":
        return "Scheduled"
    return status or "Unknown"


def _record_sort_key(record: dict[str, object]) -> tuple[str, str, str]:
    return (
        str(record.get("Date", "") or "9999-12-31"),
        str(record.get("Time", "") or "99:99"),
        str(record.get("Event ID", "") or ""),
    )


def _cell_value(value: object) -> object:
    if value is None:
        return ""
    return value


def _format_header(worksheet) -> None:
    fill = PatternFill("solid", fgColor="1F4E78")
    font = Font(color="FFFFFF", bold=True)
    for cell in worksheet[1]:
        cell.fill = fill
        cell.font = font


def _autosize_columns(worksheet) -> None:
    for column_cells in worksheet.columns:
        max_length = 0
        column_letter = get_column_letter(column_cells[0].column)
        for cell in column_cells:
            value = "" if cell.value is None else str(cell.value)
            max_length = max(max_length, len(value))

        worksheet.column_dimensions[column_letter].width = min(max(max_length + 2, 10), 80)
