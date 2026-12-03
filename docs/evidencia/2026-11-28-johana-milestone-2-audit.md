# Johana Milestone 2 Audit - 2026-11-28 with 2026-11-29 addendum

- Time: 2026-11-28 21:45 -08:00; CloudShell result review added 2026-11-29.
- Responsible: Johana (SRE).
- Scope: read-only repository audit plus safe local IAM/Budget documentation and validation. User-supplied CloudShell simulation, attachment evidence and the executed 21-case JSON review are documented separately.
- During the audited session, no AWS resource was created, modified, deleted or attached by the assistant. The user later reported that both IAM policies were attached to the dedicated test role. No EC2 instance was launched. No credential value was requested, printed or stored.

## Audit commands and observable results

| Command | Result |
|---|---|
| `git status --short` | Existing final-report deliverables remain modified/untracked and were preserved |
| `git branch --show-current` | `feature/johana-sre` |
| `git log --oneline --decorate -12 --all` | Branch head `71a20fc`; commits `08588be`, `0a8e9a3`, `28a250d`, `cd6ffea` |
| `git fetch origin` | `origin/main` advanced from `55044eb` to `fb9b795` |
| `git show origin/main:README.md` | Original/current main README contains explicit Milestone 2 responsibilities and requirements |
| `git diff origin/main feature/johana-sre -- README.md` | The feature branch README is stale relative to `origin/main`; no merge was performed |
| `gh pr view 3` | PR #3 is open, draft, base `main`, head `feature/johana-sre`; four CI checks are `SUCCESS`; GitGuardian check is `FAILURE` |
| `gh api actions/runs` | Latest branch CI for `71a20fc` is successful; latest `main` CI for `fb9b795` is successful |
| `git diff --check` | Existing final-report Markdown files report CRLF conversion warnings and trailing whitespace in front-matter lines; no changes were made to remove them |
| AWS tool check | AWS CLI installed at `C:\Program Files\Amazon\AWSCLIV2\aws.exe`; `boto3` not found; `AWS_PROFILE` unset; `AWS_ACCESS_KEY_ID` unset |

## Requirement comparison

The current `origin/main` README assigns Johana these Milestone 2 items:

- IAM policy restricting `ec2:RunInstances` to `t2.micro`/`t3.micro`, with the required EC2, tagging, security-group and SSM actions and explicit RDS/Redshift/ElastiCache blocking.
- IAM permissions for the Lambda principal covering Lambda, SQS, S3 and CloudWatch Logs.
- A 1.00 USD budget with email notification and capture.
- Private key distribution, which cannot be verified from the repository and must not be recorded in chat.
- Policy stored at `infra/aws/iam-policy.json`.
- Evidence in `docs/evidencia/` and a Milestone 2 report.

The live AWS Console evidence from 2026-11-27 proves creation of `CCU4-RestrictEC2MicroInstances` and `CCU4-Budget-1USD`. The 2026-11-28 CloudShell simulation proves the evaluated custom policy behavior for four instance-type cases. The user later reported attachment of both IAM policies to a dedicated test role and supplied attachment screenshots; this is recorded separately from the simulator results. Live `RunInstances` denial behavior, delivered email, EC2 lifecycle logs and Lambda resources remain unproven.

## Safe local changes

| File | Change |
|---|---|
| `infra/aws/iam-policy.json` | Added Milestone 2 candidate policy with full required allow-list, SSM scope, and explicit RDS/Redshift/ElastiCache denials |
| `infra/aws/lambda-iam-policy.json` | Added draft Lambda principal policy for Lambda, SQS, S3 and CloudWatch Logs |
| `infra/aws/aws_config.py` | Added offline validators for the two new policy drafts |
| `infra/aws/verify.py` | Extended offline validation to all IAM documents and optional read-only live validation for all three policies |
| `docs/guia-aws.md` | Rewritten in English with status, scope, commands and limitations |
| `docs/reportes-milestones.md` | Rewritten in English with truthful Milestone 2-4 status |
| `docs/integracion.md` | Rewritten in English and extended with integration log contracts |
| `docs/evidencia/README.md` | Rewritten in English and extended with exact pending evidence filenames, owners and destinations |
| `docs/matriz-pruebas.md` | Updated in English with the current validation matrix |
| `docs/reporte-final.md` | Updated in English with current status and external pending items |
| `docs/checklist-entrega-final.md` | Updated in English with the Milestone 2 audit addendum |

