# SupportLens | CRM satisfaction analytics

A support team lead sees satisfaction drop. Which conversations deserve a quality review, and how many users actually answered the survey? SupportLens connects the headline score to survey coverage, weekly trends and individual low-rated tickets. The included dataset contains 896 fictional closed tickets across live chat, email and web tickets.

[![SupportLens checks](https://github.com/yasamanyord/AI_Engineering_Portfolio/actions/workflows/supportlens.yml/badge.svg)](https://github.com/yasamanyord/AI_Engineering_Portfolio/actions/workflows/supportlens.yml)

![Running CRM dashboard with survey participation, weekly satisfaction and topic drill-down](docs/dashboard.jpg)

## Try the case study

1. Open the dashboard with its default 28-day window. Of 224 closed tickets, 209 received an invitation, 124 returned a rating and 88 were positive. That gives **71.0% CSAT** and **59.3% survey response**. In the preceding 28 days, 110 of 132 respondents were satisfied. The change is **−12.4 percentage points**, calculated before rounding.
2. Select **Payment status** in the topic table. It accounts for **19 of the 25 low ratings**. Seven of its 30 respondents were satisfied. The review queue shows ratings, resolution times, reopened cases and available feedback.
3. Filter to **Email** to narrow the investigation. Compare the number of invitations with the number of replies before drawing conclusions. A small asterisk identifies topics with fewer than ten ratings.
4. A team lead could use this evidence to test scheduled payment-status updates. Track the next cohort's CSAT, survey response rate, reopen rate and number of payment follow-ups together. The fixture deliberately models payment delays and repeat contacts. A real team would need independent observations to establish whether a change improved satisfaction.

## Run locally

Requires Python 3.11 or newer. From this project directory on Windows, double-click **run_demo.bat**. It installs the dependencies in a local virtual environment and prints the dashboard address. On macOS or Linux:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn supportlens.api:app --host 127.0.0.1 --port 8013
```

Open [the local dashboard](http://127.0.0.1:8013). The demo requires no CRM account or API key. To run the container instead:

```bash
docker build -t supportlens .
docker run --rm -p 127.0.0.1:8013:8000 supportlens
```

## Metrics and assumptions

| Measure | Definition |
| --- | --- |
| Customer satisfaction (CSAT) | Ratings of 4 or 5 divided by all returned ratings on the 1–5 scale. A 3 counts in the denominator. |
| Survey response | Returned ratings divided by tickets sent a survey invitation. |
| Survey invitations | Invited tickets divided by all closed tickets in the selection. |
| Low rating | A rating of 1 or 2. Queue order uses lowest rating first, reopened first, longest resolution, then ticket ID. |
| Time window | 14, 28 or 56 calendar days ending on the last closed date in the loaded dataset. Filters preserve this anchor. Weekly points describe seven-day blocks within the selected window. |
| Comparison | Same filters over the immediately preceding equal-length window. An empty denominator displays a dash. The comparison is withheld if the file starts too late or either cohort has no responses. |

Scores describe respondents. Changes in who was invited or who chose to reply can change the score. Counts beside the metrics expose the sample sizes. The ten-rating marker is a review heuristic. Ticket counts and survey ratings alone cannot establish cause or agent performance.

## Use a local CRM export

Export the fictional dataset first to get a working template. The command creates a new file and refuses to overwrite an existing one.

```bash
python -m supportlens.data sample.csv
```

For another compatible CSV, set `SUPPORTLENS_CSV` to its path before starting the server. On PowerShell use `$env:SUPPORTLENS_CSV = "C:\data\tickets.csv"`. On macOS or Linux use `export SUPPORTLENS_CSV=/path/to/tickets.csv`. Restart after replacing the file. The interface labels this source **Local CSV**.

| Required columns in order | Accepted values |
| --- | --- |
| `ticket_id`, `closed_on` | Unique pseudonymous ticket ID and closing date, e.g. 2026-11-29. |
| `channel`, `topic` | Nonempty labels using consistent spelling. |
| `surveyed`, `rating` | Invitation flag 0 or 1. Leave an unanswered rating blank. A rating must be 1–5 and requires an invitation. |
| `first_reply_min`, `resolution_min` | Whole minutes from opening. First reply must fall between zero and resolution. |
| `reopened`, `feedback` | Reopen flag 0 or 1, plus an optional survey comment. |

Use one row per closed ticket and one final survey response per ticket. The date represents the ticket's closing cohort. Later-arriving ratings can revise that cohort. Use de-identified comments and bind the local service to loopback. The app serves the loaded export to anyone who can reach the process.

## Architecture and verification

CSV validation or seed-42 fixture generation produces an in-memory ticket list at startup. The analytics module computes both periods from this snapshot. FastAPI exposes read-only JSON, and a dependency-free browser interface renders it. Reloading the service refreshes the snapshot. This version targets small exports that fit in memory.

| Endpoint | Purpose |
| --- | --- |
| `GET /api/options` | Source label, channels and topics observed in the data |
| `GET /api/report?days=28&topic=Payment%20status&page=1` | Current and previous metrics, weekly points, topic groups and a five-ticket QA page |
| `GET /health` | Confirms the service started with a valid snapshot |
| `GET /openapi.json` | API contract |

```bash
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
python -m playwright install chromium
python tests/browser_smoke.py
```

The tests cover all three denominators, missing ratings, window boundaries, sample flags, queue ordering, CSV validation and API filters. The browser test exercises the actual service at desktop and mobile widths. GitHub Actions also builds and starts the Docker image and verifies the default report totals.

[Analytics implementation](supportlens/analytics.py) · [Data contract and generator](supportlens/data.py) · [Regression tests](tests/test_supportlens.py) · [Browser walkthrough](tests/browser_smoke.py)
