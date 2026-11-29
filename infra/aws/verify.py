import argparse
import json

from aws_config import (
    BUDGET_FILE,
    FULL_POLICY_FILE,
    POLICY_FILE,
    find_exposed_credentials,
    load_json,
    validate_budget,
    validate_milestone2_policy,
    validate_policy,
)


def offline_checks():
    documents = [
        (POLICY_FILE.name, load_json(POLICY_FILE), validate_policy),
        (FULL_POLICY_FILE.name, load_json(FULL_POLICY_FILE), validate_milestone2_policy),
    ]
    errors = []
    for name, document, validator in documents:
        errors += [f"{name}: {item}" for item in validator(document)]
        errors += [f"{name} exposed credentials: {item}" for item in find_exposed_credentials(document)]

    budget = load_json(BUDGET_FILE)
    errors += [f"Budget: {item}" for item in validate_budget(budget, require_email=False)]
    errors += [f"Budget exposed credentials: {item}" for item in find_exposed_credentials(budget)]

    print(f"[OK] Valid JSON: {', '.join(name for name, _, _ in documents)}, {BUDGET_FILE.name}")
    print("[OK] Legacy guardrail denies non-micro types, missing type, resize and other regions")
    print("[OK] Milestone 2 policy uses scoped EC2 resources, project tags, Describe*, SSM and managed-service denials")
    print("[OK] Budget template has a 1.00 USD monthly limit and four notifications")
    return errors


def live_checks(profile):
    import boto3

    session = boto3.Session(profile_name=profile)
    iam = session.client("iam")
    documents = [
        (POLICY_FILE.name, POLICY_FILE),
        (FULL_POLICY_FILE.name, FULL_POLICY_FILE),
    ]
    errors = []
    for name, path in documents:
        result = iam.validate_policy(PolicyDocument=json.dumps(load_json(path)))
        findings = result.get("Findings", [])
        print(f"IAM ValidatePolicy {name}: {len(findings)} findings")
        for finding in findings:
            print(f"  {finding.get('FindingType')}: {finding.get('IssueDetails', {}).get('Text', '')}")
        errors += [
            f"IAM {name}: {finding['IssueDetails']['Text']}"
            for finding in findings
            if finding.get("FindingType") == "ERROR"
        ]

    budget = load_json(BUDGET_FILE)
    client = session.client("budgets", region_name="us-east-1")
    account_id = session.client("sts").get_caller_identity()["Account"]
    response = client.describe_budget(AccountId=account_id, BudgetName=budget["BudgetName"])
    described = response["Budget"]
    print(
        "Remote budget: "
        f"{described['BudgetLimit']['Amount']} {described['BudgetLimit']['Unit']} "
        f"({described['TimeUnit']})"
    )
    notifications = client.describe_notifications_for_budget(
        AccountId=account_id,
        BudgetName=budget["BudgetName"],
    )
    print(f"Remote notifications: {len(notifications.get('Notifications', []))}")
    return errors


def main():
    parser = argparse.ArgumentParser(description="Verify IAM and AWS Budget without creating resources.")
    parser.add_argument("--live", action="store_true", help="query AWS read-only; requires credentials and authorization")
    parser.add_argument("--profile", default=None, help="AWS CLI profile to use")
    args = parser.parse_args()

    errors = offline_checks()
    if args.live:
        try:
            errors += live_checks(args.profile)
        except Exception as error:
            print(f"Live verification could not be completed: {error}")
            raise SystemExit(1) from error

    if errors:
        print("RESULT: FAILED")
        for error in errors:
            print(" - " + error)
        raise SystemExit(1)
    print("RESULT: OK")


if __name__ == "__main__":
    main()
