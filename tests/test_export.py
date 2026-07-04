from datetime import datetime

from openpyxl import load_workbook

from livescore_scraper.export import upsert_fixtures_xlsx
from livescore_scraper.models import Fixture


def test_upsert_fixtures_xlsx_inserts_updates_and_keeps_existing_rows(tmp_path):
    output_path = tmp_path / "matches.xlsx"
    first = _fixture(event_id="1", home_score="", away_score="", status="Upcoming", raw_status="NS")
    first_result = upsert_fixtures_xlsx([first], output_path)

    assert first_result.inserted == 1
    assert first_result.updated == 0
    assert first_result.total == 1

    changed = _fixture(event_id="1", home_score="2", away_score="1", status="Finished", raw_status="FT")
    new = _fixture(event_id="2", home_team="Canada", away_team="Morocco")
    second_result = upsert_fixtures_xlsx([changed, new], output_path)

    assert second_result.inserted == 1
    assert second_result.updated == 1
    assert second_result.total == 2

    workbook = load_workbook(output_path, read_only=True, data_only=True)
    assert workbook.sheetnames == ["Tournament", "Teams", "Matches"]
    rows = list(workbook["Matches"].iter_rows(values_only=True))
    headers = rows[0]
    event_id_index = headers.index("Event ID")
    home_score_index = headers.index("Home Score")
    status_index = headers.index("Status")

    row_by_event_id = {str(row[event_id_index]): row for row in rows[1:]}
    assert row_by_event_id["1"][home_score_index] == "2"
    assert row_by_event_id["1"][status_index] == "Finished"
    assert "2" in row_by_event_id


def _fixture(
    event_id: str,
    home_team: str = "Paraguay",
    away_team: str = "France",
    home_score: str = "",
    away_score: str = "",
    status: str = "Upcoming",
    raw_status: str = "NS",
) -> Fixture:
    return Fixture(
        sync_state="Finalized" if status == "Finished" else "Scheduled",
        list_type="fixtures",
        competition_id="734",
        competition_name="World Cup",
        competition_country="International",
        competition_url_name="world-cup-2026",
        category_code="world-cup-2026",
        category_name="World Cup 2026",
        category_transliterated_name="world-cup-2026",
        stage_id="19985",
        stage_name="R16",
        stage_code="round-of-16",
        event_id=event_id,
        kickoff=datetime(2026, 7, 4, 21, 0),
        home_team=home_team,
        away_team=away_team,
        home_abbr="HOM",
        away_abbr="AWY",
        home_team_image="home.png",
        away_team_image="away.png",
        home_team_id="1",
        away_team_id="2",
        home_score=home_score,
        away_score=away_score,
        regular_home_score=home_score if status == "Finished" else "",
        regular_away_score=away_score if status == "Finished" else "",
        after_extra_time_home_score="",
        after_extra_time_away_score="",
        extra_time_home_goals="",
        extra_time_away_goals="",
        penalty_home_score="",
        penalty_away_score="",
        status=status,
        status_raw=raw_status,
        round_info="1/8",
        match_url=f"https://www.livescore.com/match/{event_id}/",
        source_endpoint="https://example.test/source",
    )
