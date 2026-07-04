from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Fixture:
    sync_state: str
    list_type: str
    competition_id: str
    competition_name: str
    competition_country: str
    competition_url_name: str
    category_code: str
    category_name: str
    category_transliterated_name: str
    stage_id: str
    stage_name: str
    stage_code: str
    event_id: str
    kickoff: datetime | None
    home_team: str
    away_team: str
    home_abbr: str
    away_abbr: str
    home_team_image: str
    away_team_image: str
    home_team_id: str
    away_team_id: str
    home_score: str
    away_score: str
    regular_home_score: str
    regular_away_score: str
    after_extra_time_home_score: str
    after_extra_time_away_score: str
    extra_time_home_goals: str
    extra_time_away_goals: str
    penalty_home_score: str
    penalty_away_score: str
    status: str
    status_raw: str
    round_info: str
    match_url: str
    source_endpoint: str