Neither new IAM file was applied to AWS. The live guardrail remains the resource documented on 2026-11-27.

## Safe validation results

| Validation | Result |
|---|---|
| `python -m py_compile infra/aws/aws_config.py infra/aws/verify.py infra/aws/setup_iam.py infra/aws/setup_budget.py infra/aws/simulate_m2_iam.py` | Exit code 0 |
| `python infra/aws/verify.py` | Six `[OK]` lines and `RESULT: OK` on 2026-11-29 |
| `python infra/aws/setup_iam.py` | Legacy guardrail validated; simulation message; no AWS call |
| `python infra/aws/setup_budget.py --email milestone2@example.com` | Budget validated; simulation message; no AWS call |
| JSON parse of five IAM/Budget files | `JSON_OK=5` |
| `python infra/aws/verify.py --live` | Not executed: `boto3` is not installed and no AWS profile/credentials are configured |
| Gitleaks `--no-git --redact` filesystem scan | 13 findings in ignored local files only: `infra/monitoring/.env` and `loadtest/.venv/`; `git check-ignore` confirms both patterns and `git ls-files` confirms they are untracked |
| Gitleaks Git-aware scan with `--redact` | `no leaks found` across 12 commits |
| `gh pr checks 3` | Four CI checks pass; GitGuardian Security Checks still fails because of incident 41459752 |

## AWS CloudShell IAM policy simulation

The user completed the Milestone 2 IAM policy simulation in AWS CloudShell with `boto3`. The custom IAM policy document was retrieved directly from AWS and evaluated independently with `simulate_custom_policy`. No EC2 instance was launched and no AWS resource was modified.

| Simulated instance type | Result | Status |
|---|---|---|
| `t2.micro` | `allowed` | Passed |
| `t3.micro` | `allowed` | Passed |
| `t3.small` | `explicitDeny` | Passed |
| `t3.large` | `explicitDeny` | Passed |

All four instance-type policy simulation tests passed. This evidence validates simulated custom-policy behavior only. It does not prove a live `RunInstances` denial or a real EC2 lifecycle.

Screenshot reference supplied by the user: `docs/evidencia/AWS_M2_IAM_Policy_Simulation.png`. The file is present in the working tree as of the follow-up screenshot audit. Filename presence and reference consistency are verified; visual content and redaction must still be confirmed by the user before submission.

## Policy attachment and screenshot audit

The user reported that both IAM policies were created and attached to the dedicated test role. The following user-supplied files were found in `docs/evidencia/` and added to the evidence index:

| File | Purpose recorded from the supplied artifact name and user report |
|---|---|
| `2026-11-28-iam-test-principal.png` | Dedicated IAM simulation principal |
| `2026-11-28-iam-guardrail-attachment.png` | Legacy guardrail attachment |
| `2026-11-28-iam-policy-attachment.png` | Milestone 2 policy attachment |
| `2026-11-28-budget-recipient-active.png` | Budget recipient verification status |
| `AWS_M2_IAM_Policy_Simulation.png` | CloudShell custom-policy simulation results |
| `AWS_M2_Additional_Simulations.png` | User-supplied screenshot associated with the additional CloudShell simulations; visual content and redaction pending confirmation |

Referenced screenshot files still missing from the working tree:

- `docs/evidencia/2026-11-28-budget-email.png`
- `docs/evidencia/2026-11-28-floci-dashboard.png`
- `docs/evidencia/2026-11-28-ghcr-packages.png`
- `docs/evidencia/2026-11-28-gitguardian-closed.png`
- `docs/evidencia/2026-11-28-iam-attachment-denial.png`
- `docs/evidencia/2026-11-28-reverse-proxy-chaos.png`

Attachment evidence does not replace a controlled live denial test. `docs/evidencia/2026-11-28-iam-attachment-denial.png` remains pending authorization.

## CreateTags review

