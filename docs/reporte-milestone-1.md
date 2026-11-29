# Milestone 1 Report - Base and Pipeline

- Author: Johana, Site Reliability Engineer and Documentation
- Date: 2026-11-29
- Scope: completed Milestone 1 responsibilities assigned to Johana, plus Milestone 2 security/cost evidence relevant to the scoped delivery
- Base: `origin/main` at `fb9b795`

## 1. Introduction

Milestone 1 establishes the CCU4-FINAL base: a cafeteria-ordering mini-PaaS that runs locally and can later grow toward AWS. This report covers only observable work and evidence in the clean scoped branch.

## 2. Project objective

Build a hybrid auto-scaling platform where the cafeteria application serves normal traffic in local containers while AWS controls can limit instance type and monthly cost. The application is stateless and keeps menu/orders state in Postgres and Redis.

## 3. Architecture observed

- `web`: static frontend served by unprivileged Nginx.
- `api`: FastAPI with Postgres and Redis, exposing `/health`, `/menu`, `POST /orders`, and `/orders/{id}`.
- `postgres`: PostgreSQL with initialized menu and order tables.
- `redis`: menu cache with a 60-second TTL.
- `infra/floci/`: local ECS-style task definitions and Compose metadata.
- `.github/workflows/ci.yml`: validation, smoke test, and GHCR image publishing.

## 4. Technologies

Python, FastAPI, Uvicorn, psycopg 3, Redis-py, PostgreSQL, Redis, Nginx, Docker, Docker Compose, Floci, GitHub Actions, GHCR, AWS IAM, and AWS Budgets.

## 5. Responsibilities observed

| Member | Main responsibilities | Observed status |
|---|---|---|
| Emilio | Floci, AWS scripts, auto-scaler | Local platform definitions are present; visual Floci deployment evidence is pending |
| Jesús | CI/CD, GHCR, rolling update, reverse proxy | CI/CD is complete; visual GHCR Packages evidence and later routing work are pending |
| Carlos | API, frontend, Postgres, Redis, Dockerfiles, Lambda | API/frontend work is present and screenshot-evidenced; Lambda is pending |
| Johana | Evidence, IAM/Budget controls, reports | Pipeline evidence, IAM/Budget evidence, reports, and redacted screenshots are included |

## 6. Pipeline

`.github/workflows/ci.yml` runs on pushes and pull requests against `main`:

1. `validate-api`: installs API dependencies, runs the allowed ruff checks, and runs tests when present.
2. `smoke-test`: prepares local configuration, starts the stack, checks `/health` and the frontend, then removes the stack.
3. `build-and-push`: builds `api` and `web`; on pushes to `main`, signs in to GHCR and publishes `latest` and `sha-<commit>` tags.

Verified run: `45953227796`, completed successfully, 2026-11-27T06:39:14Z-06:40:34Z, with four successful checks. PR #3 also has a successful execution after the CI fix.

## 7. GHCR

Pipeline logs prove publication of the `api` and `web` images with `latest` and commit-specific tags. API listing was blocked by insufficient `read:packages` scope, so a visual Packages capture remains pending and is not claimed.

## 8. Floci

Local Floci definitions are present. Johana did not execute or verify the Floci dashboard. Dashboard evidence must be supplied from Emilio's environment.

## 9. IAM and Budget controls

The IAM guardrail denies non-micro instance types, missing instance type, unauthorized resize, and EC2 calls outside `us-east-1`. User-supplied evidence shows the policy created, the dedicated test principal used, and the Milestone 2 policy attached. A live `RunInstances` denial is not claimed.

The budget template defines 1.00 USD monthly cost with `ACTUAL` thresholds at 50%, 80%, and 100%, and a `FORECASTED` threshold at 100%. The recipient was verified in the console, but delivered-alert evidence is pending. AWS Budgets notify; they do not stop charges.

## 10. Carlos screenshots

Carlos provided eleven screenshots covering local API, frontend, persistence, and version-control work. They were extracted, local terminal prompt regions were redacted, and the resulting PNGs were OCR-checked. The unredacted source material is excluded; only the redacted PNGs below are submitted. Taskbar clocks are Pacific time; API `created_at` values are UTC.

![API, PostgreSQL and Redis containers running after docker compose up --build](evidencia/carlos-fig01-docker-compose-api-postgres-redis.png)

**Figure C1.** API, PostgreSQL, and Redis containers running after `docker compose up --build`.

![Health check with API, database and cache reporting ok](evidencia/carlos-fig02-api-health-check.png)

**Figure C2.** `/health` reports the API, database, and cache as `ok`.

![Menu returned by GET /menu](evidencia/carlos-fig03-menu-get-menu.png)

**Figure C3.** `GET /menu` returns five products, with Croissant marked unavailable.

![Order 2 created with HTTP 201 before the API restart](evidencia/carlos-fig04-order-2-created-before-restart.png)

**Figure C4.** Order #2 is created with HTTP 201 and a total of 150 before the API restart.

![Only the API container restarted](evidencia/carlos-fig05-api-container-restart.png)

**Figure C5.** Only the API container is restarted while PostgreSQL remains running.

![Order 2 still available after the API restart](evidencia/carlos-fig06-order-2-after-restart.png)

**Figure C6.** Order #2 is still available after the API restart.

![All four services running](evidencia/carlos-fig07-four-services-running.png)

**Figure C7.** All four services are running: web, API, PostgreSQL, and Redis.

![Order 3 created from the frontend](evidencia/carlos-fig08-order-3-created-from-frontend.png)

**Figure C8.** Order #3 is created from the frontend with a total of MXN 150.00.

![Order 2 looked up after refreshing the frontend](evidencia/carlos-fig09-order-2-lookup-after-refresh.png)

**Figure C9.** Order #2 is retrieved after refreshing the frontend.

![Staged files reviewed with git status](evidencia/carlos-fig10-git-status-staged-files.png)

**Figure C10.** Staged files are reviewed before the commit; the real `.env` file is not staged.

![Commit and push of the feature branch](evidencia/carlos-fig11-commit-and-push.png)

**Figure C11.** The `feature/app` branch is committed and pushed to the team repository.

## 11. Validation and privacy

- `python infra/aws/verify.py` prints four `[OK]` lines and `RESULT: OK`.
- IAM and Budget setup scripts remain in simulation mode unless explicitly authorized.
- All evidence PNGs were OCR-scanned after redaction: 32 images, zero sensitive findings.
- No real `.env`, private key, AWS key, GitHub token, JWT, or private-key block is tracked.

## 12. Pending

- Floci dashboard evidence.
- GHCR Packages visual capture.
- Delivered AWS Budget email evidence.
- Lambda IAM user, dependent on Carlos's exact AWS resource information.
- Private key distribution confirmation outside the repository.

## 13. Conclusion

The base platform and pipeline are observable and green. Johana's IAM/Budget controls are documented with reproducible templates and redacted live evidence. Pending visual/environment-dependent items remain explicitly pending and are not claimed as complete.

Evidence details are in [`docs/evidencia/README.md`](evidencia/README.md).
