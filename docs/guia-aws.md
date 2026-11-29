# AWS IAM and Budget Guide - CCU4 Group 4

Responsible: Johana (SRE). Scope: completed Milestone 2 security and cost controls only. Optional hardening, simulation-only drafts, pending Lambda material, and later-milestone artifacts are excluded.

## Execution status

Two scoped policy documents and one budget template are versioned and validated offline. The live AWS account contains the policy `CCU4-RestrictEC2MicroInstances` and the budget `CCU4-Budget-1USD`; both were created from the AWS Console on 2026-11-27 with redacted evidence in `docs/evidencia/`.

The user completed the Milestone 2 IAM policy simulation in AWS CloudShell with `boto3`. The custom policy document was retrieved directly from AWS and evaluated with `simulate_custom_policy`; all four instance-type cases passed. The principal policy simulation returned `explicitDeny` with `AllowedByOrganizations=false`, documented as an organization-level authorization restriction reported by the simulator.

The scripts policy was attached to the dedicated test role according to user-supplied evidence. The Lambda IAM user remains pending Carlos's AWS resource information. No EC2 instance was launched, no further AWS resource was modified, and no Lambda IAM resource was applied. The AWS CLI is installed locally, but `boto3` is not installed locally and no AWS profile or access-key environment variable is set on this machine.

## Included files

| File | Purpose |
|---|---|
| `infra/aws/iam-policy-micro-only.json` | Reproducible guardrail matching the policy creation evidence: denies non-micro instance types, missing type, resize, and other regions |
| `infra/aws/iam-policy.json` | Milestone 2 candidate policy for the script principal: resource-scoped EC2 lifecycle, `Project=ccu4-final-grupo4` tag conditions, `ec2:Describe*`, `ssm:GetParameter`, and explicit RDS/Redshift/ElastiCache denials |
| `infra/aws/budget.json` | 1.00 USD monthly cost budget with four email notifications |
| `infra/aws/setup_iam.py` | Creates the legacy guardrail policy; simulation is the default |
| `infra/aws/setup_budget.py` | Creates the budget; simulation is the default |
| `infra/aws/verify.py` | Offline validation and optional read-only live validation |
| `infra/aws/aws_config.py` | Shared validators without external dependencies |
| `infra/aws/requirements.txt` | `boto3` for optional AWS scripts |

## IAM guardrail created in AWS

The live resource is `CCU4-RestrictEC2MicroInstances`. Its captured JSON shows an explicit `Deny` of `ec2:RunInstances` when `ec2:InstanceType` is not `t2.micro` or `t3.micro`. The local reproducible counterpart is `infra/aws/iam-policy-micro-only.json`.

This guardrail does not grant permissions by itself. It must be attached to a principal that already has the required execution permissions. The screenshot proves policy creation, not live denial behavior.

## Milestone 2 script policy candidate

`infra/aws/iam-policy.json` is the local candidate that covers the README requirement:

- Allows `ec2:RunInstances`, `ec2:CreateTags`, `ec2:TerminateInstances`, `ec2:CreateSecurityGroup`, `ec2:AuthorizeSecurityGroupIngress`, and `ec2:ModifyInstanceAttribute` on project-tagged resources.
- Scopes instance-type denials to `arn:aws:ec2:us-east-1:*:instance/*` so RunInstances auxiliary resources are not denied by `ec2:InstanceType` conditions.
- Uses `ec2:Attribute=InstanceType` and `ec2:InstanceType` for the resize denial and restricted resize allow.
- Requires `Project=ccu4-final-grupo4` on created resources through `aws:RequestTag/Project` and on existing resources through `aws:ResourceTag/Project`.
- Allows `ec2:Describe*` for discovery because Describe actions do not support resource-level permissions.
- Allows `ssm:GetParameter` only under `arn:aws:ssm:us-east-1:*:parameter/ccu4/*`; the exact parameter ARN must be confirmed before any authorized apply.
- Explicitly denies RDS, Redshift, and ElastiCache actions and EC2 calls outside `us-east-1`.

This corrected policy was attached to the dedicated test role according to the user's report and attachment screenshots. No further AWS change was made by the assistant.

## IAM policy simulation

The simulation was run by the user in AWS CloudShell with `boto3`. The custom policy document was retrieved directly from AWS and evaluated independently with `simulate_custom_policy`. No EC2 instance was launched and no AWS resource was modified.