The deployed Milestone 2 policy allows `ec2:CreateTags` when `aws:RequestTag/Project=ccu4-final-grupo4` and only `Project`/`Name` tag keys are present. It does not require `aws:ResourceTag/Project` on the target resource. The executed CloudShell evidence confirmed the gap: `SIM-13` returned `allowed` on the isolated policy and `SIM-14` returned `allowed` with all attached policies, while both expected `implicitDeny`. Cases `SIM-10` through `SIM-14` distinguish approved tagging, wrong-project tagging and retagging of pre-existing untagged resources. The deployed policy was not changed. A local least-privilege correction is proposed in `infra/aws/iam-policy-hardening-proposal.json` and detailed below.

## Lambda IAM policy information required from Carlos

`infra/aws/lambda-iam-policy.json` remains a local draft. Before applying or simulating it, Carlos must provide the Lambda function name or ARN, SQS queue ARN, S3 receipts bucket ARN, CloudWatch log group ARN, region and account scope, event contract, and confirmation of whether the policy belongs on a Lambda execution role rather than a user or test role.

## Organization-level authorization restriction

The principal policy simulation returned `explicitDeny` with `AllowedByOrganizations=false`. In the executed 21-case JSON, `SIM-21` is `BLOCKED` with `organization_decisions=[false]` and the note that the restriction is informational and left unchanged. This is documented separately as an organization-level authorization restriction reported by the simulator. It is not recorded as an outcome of the custom policy simulation and is not treated as a confirmed root cause without additional AWS-side evidence. No remediation, bypass or AWS Organizations change was attempted.

## Remaining Milestone 2 gaps

- Emilio: restore or provide `infra/aws/aws_nodes.py`, run the authorized EC2 create/get-IP/terminate test, capture timestamps and confirm no live node with `list`.
- Carlos: provide SQS/S3 resources, Lambda implementation, API event contract and CloudWatch log capture.
- Jesús: confirm rolling update and reverse proxy design.
- Johana with Emilio: capture a controlled live denial only with explicit authorization; both policies are already attached to the test role, and simulation does not replace this test.
- Johana: verify the visual content and redaction of `docs/evidencia/AWS_M2_IAM_Policy_Simulation.png` and `docs/evidencia/AWS_M2_Additional_Simulations.png`; keep the organization-level `explicitDeny` finding separate.
- Johana: after authorization, rerun CloudShell with the corrected `DescribeInstances` resource scope and simulate the local hardening proposal before any AWS policy change.
- Johana: capture a real delivered Budget alert; recipient verification is reported complete, but delivery remains unconfirmed and AWS Budgets is not a hard limit.
- Team: resolve GitGuardian incident 41459752 in the dashboard without history rewriting.

## Executed read-only simulation script

`infra/aws/simulate_m2_iam.py` was executed in AWS CloudShell. It retrieved attached policy documents dynamically from `CCU4-M2-Policy-Simulation-Role`, split statements into valid simulation documents, ran 20 custom-policy cases plus one informational organization check, and wrote sanitized JSON evidence without account IDs, emails or principal ARNs. It performed no AWS mutation.

Evidence file: `docs/evidencia/aws-iam-simulation-evidence.json`.

| Metadata | Value |
|---|---|
| Schema | `ccu4-m2-iam-simulation/v1` |
| Generated at | `2026-11-29T07:47:34.049435+00:00` |
| Region | `us-east-1` |
| Principal | `CCU4-M2-Policy-Simulation-Role` |
| Retrieved sources | `CCU4-Milestone2-Script-Policy`, `CCU4-RestrictEC2MicroInstances` |
| Retrieval errors | None |
| Overall | `FAIL` |
| Summary | 16 `PASS`, 4 `FAIL`, 1 `BLOCKED` |
| SHA-256 | `6d00b2acdf7cb8e1c790fe33cdbdada01db01b7768b2ce31617feca38255b42d` |

The original JSON is historical evidence and was not edited after review. The 16 successful cases remain exactly as executed: `SIM-01`, `SIM-02`, `SIM-03`, `SIM-04`, `SIM-05`, `SIM-06`, `SIM-07`, `SIM-10`, `SIM-11`, `SIM-12`, `SIM-15`, `SIM-16`, `SIM-17`, `SIM-18`, `SIM-19` and `SIM-20`.

