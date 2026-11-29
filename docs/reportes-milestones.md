# Milestone Reports - Johana M1/M2

Status: final scoped PR preparation for Johana's Milestone 1 and Milestone 2 responsibilities under `origin/main:README.md`. Only completed, observable, in-scope work is claimed. Optional hardening and later-milestone artifacts are excluded.

## Milestone 1 - Base and pipeline

| Responsible | Expected deliverable | Observable status |
|---|---|---|
| Emilio | Repository structure, API contract, Floci example test, and stack deployment with GHCR images | Repository structure, `docs/api.md`, and `infra/floci/` definitions are present; no visual Floci dashboard/deployment evidence is available |
| Jesús | CI pipeline with validation, smoke test, image build, and GHCR push | Complete: `.github/workflows/ci.yml` implements all four stages and pipeline logs prove the run; visual GHCR Packages capture remains pending |
| Carlos | Stateless API with Postgres/Redis and `/health`, frontend, Dockerfiles, and Compose | Complete: code is present and eleven supplied screenshots prove local API, frontend, and restart behavior; redacted PNGs are embedded in `docs/reporte-milestone-1.md` |
| Johana | Pipeline captures, evidence index, and Milestone 1 report | Pipeline capture and `docs/reporte-milestone-1.md` are present; Floci dashboard capture is pending and must come from Emilio's environment |

Carlos's eleven screenshots document local Docker Compose work; they do not substitute for the Floci or GHCR Packages visual captures.

## Milestone 2 - AWS scripts and serverless

| Responsible | Expected deliverable | Observable status |
|---|---|---|
| Emilio | boto3 scripts to create, configure, and terminate instances | Pending: no lifecycle script evidence or terminal capture with creation/termination timestamps is present |
| Carlos | Lambda that writes receipts to S3 | Pending: no Lambda implementation, storage contract evidence, or CloudWatch log capture is present |
| Johana | IAM and Budget controls that limit script cost | In scope: IAM policy, Budget configuration, live IAM/Budget captures, AWS guide, and milestone reports are present and validated locally. The scripts policy is attached to the test role according to user-supplied evidence. The Lambda IAM user remains pending Carlos's exact resource information. No AWS resource was modified and no optional hardening work is submitted |
| Jesús | Rolling update in Floci and reverse proxy design | CI builds and pushes images, but rolling update and dynamic proxy routing are not verified in this branch |

## Included AWS evidence

- `docs/evidencia/AWS_IAM_Policy.png`: live policy creation.
- `docs/evidencia/AWS_Budget_Alarm.png`: live budget configuration.
- `docs/evidencia/2026-11-27-1440-aws-iam-budget.md`: limitations of the AWS evidence.
- `docs/evidencia/aws-iam-simulation-evidence.json`: supporting CloudShell simulation evidence only; optional hardening cases are excluded from scoped completion.
- `docs/evidencia/AWS_M2_IAM_Policy_Simulation.png`: baseline simulation screenshot; OCR-clean.
- `docs/evidencia/2026-11-28-iam-test-principal.png`, `docs/evidencia/2026-11-28-iam-guardrail-attachment.png`, and `docs/evidencia/2026-11-28-iam-policy-attachment.png`: supporting attachment evidence; account identifiers redacted and OCR-clean.
- `docs/evidencia/2026-11-28-budget-recipient-active.png`: recipient verification evidence; recipient token redacted and OCR-clean.

## Pending responsibilities

- Floci dashboard evidence: pending from Emilio's environment.
- GHCR Packages screenshot: pending from Jesús or Emilio.
- Lambda IAM user: pending Carlos's exact SQS, S3, Lambda, and CloudWatch Logs resource information.
- Delivered AWS Budget email evidence: pending.
- Private key distribution confirmation: must be confirmed outside the repository.

Tasks assigned to Emilio, Carlos, and Jesús remain their responsibilities and are not implemented here. No optional hardening rerun was performed and no hardening proposal is submitted.
