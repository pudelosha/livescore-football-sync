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
```

Default output:

```text
data/livescore_world_cup_2026_fixtures.xlsx
```

Useful options:

```powershell
python scrape_results.py --output data/world_cup.xlsx
python scrape_results.py --limit 20
python scrape_results.py --timezone-offset 0
python scrape_results.py --insecure
```

Use `--insecure` only if local Python TLS verification cannot validate the LiveScore certificate. The project includes `truststore` so normal runs can use the Windows certificate store.

## Page Structure Notes

Target page:

https://www.livescore.com/en/football/international/world-cup-2026/fixtures/

LiveScore is a Next.js app. The useful structure is:

- `script#serverToClientVariables` contains `window.__PUBLIC_RUNTIME_CONFIG__`, including `PUBLIC_API_URL`.
- `script#__NEXT_DATA__` contains `props.pageProps`, including `competitionId` and limited server-rendered fixture data.
- The fixture tiles are rendered from structured event objects, not stable readable CSS classes.
- The public API used by the page for this competition is:

```text
{PUBLIC_API_URL}/v1/api/app/competition/{competitionId}/fixtures-w/{timezoneOffset}?limit={limit}&locale={locale}
```

For the current target page, the competition id is `734`. With `limit=20`, LiveScore returns 16 fixture events across R16, QF, SF, Third Place Play-Off, and Final.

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