| Simulated instance type | Result | Interpretation |
|---|---|---|
| `t2.micro` | `allowed` | Passed |
| `t3.micro` | `allowed` | Passed |
| `t3.small` | `explicitDeny` | Passed |
| `t3.large` | `explicitDeny` | Passed |

All four instance-type simulation tests passed. This validates the simulated custom policy behavior only. Attachment is documented separately; a live `RunInstances` denial and a real EC2 lifecycle are still not proven.

Screenshot reference: `docs/evidencia/AWS_M2_IAM_Policy_Simulation.png`. The image is OCR-clean and included as supporting evidence.

## Organization-level authorization restriction

The principal policy simulation returned `explicitDeny` with `AllowedByOrganizations=false`. This is recorded as an organization-level authorization restriction reported by the simulator. It is not presented as a result of the custom policy simulation and is not treated as a confirmed root cause without additional AWS-side evidence. No remediation was attempted.

## Executed simulation evidence

The user previously executed simulations in AWS CloudShell and preserved `docs/evidencia/aws-iam-simulation-evidence.json` as supporting evidence. The baseline four instance-type cases passed. No simulation was repeated for this PR.

Some records are harness errors, optional hardening findings, or organization-level restrictions. They are not used to claim scoped completion and no optional hardening proposal is submitted.

## Lambda IAM user - pending and excluded

The Lambda IAM user remains pending exact resource details from Carlos. Carlos must confirm the Lambda function name or ARN, SQS queue ARN, S3 receipts bucket ARN, CloudWatch log group ARN, region and account scope, event contract, and whether this should be an execution role rather than a user policy. No Lambda IAM resource was created from any draft.

## Budget

- Live resource: `CCU4-Budget-1USD`.
- Template: `infra/aws/budget.json`.
- Limit: 1.00 USD per month, type `COST`, currency USD.
- Notifications: `ACTUAL` at 50%, 80%, and 100%; `FORECASTED` at 100%.
- The tracked template contains only a placeholder address; no real address is stored in the repository.
- The console capture shows the rule configured, and the recipient was verified manually on 2026-11-28; actual email delivery is still unconfirmed.
- AWS Budgets only notify. They do not stop charges or terminate instances. Emilio's controller must terminate instances and enforce the 5-10 minute instance lifetime.

## Safe local validation

```powershell
python -m py_compile infra/aws/aws_config.py infra/aws/verify.py infra/aws/setup_iam.py infra/aws/setup_budget.py
python infra/aws/verify.py
python infra/aws/setup_iam.py
python infra/aws/setup_budget.py --email milestone2@example.com
```

Expected result: compilation succeeds, `verify.py` prints four `[OK]` lines plus `RESULT: OK`, and both setup scripts print the simulation message without any AWS call.

## Explicitly authorized AWS actions only

```powershell
python -m pip install -r infra/aws/requirements.txt
python infra/aws/verify.py --live --profile ccu4
python infra/aws/setup_iam.py --apply --profile ccu4
$env:AWS_BUDGET_EMAIL = "team-address@example.com"
python infra/aws/setup_budget.py --apply --profile ccu4
```

`--live` only validates policy documents and describes existing budgets. `--apply` creates the legacy guardrail or budget only; it does not attach policies, create EC2 instances, or apply pending drafts. Do not run these commands without explicit authorization.

## Verification criteria

1. `python infra/aws/verify.py` prints `RESULT: OK`.
2. The live `CCU4-RestrictEC2MicroInstances` document still matches the redacted 14:40 evidence.
3. `infra/aws/iam-policy.json` passes the Milestone 2 validator before any authorized apply.
4. Custom policy simulation in CloudShell is complete: `t2.micro` and `t3.micro` are `allowed`; `t3.small` and `t3.large` are `explicitDeny`.
5. The scripts policy is attached to `CCU4-M2-Policy-Simulation-Role` according to user-supplied evidence.
6. The Lambda IAM user remains pending Carlos's exact resource information and is not completed here.
7. Budget recipient verification is confirmed; delivered alert evidence remains pending.
8. `docs/evidencia/AWS_M2_IAM_Policy_Simulation.png` is OCR-clean and included as supporting evidence.
9. AWS Budgets is documented as notification-only, not a hard spending limit.
10. Optional hardening and later-milestone artifacts are excluded from this PR.
