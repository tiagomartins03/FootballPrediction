# ⚽ FootballPrediction — Premier League Match Outcome Prediction

[![CI](https://github.com/tiagomartins03/FootballPrediction/actions/workflows/ci.yml/badge.svg)](https://github.com/tiagomartins03/FootballPrediction/actions/workflows/ci.yml)

End-to-end data engineering + ML project that predicts **Premier League** match outcomes
(home win / draw / away win) and benchmarks the model against bookmaker odds.

Built as a portfolio project to showcase production-grade data engineering:
**Docker · Airflow · PySpark · dbt · Python ML · Terraform (AWS) · dev/qa/prd · CI/CD · observability · governance**.

---

## Architecture

```mermaid
flowchart LR
    subgraph Sources
        A[football-data.co.uk<br/>results + stats + odds]
        B[football-data.co.uk<br/>upcoming fixtures]
    end
    subgraph Orchestration[Airflow]
        I[ingest] --> Q[freshness / schema checks]
        Q --> S[PySpark<br/>bronze → silver]
        S --> E[Elo ratings]
        E --> D[dbt build<br/>silver → gold + tests]
        D --> T[train + evaluate]
        T --> P[predict next round]
    end
    A --> I
    B --> I
    subgraph Lake[Data lake - local folder or S3]
        BR[(bronze<br/>raw CSV)]
        SI[(silver<br/>clean parquet)]
        GO[(gold<br/>features parquet)]
    end
    I --> BR
    S --> SI
    D --> GO
    P --> R[predictions + metrics]
```

| Layer | What lives there | Tool |
|---|---|---|
| **bronze** | Raw CSVs exactly as downloaded, one file per season + ingestion timestamp | Python (`fp.ingestion`) |
| **silver** | Typed, deduplicated matches with canonical team names, partitioned by season; Elo ratings | PySpark (`fp.spark`), Python (`fp.ml.elo`) |
| **gold** | Pre-match feature tables (rolling form, Elo, odds-implied probabilities) | dbt (DuckDB locally; Athena/Databricks in the cloud) |
| **ml** | Trained models, metrics, predictions | scikit-learn, LightGBM |

## The golden rule: no data leakage

Cards, fouls, corners and shots **of the match being predicted** are outcomes, not inputs.
All features are computed from **previous matches only** (rolling windows ending one match
before kick-off). This is enforced by:

- window frames `rows between N preceding and 1 preceding` in `int_team_rolling_form`;
- the dbt test `assert_first_match_has_no_history` (a team's first match can't have form features);
- a temporal train/test split (never shuffled across seasons).

## Models

1. **Bookmaker benchmark** — implied probabilities from Bet365 odds (margin removed).
2. **Poisson model** — two Poisson regressions (home goals, away goals) → score matrix → H/D/A probabilities.
3. **LightGBM** — multiclass classifier on the same features.

Evaluated with **log loss**, **Brier score**, **Ranked Probability Score (RPS)** and accuracy.
Realistic target: get close to the bookmakers (≈ 50–55% accuracy; draws are the hardest).

## Quick start (local, Docker)

Requirements: Docker Desktop (with WSL2 on Windows) and Git.

```powershell
copy .env.example .env          # Windows  (Linux/Mac: cp .env.example .env)
docker compose build
docker compose up -d
```

Open Airflow at http://localhost:8080 (user/password from `.env`, default `airflow` / `airflow`).

1. Trigger the **`premier_league_backfill`** DAG once (downloads all seasons in `config/settings.yml`).
2. The **`premier_league_weekly`** DAG runs every Tuesday 06:00 UTC (after the weekend round)
   and refreshes data, rebuilds features, retrains and predicts the next round.

Outputs:

- `data/lake/` — bronze / silver / gold
- `data/ml/metrics/latest.json` — model vs bookmaker metrics
- `data/ml/predictions/` — probabilities for upcoming fixtures

### Trying it offline (synthetic data)

`fp sample-data` writes realistic fake seasons in the exact football-data.co.uk format, so the
whole pipeline runs without internet. CI uses it for the end-to-end test.

```bash
docker compose exec airflow-scheduler bash -c "fp sample-data && fp silver && fp elo && cd /opt/airflow/dbt && dbt build && fp train && fp predict"
```

Remove `data/lake` before switching to real data.

### Running steps by hand (inside the container)

```bash
docker compose exec airflow-scheduler bash
fp ingest --all-seasons
fp check --schema-only
fp silver
fp elo
cd /opt/airflow/dbt && dbt build --target dev
fp train
fp predict
```

## Frontend (React)

`frontend/` shows predictions per season and round, with club badges, the actual score and the
Bet365 benchmark. Past seasons are a walk-forward backtest (each season predicted by models
trained only on earlier ones). Requires Node 20+.

```powershell
# from the repo root, after silver / elo / dbt / train have run
$env:PYTHONPATH = "src"; .venv\Scripts\python -m fp.cli export-frontend
cd frontend
npm install
npm run dev        # http://localhost:5173
```

Round numbers come from [openfootball](https://github.com/openfootball/football.json) (public domain).
Club badges are trademarks of their clubs: check usage rights before publishing the site.

## Environments (dev / qa / prd)

| | Local (DuckDB) | Cloud (AWS) |
|---|---|---|
| Selected by | `FP_ENV` in `.env` → dbt target | `infra/terraform/envs/<env>` |
| Warehouse | `data/warehouse/fp_<env>.duckdb` | Athena / Glue database `fp_<env>` |
| Lake | `data/lake` | `s3://fp-<env>-lake-<account>` |
| Promotion | — | Planned: GitHub Actions CD, dev on merge, qa/prd with manual approval |

## Repository layout

```
├── dags/                     Airflow DAGs (weekly + backfill)
├── src/fp/
│   ├── ingestion/            downloads → bronze
│   ├── spark/                PySpark bronze → silver
│   ├── ml/                   Elo, features, training, prediction, metrics
│   ├── quality/              freshness + schema checks
│   └── cli.py                `fp` command-line entry point
├── dbt/                      staging → intermediate → marts (gold), tests, docs
├── config/                   seasons, team-name mapping
├── infra/terraform/          modules + envs/dev|qa|prd (S3, Glue, ECR, IAM, budget)
├── docker/airflow/           Airflow image (Java + Spark + dbt in an isolated venv)
├── .github/workflows/        CI: ruff, pytest, end-to-end (Spark + dbt + ML), terraform, frontend
├── tests/                    pytest unit tests
└── docs/                     architecture, data dictionary, governance, observability
```

## Documentation

- [Como funciona (pt-BR): pipeline e previsões](docs/como_funciona.md)
- [Environments & deployment](docs/environments.md)
- [Governance](docs/governance.md)
- [Observability](docs/observability.md)
- [Data dictionary](docs/data_dictionary.md)

## Roadmap

- [ ] Add player-level data (FPL API: injuries, minutes, form) and squad market value
- [ ] Add xG (Understat)
- [ ] Move the lake to S3 and dbt to `dbt-athena` (prd)
- [ ] Elementary for dbt observability dashboards
- [ ] Streamlit dashboard with next-round predictions vs odds
- [ ] Upgrade to Airflow 3

## Data sources & licences

- [football-data.co.uk](https://www.football-data.co.uk/) — free historical results, match stats and odds.
  Check their terms before redistributing data. Raw data is **not** committed to this repo.

> This project is for learning and portfolio purposes. It is not betting advice.
