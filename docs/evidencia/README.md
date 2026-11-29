# Evidence Index - Johana M1/M2

Scope: completed Milestone 1 and Milestone 2 work assigned to Johana. Only files in this directory and the included AWS scripts are submitted. Pending items remain explicit; optional hardening, later-milestone artifacts, derivable figures, and unredacted source material are not included.

## Included evidence

| Date and time (local -08:00) | File | What it proves | Status |
|---|---|---|---|
| 2026-11-27 12:43 | `2026-11-27-1243-pipeline-ci.md` | Green pipeline run `45953227796`; four successful checks | Obtained |
| 2026-11-27 12:43 | `2026-11-27-1243-ghcr.md` | GHCR push of `api` and `web` images according to pipeline logs | Obtained; visual Packages capture pending |
| 2026-11-27 12:44 | `2026-11-27-1244-herramientas.md` | Available tools and local IAM/Budget validation | Obtained |
| 2026-11-27 14:40 | `AWS_IAM_Policy.png` | Live policy `CCU4-RestrictEC2MicroInstances` created | Obtained; public copy redacted |
| 2026-11-27 14:47 | `AWS_Budget_Alarm.png` | Live budget `CCU4-Budget-1USD`: 1.00 USD monthly with configured rule | Obtained; recipient redacted; delivered alert pending |
| 2026-11-27 14:40-14:47 | `2026-11-27-1440-aws-iam-budget.md` | Technical notes: creation, configuration, testing, and limitations | Obtained |
| 2026-11-28 22:11 | `2026-11-28-budget-recipient-active.png` | Budget recipient verification status | Included; recipient token redacted and OCR-clean |
| 2026-11-28 22:24 | `2026-11-28-iam-test-principal.png` | Dedicated IAM simulation principal evidence | Included as supporting evidence; account identifier redacted and OCR-clean |
| 2026-11-28 22:30 | `2026-11-28-iam-guardrail-attachment.png` | Legacy guardrail attachment evidence | Included as supporting evidence; account identifier redacted and OCR-clean |
| 2026-11-28 22:53 | `2026-11-28-iam-policy-attachment.png` | Milestone 2 policy attachment evidence | Included; account identifier redacted and OCR-clean |
| 2026-11-28 23:13 | `AWS_M2_IAM_Policy_Simulation.png` | CloudShell simulation results for four instance types | Included as supporting evidence; OCR-clean |
| 2026-11-28 23:47 | `aws-iam-simulation-evidence.json` | 21 executed CloudShell simulations using both attached policy documents | Included as supporting evidence only |
| 2026-11-26 capture; 2026-11-29 extraction | Eleven `carlos-fig*.png` files listed below | Carlos's local API, frontend, persistence, and version-control work | Included; redacted and OCR-clean |

## Carlos Milestone 1 screenshots

These artifacts document local Docker Compose, API, frontend, and version-control work only. They do not replace the pending Floci dashboard or GHCR Packages visual captures. The taskbar clocks are Pacific time; API `created_at` values are UTC.

| Figure | Extracted PNG | English caption |
|---|---|---|
| C1 | `carlos-fig01-docker-compose-api-postgres-redis.png` | API, PostgreSQL, and Redis containers running after `docker compose up --build`. |
| C2 | `carlos-fig02-api-health-check.png` | `/health` reports the API, database, and cache as `ok`. |
| C3 | `carlos-fig03-menu-get-menu.png` | `GET /menu` returns five products, with Croissant marked unavailable. |
| C4 | `carlos-fig04-order-2-created-before-restart.png` | Order #2 is created with HTTP 201 and a total of 150 before the API restart. |
| C5 | `carlos-fig05-api-container-restart.png` | Only the API container is restarted while PostgreSQL remains running. |
| C6 | `carlos-fig06-order-2-after-restart.png` | Order #2 is still available after the API restart. |
| C7 | `carlos-fig07-four-services-running.png` | All four services are running: web, API, PostgreSQL, and Redis. |
| C8 | `carlos-fig08-order-3-created-from-frontend.png` | Order #3 is created from the frontend with a total of MXN 150.00. |
| C9 | `carlos-fig09-order-2-lookup-after-refresh.png` | Order #2 is retrieved after refreshing the frontend. |
| C10 | `carlos-fig10-git-status-staged-files.png` | Staged files are reviewed before the commit; the real `.env` file is not staged. |
| C11 | `carlos-fig11-commit-and-push.png` | The `feature/app` branch is committed and pushed to the team repository. |

Extraction and privacy check: eleven embedded images were converted to PNG. Sixteen local terminal prompt regions were redacted. A final OCR pass over all 32 evidence PNGs found zero matches for AWS keys, GitHub tokens, JWTs, emails, 12-digit account identifiers, password/secret/token assignments, private-key markers, or other `@` tokens.

## CloudShell IAM simulation

- JSON evidence: `aws-iam-simulation-evidence.json`.
- Generated: `2026-11-29T07:47:34.049435+00:00`.
- Principal: `CCU4-M2-Policy-Simulation-Role`; region: `us-east-1`.
- SHA-256: `6d00b2acdf7cb8e1c790fe33cdbdada01db01b7768b2ce31617feca38255b42d`.
- Retrieved policy documents: `CCU4-Milestone2-Script-Policy` and `CCU4-RestrictEC2MicroInstances`; no retrieval errors.
- Preserved `PASS` results: `SIM-01`, `SIM-02`, `SIM-03`, `SIM-04`, `SIM-05`, `SIM-06`, `SIM-07`, `SIM-10`, `SIM-11`, `SIM-12`, `SIM-15`, `SIM-16`, `SIM-17`, `SIM-18`, `SIM-19`, and `SIM-20`.
- `FAIL` results: `SIM-08`/`SIM-09` were harness errors; `SIM-13`/`SIM-14` are optional hardening findings and are excluded from scoped completion.
- `BLOCKED` result: `SIM-21` reported `AllowedByOrganizations=false`; this is an organization-level restriction and was not bypassed.
- No simulation was repeated and no optional hardening proposal is submitted.

## Pending evidence

| Pending item | Responsible | Status |
|---|---|---|
| Floci dashboard evidence | Emilio provides the environment; Johana captures | Pending |
| GHCR Packages visual capture | Jesús or Emilio | Pending |
| Lambda IAM user with Lambda, SQS, S3, and CloudWatch Logs permissions | Johana, dependent on Carlos's exact AWS resource information | Pending |
| Delivered AWS Budget email evidence | Johana | Pending |
| Private key distribution confirmation | Team, outside the repository | Pending |

No pending item is marked complete in this scoped PR.
