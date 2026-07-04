# Football Results Webscraper

Python project for scraping LiveScore World Cup 2026 football fixtures/results and exporting them to XLSX.

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

## Run

```powershell
python scrape_results.py
python scrape_results.py "https://www.livescore.com/en/football/international/world-cup-2026/"
```

Dedicated scripts:

```powershell
python schedule_sync.py
python live_sync.py
python finalize_sync.py
python results_sync.py
python parent_sync.py
```

Default output:

```text
data/livescore_world_cup_2026_fixtures.xlsx
```

Workbook tabs:

- `Tournament`: one row per competition, including competition id, tournament name, type, and code values from the LiveScore competition API.
- `Teams`: unique teams/placeholders found in the synced tournament matches.
- `Matches`: match-level schedule, live status, results, regular-time, extra-time, and penalties.

Useful options:

```powershell
python scrape_results.py --output data/world_cup.xlsx
python scrape_results.py --mode schedule
python scrape_results.py --mode live
python scrape_results.py --mode finalize
python scrape_results.py --mode results
python scrape_results.py --limit 500
python scrape_results.py --timezone-offset 0
python scrape_results.py --insecure
python live_sync.py --loop
python finalize_sync.py --loop --interval-seconds 60
python schedule_sync.py --loop --max-runs 1
python parent_sync.py --duration-hours 8
```

Use `--insecure` only if local Python TLS verification cannot validate the LiveScore certificate. The project includes `truststore` so normal runs can use the Windows certificate store.

Each run syncs the workbook instead of replacing it blindly:

- New `Event ID` values are inserted.
- Existing `Event ID` rows are updated when score, status, team, stage, URL, or source details change.
- Existing rows not returned by the latest LiveScore scrape are kept.

Suggested service modes:

- `schedule_sync.py`: hourly tournament workbook sync. Calls competition `/fixtures/` plus `/results/` to build/update the backend-like workbook tabs, including active fixtures, completed-match teams, eliminated teams, and unknown teams that later become known. It does not call individual incident endpoints.
- `live_sync.py`: frequent live sync. Also calls only the competition `/fixtures/` endpoint, so it updates all live matches for the competition without one request per match.
- `finalize_sync.py`: frequent closing sync. Calls competition `/fixtures/` and `/results/`; when a due match disappears from fixtures, results data can finalize it. Individual `/incidents/soccer/{eventId}` calls are only used when finished matches need regular-time / extra-time / penalty breakdown and are skipped once that detail already exists locally.
- `results_sync.py`: results-only safety sync, useful for a daily reconciliation job.

Each dedicated script is one-shot by default. Add `--loop` to run it like a simple hosted service. Default loop intervals are:

- `schedule_sync.py`: 3600 seconds.
- `live_sync.py`: 60 seconds.
- `finalize_sync.py`: 60 seconds.
- `results_sync.py`: 86400 seconds.

Parent service runner:

- `parent_sync.py`: runs `schedule`, `live`, `finalize`, and `results` sequentially in one process using the default intervals above.
- It checks whether the XLSX workbook is writable before each cycle, so the scripts do not compete with Excel or each other.
- It is the recommended local overnight runner.

Examples:

```powershell
.\.venv\Scripts\python.exe .\parent_sync.py --duration-hours 8
.\.venv\Scripts\python.exe .\parent_sync.py "https://www.livescore.com/en/football/england/premier-league/" --output ".\data\livescore_premier_league.xlsx" --duration-hours 8
.\.venv\Scripts\python.exe .\parent_sync.py --no-immediate-results
```

Workbook states:

- `Scheduled`: match has not started.
- `Live`: match is in progress.
- `Finalized`: finished match has been processed.
- `Postponed` / `Cancelled`: used when LiveScore exposes those statuses.

## Page Structure Notes

Target competition:

https://www.livescore.com/en/football/international/world-cup-2026/

The script derives both pages from that base URL:

- `/fixtures/` for live and scheduled matches.
- `/results/` for completed matches.

LiveScore is a Next.js app. The useful structure is:

- `script#serverToClientVariables` contains `window.__PUBLIC_RUNTIME_CONFIG__`, including `PUBLIC_API_URL`.
- `script#__NEXT_DATA__` contains `props.pageProps`, including `competitionId` and limited server-rendered fixture data.
- The match tiles are rendered from structured event objects, not stable readable CSS classes.
- The public API used by the pages for this competition is:

```text
{PUBLIC_API_URL}/v1/api/app/competition/{competitionId}/fixtures-w/{timezoneOffset}?limit={limit}&locale={locale}
{PUBLIC_API_URL}/v1/api/app/competition/{competitionId}/results-w/{timezoneOffset}?limit={limit}&locale={locale}
{PUBLIC_API_URL}/v1/api/app/incidents/soccer/{eventId}?locale={locale}
```

For the current target page, the competition id is `734`. The default `limit=500` is intentionally high enough to collect full league seasons such as the 380-match Premier League schedule.

The incidents endpoint is used when a finished match needs a score breakdown:

- `Tr1`, `Tr2`: final score, excluding penalty shootout goals.
- `Tr1OR`, `Tr2OR`: regular-time score after 90 minutes.
- `Tr1ET`, `Tr2ET`: score after extra time.
- `Trp1`, `Trp2`: penalty shootout score.

Important JSON fields:

- `Stages[]`: competition stage groups.
- `Stages[].Events[]`: match/event rows.
- `T1[0].Nm`, `T2[0].Nm`: home and away team names.
- `Tr1`, `Tr2`: home and away scores when available.
- `Esd`: kickoff datetime in `YYYYMMDDHHMMSS` format.
- `Eps`: displayed match status/time, for example `NS`, `37'`, `FT`.
- `Eid`: LiveScore event id.

## Tests

```powershell
pytest
```