| Case | Executed status | Review conclusion |
|---|---|---|
| `SIM-08` | `FAIL`, expected `allowed`, actual `implicitDeny` | Test harness error: `ec2:DescribeInstances` was simulated with `ResourceArns=["arn:aws:ec2:us-east-1:*:instance/*"]`. EC2 `Describe*` actions do not support resource-level permissions, so the correct resource is `"*"`. The local script was corrected; a CloudShell rerun is required. |
| `SIM-09` | `FAIL`, expected `explicitDeny`, actual `implicitDeny` | Same `ResourceArn` problem as `SIM-08`. With `"*"`, `DenyOtherRegions` should be evaluated for `eu-west-1`; a CloudShell rerun is required. |
| `SIM-13` | `FAIL`, expected `implicitDeny`, actual `allowed` | Real hardening finding. The isolated policy allowed retagging an untagged pre-existing instance because it checked only `aws:RequestTag/Project` and `aws:TagKeys`. |
| `SIM-14` | `FAIL`, expected `implicitDeny`, actual `allowed` | Real hardening finding with all attached policies. The effective policy set did not prevent the same untagged-resource retagging. |
| `SIM-21` | `BLOCKED`, `AllowedByOrganizations=false` | Informational organization-level restriction. It was not bypassed and is not a custom-policy failure. |

## Mandatory requirements versus hardening tests

The `origin/main` README defines the mandatory professor requirements for Johana. The following separation is preserved in the technical report and test matrix.

| Classification | Items | Evidence status |
|---|---|---|
| Mandatory professor requirements | `ec2:RunInstances` restricted to `t2.micro`/`t3.micro`; `ec2:Describe*`; `ec2:TerminateInstances`; `ec2:CreateTags`; `ec2:CreateSecurityGroup`; `ec2:AuthorizeSecurityGroupIngress`; `ssm:GetParameter`; explicit RDS/Redshift/ElastiCache denials; policy at `infra/aws/iam-policy.json`; Lambda/SQS/S3/CloudWatch Logs permissions; 1.00 USD budget with email notification; evidence and report | Baseline cases `SIM-01` to `SIM-04`, approved `CreateTags`, SSM and supporting-resource cases, and managed-service denials are executed and preserved. Live denial, delivered email, EC2 lifecycle and Lambda resources remain pending. |
| Additional team security hardening | Missing instance type, resize checks, region checks, wrong-project tags, untagged-resource retagging, outside-SSM scope, organization check and local hardening proposal | `SIM-05`, `SIM-06`, `SIM-07`, `SIM-11`, `SIM-12`, `SIM-15`, `SIM-16`, `SIM-18`, `SIM-19` and `SIM-20` passed. `SIM-08`/`SIM-09` need corrected reruns; `SIM-13`/`SIM-14` require policy hardening; `SIM-21` remains `BLOCKED`. |

The mandatory `ec2:Describe*` permission is separate from the additional regional restriction tested by `SIM-08`/`SIM-09`. A failed hardening test must not be reported as a failed professor requirement.

## Least-privilege `CreateTags` correction

`infra/aws/iam-policy-hardening-proposal.json` is a local proposal only. It preserves the deployed policy's EC2 lifecycle permissions and replaces the single broad `AllowCreateProjectTags` statement with:

| SID | Purpose |
|---|---|
| `DenyCreateTagsOutsideProjectLifecycle` | Explicitly denies `ec2:CreateTags` when the target lacks `aws:ResourceTag/Project=ccu4-final-grupo4` and the call is not part of `RunInstances` or `CreateSecurityGroup`. The explicit deny also overrides any broader attached legacy allow. |
| `AllowCreateTagsDuringResourceCreation` | Allows creation-time `Project`/`Name` tags for `RunInstances` and `CreateSecurityGroup`, with `aws:RequestTag/Project` and `aws:TagKeys` restrictions. This preserves legitimate EC2 provisioning. |
| `AllowCreateTagsOnProjectResources` | Allows later tag changes only on resources already tagged with `aws:ResourceTag/Project=ccu4-final-grupo4`, while still requiring the requested `Project` tag to be the approved value. |

The proposal was validated locally with `python infra/aws/verify.py` and passes together with all existing documents. It was not applied to AWS, no policy version was created, no attachment was changed, and no instance was launched. Before applying it, the team must simulate it in CloudShell, review IAM ValidatePolicy findings, and obtain explicit authorization.

No commit, push, merge, force push or change to `main` was performed.
