from datetime import datetime

from livescore_scraper.client import parse_compact_payload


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
