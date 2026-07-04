from datetime import datetime

from livescore_scraper.client import (
    apply_score_breakdown,
    build_page_url,
    normalize_competition_url,
    parse_compact_payload,
)


def test_build_page_url_accepts_base_fixtures_or_results_urls():
    base = "https://www.livescore.com/en/football/international/world-cup-2026/"

    assert normalize_competition_url(base + "fixtures/") == base
    assert normalize_competition_url(base + "results/") == base
    assert build_page_url(base, "fixtures") == base + "fixtures/"
    assert build_page_url(base, "results") == base + "results/"


def test_parse_compact_payload_normalizes_fixture_rows():
    payload = {
        "CompN": "World Cup",
        "CompId": "734",
        "CompD": "International",
        "Stages": [
            {
                "Sid": "19985",
                "Snm": "R16",
                "Scd": "round-of-16",
                "Events": [
                    {
                        "Eid": "1417902",
                        "T1": [{"Nm": "Canada", "ID": "335", "Abr": "CAN"}],
                        "T2": [{"Nm": "Morocco", "ID": "9111", "Abr": "MAR"}],
                        "Tr1": "0",
                        "Tr2": "0",
                        "Eps": "37'",
                        "Esid": 2,
                        "ErnInf": "1/8",
                        "Esd": 20260704170000,
                    }
                ],
            }
        ],
    }

    fixtures = parse_compact_payload(
        payload,
        source_endpoint="https://example.test/api",
        page_url="https://www.livescore.com/en/football/international/world-cup-2026/fixtures/",
    )

    assert len(fixtures) == 1
    fixture = fixtures[0]
    assert fixture.list_type == "fixtures"
    assert fixture.competition_id == "734"
    assert fixture.stage_name == "R16"
    assert fixture.event_id == "1417902"
    assert fixture.kickoff == datetime(2026, 7, 4, 17, 0)
    assert fixture.home_team == "Canada"
    assert fixture.away_team == "Morocco"
    assert fixture.home_score == "0"
    assert fixture.away_score == "0"
    assert fixture.regular_home_score == ""
    assert fixture.regular_away_score == ""
    assert fixture.status == "Live"
    assert fixture.match_url.endswith("/canada-vs-morocco/1417902/")


def test_parse_results_payload_marks_completed_rows():
    payload = {
        "CompN": "World Cup",
        "CompId": "734",
        "CompD": "International",
        "Stages": [
            {
                "Sid": "23864",
                "Snm": "R32",
                "Scd": "round-of-32",
                "Events": [
                    {
                        "Eid": "1691882",
                        "T1": [{"Nm": "Colombia", "ID": "8974", "Abr": "COL"}],
                        "T2": [{"Nm": "Ghana", "ID": "9116", "Abr": "GHA"}],
                        "Tr1": "1",
                        "Tr2": "0",
                        "Eps": "FT",
                        "Esid": 6,
                        "ErnInf": "1/16",
                        "Esd": 20260704013000,
                    }
                ],
            }
        ],
    }

    fixtures = parse_compact_payload(
        payload,
        source_endpoint="https://example.test/results",
        page_url="https://www.livescore.com/en/football/international/world-cup-2026/results/",
        list_type="results",
    )

    fixture = fixtures[0]
    assert fixture.list_type == "results"
    assert fixture.status == "Finished"
    assert fixture.home_score == "1"
    assert fixture.away_score == "0"
    assert fixture.regular_home_score == "1"
    assert fixture.regular_away_score == "0"
    assert fixture.match_url.endswith("/colombia-vs-ghana/1691882/")


def test_apply_score_breakdown_handles_extra_time_result():
    payload = {
        "CompN": "World Cup",
        "CompId": "734",
        "Stages": [
            {
                "Sid": "23864",
                "Snm": "R32",
                "Events": [
                    {
                        "Eid": "1691880",
                        "T1": [{"Nm": "Argentina"}],
                        "T2": [{"Nm": "Cape Verde"}],
                        "Tr1": "3",
                        "Tr2": "2",
                        "Tr1ET": "3",
                        "Tr2ET": "2",
                        "Eps": "AET",
                        "Esid": 11,
                    }
                ],
            }
        ],
    }
    fixture = parse_compact_payload(payload, "https://example.test/results", "https://example.test/results/")[0]

    enriched = apply_score_breakdown(fixture, {"Tr1OR": "1", "Tr2OR": "1", "Tr1ET": "3", "Tr2ET": "2"})

    assert enriched.regular_home_score == "1"
    assert enriched.regular_away_score == "1"
    assert enriched.after_extra_time_home_score == "3"
    assert enriched.after_extra_time_away_score == "2"
    assert enriched.extra_time_home_goals == "2"
    assert enriched.extra_time_away_goals == "1"


def test_apply_score_breakdown_handles_penalties_after_extra_time():
    payload = {
        "CompN": "World Cup",
        "CompId": "734",
        "Stages": [
            {
                "Sid": "23864",
                "Snm": "R32",
                "Events": [
                    {
                        "Eid": "1691881",
                        "T1": [{"Nm": "Australia"}],
                        "T2": [{"Nm": "Egypt"}],
                        "Tr1": "1",
                        "Tr2": "1",
                        "Tr1ET": "1",
                        "Tr2ET": "1",
                        "Trp1": "2",
                        "Trp2": "4",
                        "Eps": "AP",
                        "Esid": 13,
                    }
                ],
            }
        ],
    }
    fixture = parse_compact_payload(payload, "https://example.test/results", "https://example.test/results/")[0]

    enriched = apply_score_breakdown(
        fixture,
        {"Tr1OR": "1", "Tr2OR": "1", "Tr1ET": "1", "Tr2ET": "1", "Trp1": "2", "Trp2": "4"},
    )

    assert enriched.regular_home_score == "1"
    assert enriched.regular_away_score == "1"
    assert enriched.after_extra_time_home_score == "1"
    assert enriched.after_extra_time_away_score == "1"
    assert enriched.extra_time_home_goals == "0"
    assert enriched.extra_time_away_goals == "0"
    assert enriched.penalty_home_score == "2"
    assert enriched.penalty_away_score == "4"
