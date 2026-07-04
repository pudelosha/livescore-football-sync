from datetime import datetime

from livescore_scraper.client import build_page_url, normalize_competition_url, parse_compact_payload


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
    assert fixture.match_url.endswith("/colombia-vs-ghana/1691882/")
