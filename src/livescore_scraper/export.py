from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from livescore_scraper.models import Fixture


HEADERS = [
    "Competition",
    "Stage",
    "Stage Code",
    "Event ID",
    "Date",
    "Time",
    "Home Team",
    "Away Team",
    "Home Score",
    "Away Score",
    "Penalty Home",
    "Penalty Away",
    "Status",
    "Raw Status",
    "Round Info",
    "Match URL",
    "Source Endpoint",
]


def write_fixtures_xlsx(fixtures: list[Fixture], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "LiveScore Fixtures"

    worksheet.append(HEADERS)
    for fixture in fixtures:
        worksheet.append(_fixture_row(fixture))

    _format_header(worksheet)
    _autosize_columns(worksheet)
    worksheet.freeze_panes = "A2"
    worksheet.auto_filter.ref = worksheet.dimensions

    workbook.save(output_path)


def _fixture_row(fixture: Fixture) -> list[object]:
    kickoff_date = fixture.kickoff.date().isoformat() if fixture.kickoff else ""
    kickoff_time = fixture.kickoff.strftime("%H:%M") if fixture.kickoff else ""

    return [
        fixture.competition_name,
        fixture.stage_name,
        fixture.stage_code,
        fixture.event_id,
        kickoff_date,
        kickoff_time,
        fixture.home_team,
        fixture.away_team,
        fixture.home_score,
        fixture.away_score,
        fixture.penalty_home_score,
        fixture.penalty_away_score,
        fixture.status,
        fixture.status_raw,
        fixture.round_info,
        fixture.match_url,
        fixture.source_endpoint,
    ]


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
