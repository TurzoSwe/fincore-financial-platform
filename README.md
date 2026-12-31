<div align="center">

# FinCore
### Digital Wallet & Financial Transaction Platform

*A backend-focused fintech platform built for exact money math, database-enforced ledger immutability, idempotent transactions, and CI-verified reliability.*

![Status](https://img.shields.io/badge/Status-Portfolio%20Ready-10b981?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.14-3776ab?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-OAS%203.1-009688?style=flat-square&logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-18-336791?style=flat-square&logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-7-dc382d?style=flat-square&logo=redis&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ed?style=flat-square&logo=docker&logoColor=white)

</div>

---

## About

FinCore is a layered digital wallet and financial transaction backend designed to handle the core failure modes of financial software rather than basic CRUD. It exposes a versioned **FastAPI** REST API (`v1.0.0`, OpenAPI 3.1) backed by **async SQLAlchemy**, **PostgreSQL 18**, **Redis 7**, and **Celery** workers, with **Alembic** managing schema migrations and **GitHub Actions** verifying code quality, migrations, and tests on clean runners.

---

## Features

- **Exact Money Math:** All monetary values are stored and validated as strict positive `BIGINT` minor units (`amount_minor`) with **ISO 4217** currency precision via `pycountry` and `babel`—eliminating floating-point rounding errors.
- **Wallets & Status Control:** Create digital wallets, list owned wallets, fetch wallet details, and update wallet status (users can freeze their own wallets; admins can unfreeze).
- **Idempotent Transactions:** Deposits, withdrawals, and transfers validate `Idempotency-Key` headers (1–128 printable, non-blank characters) with `400`/`409` conflict handling, plus admin-only transaction reversals.
- **Database-Enforced Ledger Integrity:** PostgreSQL triggers across **14 Alembic migrations** block `UPDATE`, `DELETE`, and `TRUNCATE` on `ledger_entries` and prevent cascade deletes on users and wallets.
- **Account Security & Isolation:** User registration, login, profile management/deactivation, Argon2 password hashing, short-lived HS256 JWTs, role-based access control (`customer`/`admin`), anti-IDOR `404` responses, and `slowapi` rate limiting.
- **Notifications & Observability:** Paginated notifications (`limit`, `offset`) with mark-as-read support, Celery + Redis async processing with row-level locking (`with_for_update`), structured JSON logging, and separate `/health` and `/ready` probes.
- **Domain Services:** Includes internal opening-balance and reconciliation services covered by integration tests (not yet exposed through public API routes).

> **Integrity policy:** Financial ledger records are append-only and immutable at the PostgreSQL layer. Corrections must be recorded via reversal entries rather than mutating or deleting historical rows.

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Language & Runtime** | Python 3.14 |
| **API & Validation** | FastAPI, Pydantic v2, HTTPX |
| **ORM & Database** | SQLAlchemy (`[asyncio]`), PostgreSQL 18 |
| **Migrations** | Alembic (14 migrations) |
| **Async & Caching** | Celery, Redis 7 |
| **Money & Precision** | `BIGINT` minor units, ISO 4217 (`pycountry`, `babel`) |
| **Security & Auth** | Argon2 (`pwdlib`), HS256 JWT (`PyJWT`), RBAC, `slowapi` |
| **Containers & CI/CD** | Docker (non-root), Docker Compose, GitHub Actions |
| **Testing & Quality** | Pytest, `pytest-asyncio`, `pytest-cov`, Ruff, Mypy |

---

## Architecture

```text
Client / Swagger UI (/docs)
       │ HTTP / JSON
       ▼
FastAPI REST API (/api/v1) ───── Redis 7 (Broker)
       │                              │
       │ async SQLAlchemy             ▼
       ▼                        Celery Worker
 PostgreSQL 18                  Notification Tasks
 (BIGINT ledger + triggers)     (with_for_update locking)
```

---

## Project Layout

```text
fincore-financial-platform/
├── .github/workflows/           # FinCore CI & Docker Build & Publish workflows
├── alembic/
│   └── versions/                # 14 migrations (schema, ledger & cascade triggers)
├── app/
│   ├── api/v1/
│   │   ├── endpoints/           # auth, users, wallets, transactions, notifications
│   │   └── router.py            # API v1 router registration
│   ├── services/                # transaction, reversal, opening_balance, reconciliation
│   ├── tasks/
│   │   └── notification_tasks.py # Celery async tasks with selective retries
│   └── main.py                  # FastAPI entrypoint, security headers, health probes
├── tests/                       # 95 unit tests + 8 PostgreSQL integration suites
├── docker-compose.yml           # Non-root app, dedicated migrate service, db, redis, worker
└── pyproject.toml               # Dependencies, Ruff, Mypy, and Pytest config
```

---

## Run Locally

### Requirements
Docker & Docker Compose · Git *(or Python 3.14, PostgreSQL 18, and Redis 7 for local non-Docker execution)*

### 1. Clone the repository

```powershell
git clone [https://github.com/TurzoSwe/fincore-financial-platform.git](https://github.com/TurzoSwe/fincore-financial-platform.git)
cd fincore-financial-platform
```

### 2. Configure environment & secrets

Create your local `.env` and any Docker secret files expected by `docker-compose.yml` (such as `DB_PASSWORD` / `*_FILE` secrets). Do not commit real credentials or `.env` files to Git.

### 3. Start the stack with Docker Compose

```powershell
docker compose up -d --build
```

The Compose stack runs a dedicated one-shot Alembic `migrate` service before serving API traffic on `http://127.0.0.1:8002`.

### 4. Verify database-level ledger immutability

Run a direct `TRUNCATE` inside the PostgreSQL container:

```powershell
docker compose exec db psql -U postgres -d fintech_db -c "TRUNCATE TABLE ledger_entries;"
```

Expected database-enforced error:

```text
ERROR:  Ledger entries are immutable. Create a reversal entry instead.
CONTEXT:  PL/pgSQL function prevent_ledger_entry_mutation() line 3 at RAISE
```

---

## Configuration

Runtime configuration and secrets are managed via environment variables and Docker `*_FILE` secret support (configured in `docker-compose.yml` and `pyproject.toml`-backed app settings):

| Category | Purpose |
| :--- | :--- |
| **Database credentials** | PostgreSQL connection settings and production-required `DB_PASSWORD` check |
| **JWT & Auth** | HS256 signing secret and token lifetime (default 30-minute access JWT) |
| **Broker / Celery** | Redis 7 connection URL for background notification tasks |
| **Docker `*_FILE` secrets** | File-based secret injection for containerized deployments |

> **Security note:** Never commit `.env` files, `secrets/` folders, database dumps, or hard-coded credentials. Refer to your local `docker-compose.yml` and app configuration for the exact variable names in your environment.

---

## API and Database

With the stack running locally on `http://127.0.0.1:8002`:
- **Root status:** `GET http://127.0.0.1:8002/`
- **Liveness probe:** `GET http://127.0.0.1:8002/health`
- **Readiness probe:** `GET http://127.0.0.1:8002/ready`
- **Swagger UI:** `http://127.0.0.1:8002/docs`
- **OpenAPI JSON:** `http://127.0.0.1:8002/openapi.json`
- **API base path:** `/api/v1`

### Endpoints Overview

| Group | Method | Endpoint | Purpose |
| :--- | :--- | :--- | :--- |
| **Health** | `GET` | `/`, `/health`, `/ready` | Root, liveness, and readiness checks |
| **Authentication** | `POST` | `/api/v1/auth/register` | Register a new account |
| | `POST` | `/api/v1/auth/login` | Authenticate and obtain JWT |
| | `GET` | `/api/v1/auth/me` | Fetch current authenticated user |
| **Users** | `POST` | `/api/v1/users/` | Create user |
| | `GET` | `/api/v1/users/` | List users (currently returns `[current_user]`) |
| | `GET` / `PATCH` / `DELETE` | `/api/v1/users/{user_id}` | View, update, or deactivate user |
| **Wallets** | `GET` / `POST` | `/api/v1/wallets/` | List owned wallets or create a wallet |
| | `GET` | `/api/v1/wallets/{wallet_id}` | Get wallet details |
| | `PATCH` | `/api/v1/wallets/{wallet_id}/status` | Change wallet status (admin unfreeze) |
| **Transactions** | `POST` | `/api/v1/transactions/deposit` | Deposit funds (`Idempotency-Key`) |
| | `POST` | `/api/v1/transactions/withdraw` | Withdraw funds (`Idempotency-Key`) |
| | `POST` | `/api/v1/transactions/transfer` | Transfer funds (`Idempotency-Key`) |
| | `POST` | `/api/v1/transactions/{transaction_id}/reverse` | Reverse transaction (admin only) |
| **Notifications** | `GET` | `/api/v1/notifications/` | Paginated notifications list |
| | `PATCH` | `/api/v1/notifications/{notification_id}/read` | Mark notification as read |

### Migrations

Schema and trigger changes are managed across **14 Alembic migrations**:

```powershell
alembic upgrade head
alembic current
alembic history --verbose
```

---

## Security

- **Password & Token Security:** Argon2 password hashing (`pwdlib`) and short-lived HS256 JWT authentication (30-minute expiry).
- **Authorization & Isolation:** Role-based access control (`customer` / `admin`) and anti-IDOR `404` responses to avoid resource enumeration.
- **API & Runtime Hardening:** `slowapi` rate limiting, security response headers, production `DB_PASSWORD` validation, non-root Docker images, and `*_FILE` secret injection.
- **Database Protection:** PostgreSQL triggers preventing ledger mutation (`UPDATE`/`DELETE`/`TRUNCATE`) and blocking cascade deletes on users and wallets.

Before public deployment:
- Place the API behind HTTPS with production CORS origins (if a browser client is added).
- Rotate all secrets and database passwords via `*_FILE` or a managed secrets store.
- Add JWT refresh/revocation lifecycle and configure production monitoring and scheduled backups.

---

## Testing and CI/CD

Every push runs on clean GitHub Actions runners via two workflows:
- **`FinCore CI`:** Executes Ruff (lint/format), Mypy (static typing), Alembic migrations, **95 unit tests** (71% unit-only coverage), and **8 PostgreSQL integration test suites** (covering concurrency, idempotency, ledger immutability, reversals, and reconciliation).
- **`FinCore Docker Build & Publish`:** Builds and validates the containerized image.

### Real Issues Caught in Clean CI
- **Dependency drift:** `greenlet` existed locally, so migrations passed locally but failed in CI until `SQLAlchemy[asyncio]` was explicitly pinned.
- **UTF-8 BOM hygiene:** Windows file edits introduced an invisible BOM in `app/main.py` that broke Ruff formatting in CI.
- **Edge-case hardening:** Fixed whitespace-only `Idempotency-Key` values passing `.isprintable()` and moved UUID parsing outside the Celery retry block so malformed payloads fail fast without wasting retries.

---

## Project Status

Local containerized development, 14 Alembic migrations, test suites, hygiene checks (zero BOM files, no tracked secrets), and green GitHub Actions workflows are complete.

**Planned next steps (not yet implemented):**
- Paginated transaction history endpoints (`GET /api/v1/transactions/` and `GET /api/v1/transactions/{id}`)
- Exposing `opening_balance_service.py`, `reconciliation_service.py`, and `GET /api/v1/currencies/` routes
- JWT refresh tokens, logout, and token revocation
- Request ID / correlation ID propagation in JSON logs and metrics/tracing
- Reusing the async DB engine inside Celery workers instead of creating/disposing per task
- Live cloud deployment with HTTPS and automated load-test benchmarks