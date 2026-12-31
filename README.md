\# FinCore



\[!\[FinCore CI](https://github.com/TurzoSwe/fincore-financial-platform/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/TurzoSwe/fincore-financial-platform/actions/workflows/ci.yml)

\[!\[FinCore Docker Build \& Publish](https://github.com/TurzoSwe/fincore-financial-platform/actions/workflows/docker-build.yml/badge.svg?branch=master)](https://github.com/TurzoSwe/fincore-financial-platform/actions/workflows/docker-build.yml)

!\[Python 3.14](https://img.shields.io/badge/Python-3.14-3776AB?logo=python\&logoColor=white)

!\[FastAPI](https://img.shields.io/badge/FastAPI-0.141.1-009688?logo=fastapi\&logoColor=white)

!\[PostgreSQL 18](https://img.shields.io/badge/PostgreSQL-18-4169E1?logo=postgresql\&logoColor=white)

!\[Redis 7](https://img.shields.io/badge/Redis-7-DC382D?logo=redis\&logoColor=white)

!\[Celery](https://img.shields.io/badge/Celery-5.7.0-37814A?logo=celery\&logoColor=white)

!\[Ruff](https://img.shields.io/badge/Lint-Ruff-D7FF64?logo=ruff\&logoColor=black)

!\[Mypy](https://img.shields.io/badge/Type%20Check-Mypy-2A6DB2)



\*\*FinCore\*\* is a production-oriented digital wallet and financial transaction backend platform built with \*\*FastAPI\*\*, \*\*async SQLAlchemy\*\*, \*\*PostgreSQL 18\*\*, \*\*Celery\*\*, and \*\*Redis\*\*. It focuses on financial correctness, database-enforced ledger immutability, idempotency, strict authorization, and clean layered architecture.



\---



\## Key Engineering Highlights



\- \*\*Database-Enforced Immutable Ledger:\*\* PostgreSQL triggers block ledger entry updates, deletions, and `TRUNCATE` operations, paired with cascade-delete protections for users and wallets.

\- \*\*Idempotent Financial Operations:\*\* Deposits, withdrawals, and transfers support the `Idempotency-Key` HTTP header (1–128 printable, non-whitespace characters) to prevent duplicate execution across retries.

\- \*\*Exact Minor-Unit Money Handling:\*\* All monetary values use strict positive `BIGINT` minor units (`amount\_minor`, `1..9223372036854775807`) rather than floating-point numbers, backed by global ISO 4217 currencies and precision metadata seeded via `pycountry` and `babel`.

\- \*\*Financial Domain Workflows:\*\* Dedicated services for deposits, withdrawals, transfers, daily limits, opening balance provisioning, admin-only transaction reversals, and ledger reconciliation.

\- \*\*Authentication \& Anti-IDOR Security:\*\* Argon2 password hashing (`pwdlib` + `argon2-cffi`), HS256 JWT access tokens (30-minute expiry), role-based access control (`customer` / `admin`), and `404` isolation when accessing another user's resources.

\- \*\*Hardened Runtime \& Container:\*\* Rate limiting via `slowapi` (`5/hour` register, `10/minute` login), security response headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`), safe global `500` error responses, non-root Docker execution (`appuser`, `pip` removed), and Docker secret file support (`\*\_FILE`).

\- \*\*Async Background Processing:\*\* Celery workers backed by Redis process notifications with row-level locking (`with\_for\_update()`), automatic retries on transient failures (3 retries, 10s delay), and immediate failure on invalid UUID payloads without wasted retries.

\- \*\*Observability \& Automated CI/CD:\*\* Structured JSON logging for API and Uvicorn (`JsonFormatter` + `uvicorn\_logging.json`), liveness/readiness probes (`/health`, `/ready`), and GitHub Actions pipelines for linting, typing, migrations, PostgreSQL/Redis integration tests, and container builds.



\---



\## Architecture



```text

Client

&#x20; |

&#x20; v

FastAPI API (app/main.py -> /api/v1/\*)

&#x20; |-- Auth (JWT / Argon2), Rate Limiting (slowapi), Security Headers, JSON Logging

&#x20; |-- Services (transactions, reversals, opening balances, reconciliation, wallets, users)

&#x20; |-- Repositories (async SQLAlchemy sessions)

&#x20; |

&#x20; +--> PostgreSQL 18 (triggers, immutable ledger, Alembic migrations)

&#x20; |

&#x20; +--> Redis 7 <--> Celery Worker (app/tasks/\*: notification processing, health ping)

```



\### Project Structure



```text

fintech\_backend/

├── .github/workflows/       # CI (ci.yml) and Docker build/publish (docker-build.yml)

├── alembic/                 # Async Alembic environment \& 14 schema/trigger migrations

├── app/

│   ├── api/v1/              # Versioned router, role dependencies, REST endpoints

│   ├── core/                # Settings, security, JWT, rate limiter, logging, Celery, exceptions

│   ├── db/                  # SQLAlchemy declarative base \& async session factory

│   ├── models/              # User, Wallet, Currency, FinancialTransaction, LedgerEntry, Notification

│   ├── repositories/        # Data-access layer

│   ├── schemas/             # Pydantic v2 request/response contracts

│   ├── services/            # Financial \& domain business logic

│   └── tasks/               # Celery background tasks

├── scripts/                 # DB connectivity check, currency seeding, first-admin bootstrap

├── tests/

│   ├── unit/                # Unit tests (no external DB or Redis required)

│   └── integration/         # PostgreSQL integration tests (concurrency, idempotency, ledger, etc.)

├── .dockerignore

├── .env.example

├── .gitattributes

├── Dockerfile

├── alembic.ini

├── docker-compose.yml

├── pyproject.toml           # Single hub for project metadata, Ruff, Mypy \& Pytest config

├── requirements.txt

└── uvicorn\_logging.json

```



\---



\## Tech Stack



| Layer | Technology \& Version |

| :--- | :--- |

| \*\*Runtime\*\* | Python `3.14` (`python:3.14-slim` in Docker) |

| \*\*API Framework\*\* | FastAPI `0.141.1`, Uvicorn `0.52.3` |

| \*\*Database \& ORM\*\* | PostgreSQL `18`, SQLAlchemy `\[asyncio]` `2.1.10`, `asyncpg` `0.32.0`, Alembic `1.20.1` |

| \*\*Validation \& Config\*\* | Pydantic `2.13.4`, `pydantic-settings` `2.16.4`, `email-validator` `2.4.0`, `python-dotenv` `1.2.4` |

| \*\*Auth \& Security\*\* | `PyJWT` `2.15.1`, `pwdlib` `0.4.2`, `argon2-cffi` `25.1.0`, `slowapi` `0.1.10` |

| \*\*Async Jobs \& Broker\*\* | Celery `5.7.0`, Redis `7` (`redis` `6.4.0`) |

| \*\*Currency \& Timezones\*\* | `pycountry` `26.2.16`, `babel` `2.19.0`, `tzdata` `2026.6` |

| \*\*Quality \& Testing\*\* | `ruff` `0.17.8`, `mypy` `2.5.0`, `pytest` `9.2.0`, `pytest-asyncio` `1.5.0`, `pytest-cov` `7.1.0`, `httpx` `0.29.0` |



\---



\## Getting Started



\### Option 1: Docker Compose (Recommended)



Docker Compose starts \*\*PostgreSQL 18\*\*, \*\*Redis 7\*\* (with AOF persistence), a dedicated one-shot \*\*`migrate`\*\* service (`alembic upgrade head`), the \*\*`api`\*\* service (bound to `127.0.0.1:8002`), and the Celery \*\*`worker`\*\*.



1\. \*\*Create `.env` from the template\*\* and configure `DB\_NAME` and `DB\_USER`:



&#x20;  ```bash

&#x20;  cp .env.example .env

&#x20;  ```



&#x20;  > `docker-compose.yml` defaults `ENV` to `production` and reads database/JWT secrets from `./secrets/` instead of `.env`.



2\. \*\*Generate Docker secret files\*\* (`SECRET\_KEY` must be at least 32 characters):



&#x20;  \*Linux / macOS:\*

&#x20;  ```bash

&#x20;  mkdir -p secrets

&#x20;  openssl rand -base64 24 > secrets/db\_password

&#x20;  openssl rand -hex 32 > secrets/secret\_key

&#x20;  ```



&#x20;  \*PowerShell (Windows):\*

&#x20;  ```powershell

&#x20;  New-Item -ItemType Directory -Force secrets | Out-Null

&#x20;  \[Convert]::ToBase64String((1..24 | ForEach-Object { Get-Random -Max 256 })) | Set-Content -NoNewline -Encoding Ascii secrets/db\_password

&#x20;  ((1..32 | ForEach-Object { "{0:x2}" -f (Get-Random -Max 256) }) -join "") | Set-Content -NoNewline -Encoding Ascii secrets/secret\_key

&#x20;  ```



3\. \*\*Build and start all services:\*\*



&#x20;  ```bash

&#x20;  docker compose up --build -d

&#x20;  ```



4\. \*\*Seed global ISO 4217 currencies:\*\*



&#x20;  ```bash

&#x20;  docker compose exec api python -m scripts.seed\_currencies

&#x20;  ```



5\. \*\*Bootstrap the first administrator (interactive):\*\*



&#x20;  ```bash

&#x20;  docker compose exec api python -m scripts.create\_first\_admin

&#x20;  ```



6\. \*\*Verify endpoints:\*\*

&#x20;  - API Base URL: `http://127.0.0.1:8002`

&#x20;  - Liveness Probe: `http://127.0.0.1:8002/health`

&#x20;  - Readiness Probe: `http://127.0.0.1:8002/ready`

&#x20;  - OpenAPI Docs: `http://127.0.0.1:8002/docs`



\### Option 2: Local Development



\*\*Prerequisites:\*\* Python `3.14+`, PostgreSQL `18` (or compatible), and Redis `7`.



```bash

python -m venv .venv



\# Linux / macOS

source .venv/bin/activate

\# Windows PowerShell

.\\.venv\\Scripts\\Activate.ps1



pip install -r requirements.txt

pip install -e ".\[dev]"



cp .env.example .env

\# Update DB\_\* settings and set a 32+ character SECRET\_KEY in .env



python -m scripts.check\_db\_connection

alembic upgrade head

python -m scripts.seed\_currencies

```



Run the API server and Celery worker in separate terminals:



```bash

\# Terminal 1: FastAPI (\http://127.0.0.1:8000)

uvicorn app.main:app --reload --log-config uvicorn\_logging.json



\# Terminal 2: Celery Worker

celery -A app.core.celery\_app:celery\_app worker --loglevel=INFO --concurrency=2 -n fincore\_worker@%h

```



\---



\## Configuration



Settings are validated at startup via Pydantic Settings in `app/core/config.py`. For each secret pair (`DB\_PASSWORD` / `DB\_PASSWORD\_FILE` and `SECRET\_KEY` / `SECRET\_KEY\_FILE`), configure \*\*only one\*\* source—setting both raises a validation error.



| Variable | Default | Notes |

| :--- | :--- | :--- |

| `PROJECT\_NAME` | `FinCore` | FastAPI application title |

| `API\_V1\_PREFIX` | `/api/v1` | Prefix for versioned API routes |

| `ENV` | `development` | `development`, `staging`, `production`, or `test` (`docker-compose.yml` defaults to `production`) |

| `LOG\_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR`, or `CRITICAL` |

| `DB\_HOST` | `localhost` | PostgreSQL host (`db` in Docker Compose) |

| `DB\_PORT` | `5432` | PostgreSQL port |

| `DB\_NAME` | `fintech\_db` | PostgreSQL database name |

| `DB\_USER` | `postgres` | PostgreSQL username |

| `DB\_PASSWORD` | `None` | Required when `ENV=production` unless `DB\_PASSWORD\_FILE` is set |

| `DB\_PASSWORD\_FILE` | `None` | Path to a file containing the PostgreSQL password |

| `SECRET\_KEY` | `""` | Required JWT signing secret (minimum 32 characters unless `SECRET\_KEY\_FILE` is set) |

| `SECRET\_KEY\_FILE` | `None` | Path to a file containing the JWT signing secret |

| `REDIS\_URL` | `redis://127.0.0.1:6379/0` | Celery broker URL (`redis://redis:6379/0` in Docker Compose) |

| `CELERY\_RESULT\_BACKEND` | `redis://127.0.0.1:6379/1` | Celery result backend URL (`redis://redis:6379/1` in Docker Compose) |



\---



\## API Reference



All business endpoints are mounted under `/api/v1`. Protected routes require `Authorization: Bearer <access\_token>`.



\### Health \& Status



| Method | Path | Auth | Description |

| :--- | :--- | :--- | :--- |

| `GET` | `/` | Public | Welcome message and running status |

| `GET` | `/health` | Public | Liveness probe |

| `GET` | `/ready` | Public | Readiness probe (`SELECT 1` against PostgreSQL; `503` if unavailable) |



\### Authentication (`/api/v1/auth`)



| Method | Path | Auth | Rate Limit | Description |

| :--- | :--- | :--- | :--- | :--- |

| `POST` | `/api/v1/auth/register` | Public | `5/hour` | Register a new customer account (`201`, `409` on duplicate email) |

| `POST` | `/api/v1/auth/login` | Public | `10/minute` | Authenticate and issue a Bearer JWT access token |

| `GET` | `/api/v1/auth/me` | Bearer | — | Retrieve the authenticated user's profile |



\### Users (`/api/v1/users`)



| Method | Path | Auth | Description |

| :--- | :--- | :--- | :--- |

| `POST` | `/api/v1/users/` | Bearer | Disabled (`403`); registration must go through `/api/v1/auth/register` |

| `GET` | `/api/v1/users/` | Bearer | Returns a list containing only the authenticated user (`limit` 1–100) |

| `GET` | `/api/v1/users/{user\_id}` | Bearer | Fetch own profile (`404` for other users) |

| `PATCH` | `/api/v1/users/{user\_id}` | Bearer | Update own profile (`404` for other users) |

| `DELETE` | `/api/v1/users/{user\_id}` | Bearer | Deactivate/delete own account (`204`, `404` for other users) |



\### Wallets (`/api/v1/wallets`)



| Method | Path | Auth | Description |

| :--- | :--- | :--- | :--- |

| `POST` | `/api/v1/wallets/` | Bearer | Create a wallet for the current user (`201`, `409` on conflict) |

| `GET` | `/api/v1/wallets/` | Bearer | List the current user's wallets |

| `GET` | `/api/v1/wallets/{wallet\_id}` | Bearer | Retrieve an owned wallet (`404` if not found) |

| `PATCH` | `/api/v1/wallets/{wallet\_id}/status` | Bearer / Admin | Update wallet status (setting status to `active` to unfreeze requires `admin`) |



\### Transactions (`/api/v1/transactions`)



`deposit`, `withdraw`, and `transfer` accept an optional `Idempotency-Key` header (`1–128` printable, non-blank characters) and require `amount\_minor` as a strict integer in `1..9223372036854775807`.



| Method | Path | Auth | Description |

| :--- | :--- | :--- | :--- |

| `POST` | `/api/v1/transactions/deposit` | Bearer | Deposit funds into a wallet (`201`, `404` / `409` / `400`) |

| `POST` | `/api/v1/transactions/withdraw` | Bearer | Withdraw funds from a wallet (`201`, `404` / `409` / `400`) |

| `POST` | `/api/v1/transactions/transfer` | Bearer | Transfer funds between wallets (`201`, `404` / `409` / `400`) |

| `POST` | `/api/v1/transactions/{transaction\_id}/reverse` | Admin | Reverse a completed transaction (`201`, `404` / `409` / `400`) |



\### Notifications (`/api/v1/notifications`)



| Method | Path | Auth | Description |

| :--- | :--- | :--- | :--- |

| `GET` | `/api/v1/notifications/` | Bearer | List notifications (`limit` 1–100 default `50`, `offset` >= 0 default `0`) |

| `PATCH` | `/api/v1/notifications/{notification\_id}/read` | Bearer | Mark a notification as read (`404` if not found) |



\### Example Requests



```bash

\# Idempotent wallet transfer (amount in minor units, e.g. 5000 = $50.00 for USD)

curl -X POST \http://127.0.0.1:8002/api/v1/transactions/transfer \\

&#x20; -H "Authorization: Bearer <ACCESS\_TOKEN>" \\

&#x20; -H "Idempotency-Key: transfer-2026-0001" \\

&#x20; -H "Content-Type: application/json" \\

&#x20; -d '{

&#x20;   "sender\_wallet\_id": "<SENDER\_WALLET\_UUID>",

&#x20;   "receiver\_wallet\_id": "<RECEIVER\_WALLET\_UUID>",

&#x20;   "amount\_minor": 5000,

&#x20;   "description": "Invoice settlement"

&#x20; }'



\# Admin-only transaction reversal (reason: 1-400 chars, extra fields rejected)

curl -X POST \http://127.0.0.1:8002/api/v1/transactions/<TRANSACTION\_UUID>/reverse \\

&#x20; -H "Authorization: Bearer <ADMIN\_ACCESS\_TOKEN>" \\

&#x20; -H "Content-Type: application/json" \\

&#x20; -d '{

&#x20;   "reason": "Duplicate transfer reversal"

&#x20; }'

```



\---



\## Database Migrations \& Utility Scripts



The `alembic/versions/` directory contains \*\*14 revisions\*\* covering core entities (`users`, `wallets`, `currencies`, `financial\_transactions`, `ledger\_entries`, `notifications`), password hashes, role authorization, global currency precision, idempotency fields, reversal fields, opening balance support, immutable ledger triggers (`UPDATE`/`DELETE`/`TRUNCATE` protection), and user/wallet cascade-delete prevention.



Run operational scripts as Python modules from the project root:



\- \*\*`python -m scripts.check\_db\_connection`\*\* — Verifies PostgreSQL connectivity and prints the server version.

\- \*\*`python -m scripts.seed\_currencies`\*\* — Upserts ISO 4217 currencies and minor-unit precisions via `pycountry` and `babel`, marking special/non-circulating codes (`CLF`, `XAD`, `XAG`, `XAU`, `XBA`, `XBB`, `XBC`, `XBD`, `XDR`, `XPD`, `XPT`, `XSU`, `XTS`, `XUA`, `XXX`) inactive.

\- \*\*`python -m scripts.create\_first\_admin`\*\* — One-time interactive bootstrap that runs only when no admin exists; requires typing `CREATE ADMIN IN <DB\_NAME>` and setting a 12–128 character password.



\---



\## Testing \& Code Quality



All linter, type-checker, and test settings are centralized in `pyproject.toml`.



```bash

\# Formatting \& linting

ruff format --check .

ruff check .



\# Static type checking

mypy app



\# Unit tests only (no PostgreSQL or Redis required — 95 passed, 71% unit-only coverage)

pytest --ignore=tests/integration --cov=app --cov-report=term-missing -q



\# Full test suite (unit + PostgreSQL/Redis integration tests)

pytest tests -q --cov=app --cov-report=term-missing

```



\### Integration Test Suites (`tests/integration/`)



\- `test\_concurrency\_postgres.py` — Concurrent transaction safety

\- `test\_idempotency\_postgres.py` — Idempotency conflict and replay guarantees

\- `test\_ledger\_immutability\_postgres.py` — Trigger enforcement against ledger mutation/truncation

\- `test\_opening\_balance\_postgres.py` — Opening balance provisioning

\- `test\_reconciliation\_postgres.py` — Ledger reconciliation checks

\- `test\_reversal\_postgres.py` — Transaction reversal rules and conflicts

\- `test\_transactions\_postgres.py` — End-to-end deposits, withdrawals, and transfers

\- `test\_user\_deactivation\_postgres.py` — User deactivation and cascade protection



\### CI/CD Pipelines



\- \*\*`FinCore CI` (`.github/workflows/ci.yml`):\*\* Provisions PostgreSQL 18 and Redis 7, installs runtime and dev dependencies, checks `ruff format --check .`, `ruff check .`, `mypy app`, runs `alembic upgrade head`, and executes the full test suite with coverage on pushes and pull requests to `main` / `master`.

\- \*\*`FinCore Docker Build \& Publish` (`.github/workflows/docker-build.yml`):\*\* Builds and publishes the hardened non-root container image.



\---



\## Security \& Production Notes



\- Keep `.env`, `./secrets/db\_password`, and `./secrets/secret\_key` strictly out of version control and rotate secrets per environment.

\- Run behind a TLS-terminating reverse proxy; `docker-compose.yml` intentionally binds port `8002` to `127.0.0.1`.

\- Keep `ENV=production` in production deployments so startup validation enforces a non-empty `DB\_PASSWORD` (or `DB\_PASSWORD\_FILE`).

\- Run `alembic upgrade head` (handled automatically by the `migrate` service in Docker Compose) before serving traffic, and install `SQLAlchemy\[asyncio]` when installing outside `requirements.txt` / `pyproject.toml` so `greenlet` is included.

