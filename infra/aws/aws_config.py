import json
import re
from copy import deepcopy
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
POLICY_FILE = BASE_DIR / "iam-policy-micro-only.json"
FULL_POLICY_FILE = BASE_DIR / "iam-policy.json"
BUDGET_FILE = BASE_DIR / "budget.json"
ALLOWED_TYPES = ("t2.micro", "t3.micro")
AWS_REGION = "us-east-2"
ALLOWED_REGION = AWS_REGION
PROJECT_TAG_KEY = "Project"
PROJECT_TAG_VALUE = "ccu4-final-grupo4"
M2_INSTANCE_ARN = f"arn:aws:ec2:{AWS_REGION}:*:instance/*"
M2_VPC_ARN = f"arn:aws:ec2:{AWS_REGION}:*:vpc/*"
EMAIL_PLACEHOLDER = "__AWS_BUDGET_EMAIL__"
REQUIRED_ALLOW_ACTIONS = {
    "ec2:DescribeInstances",
    "ec2:DescribeInstanceStatus",
    "ec2:DescribeImages",
    "ec2:DescribeSubnets",
    "ec2:DescribeVpcs",
    "ec2:DescribeSecurityGroups",
    "ec2:DescribeKeyPairs",
    "ec2:DescribeNetworkInterfaces",
    "ec2:RunInstances",
    "ec2:CreateTags",
    "ec2:TerminateInstances",
}
ALLOWED_ACTION_PREFIXES = ("ec2:",)
REQUIRED_M2_ALLOW_ACTIONS = {
    "ec2:Describe*",
    "ec2:RunInstances",
    "ec2:CreateTags",
    "ec2:TerminateInstances",
    "ec2:CreateSecurityGroup",
    "ec2:AuthorizeSecurityGroupIngress",
    "ec2:ModifyInstanceAttribute",
    "ssm:GetParameter",
}
DENIED_M2_SERVICE_ACTIONS = {"rds:*", "redshift:*", "elasticache:*"}


def load_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def statement_actions(statement):
    actions = statement.get("Action", [])
    return actions if isinstance(actions, list) else [actions]


def statement_resources(statement):
    resources = statement.get("Resource", [])
    return resources if isinstance(resources, list) else [resources]


def condition_values(statement, operator, key):
    values = statement.get("Condition", {}).get(operator, {}).get(key, [])
    return values if isinstance(values, list) else [values]


def has_request_project_tag(statement):
    return PROJECT_TAG_VALUE in condition_values(
        statement, "StringEquals", f"aws:RequestTag/{PROJECT_TAG_KEY}"
    )


def has_resource_project_tag(statement):
    return PROJECT_TAG_VALUE in condition_values(
        statement, "StringEquals", f"aws:ResourceTag/{PROJECT_TAG_KEY}"
    )


def find_statements(document, effect):
    return [s for s in document.get("Statement", []) if s.get("Effect") == effect]


def validate_policy(document):
    errors = []
    if document.get("Version") != "2012-10-17":
        errors.append("La versión de la política debe ser 2012-10-17")

    denies = find_statements(document, "Deny")
    allows = find_statements(document, "Allow")

    type_denies = [
        s for s in denies
        if "ec2:RunInstances" in statement_actions(s)
        and "StringNotEquals" in s.get("Condition", {})
        and "ec2:InstanceType" in s.get("Condition", {}).get("StringNotEquals", {})
    ]
    if not type_denies:
        errors.append("Falta un Deny con StringNotEquals sobre ec2:InstanceType")
    else:
        configured = type_denies[0]["Condition"]["StringNotEquals"]["ec2:InstanceType"]
        configured = configured if isinstance(configured, list) else [configured]
        if set(configured) != set(ALLOWED_TYPES):
            errors.append(f"Los tipos permitidos deben ser exactamente {', '.join(ALLOWED_TYPES)}")

    if not any(
        "ec2:RunInstances" in statement_actions(s)
        and s.get("Condition", {}).get("Null", {}).get("ec2:InstanceType") == "true"
        for s in denies
    ):
        errors.append("Falta un Deny cuando ec2:InstanceType no está presente en RunInstances")

    if not any(
        "ec2:ModifyInstanceAttribute" in statement_actions(s)
        and "ec2:InstanceType" in s.get("Condition", {}).get("StringNotEquals", {})
        for s in denies
    ):
        errors.append("Falta un Deny para redimensionar instancias a tipos no autorizados")

    if not any(
        s.get("Condition", {}).get("StringNotEquals", {}).get("aws:RequestedRegion") == ALLOWED_REGION
        for s in denies
    ):
        errors.append(f"Falta el Deny de regiones distintas a {ALLOWED_REGION}")

    granted = set()
    for statement in allows:
        for action in statement_actions(statement):
            if not action.startswith(ALLOWED_ACTION_PREFIXES):
                errors.append(f"acción fuera de EC2 en un Allow: {action}")
            granted.add(action)
    missing = REQUIRED_ALLOW_ACTIONS - granted
    if missing:
        errors.append("Faltan permisos para el auto-scaler: " + ", ".join(sorted(missing)))

    return errors


def action_covered(granted_actions, required_action):
    for action in granted_actions:
        if action == required_action:
            return True
        if action.endswith("*") and required_action.startswith(action[:-1]):
            return True
    return False


def validate_milestone2_policy(document):
    errors = []
    if document.get("Version") != "2012-10-17":
        errors.append("La versión de la política debe ser 2012-10-17")

    denies = find_statements(document, "Deny")
    allows = find_statements(document, "Allow")
    deny_actions = set()
    allow_actions = set()
    for statement in denies:
        deny_actions.update(statement_actions(statement))
    for statement in allows:
        allow_actions.update(statement_actions(statement))

    type_denies = [
        statement for statement in denies
        if "ec2:RunInstances" in statement_actions(statement)
        and "ec2:InstanceType" in statement.get("Condition", {}).get("StringNotEquals", {})
    ]
    if not type_denies:
        errors.append("Falta un Deny con StringNotEquals sobre ec2:InstanceType")
    else:
        for statement in type_denies:
            if M2_INSTANCE_ARN not in statement_resources(statement):
                errors.append("El Deny de tipos de RunInstances debe limitarse a instance/*")
            configured = condition_values(statement, "StringNotEquals", "ec2:InstanceType")
            if set(configured) != set(ALLOWED_TYPES):
                errors.append(f"Los tipos permitidos deben ser exactamente {', '.join(ALLOWED_TYPES)}")

    missing_type_denies = [
        statement for statement in denies
        if "ec2:RunInstances" in statement_actions(statement)
        and statement.get("Condition", {}).get("Null", {}).get("ec2:InstanceType") == "true"
    ]
    if not missing_type_denies:
        errors.append("Falta un Deny cuando ec2:InstanceType no está presente en RunInstances")
    else:
        for statement in missing_type_denies:
            if M2_INSTANCE_ARN not in statement_resources(statement):
                errors.append("El Deny de tipo ausente debe limitarse a instance/*")

    resize_denies = [
        statement for statement in denies
        if "ec2:ModifyInstanceAttribute" in statement_actions(statement)
        and "ec2:InstanceType" in statement.get("Condition", {}).get("StringNotEquals", {})
    ]
    valid_resize_deny = any(
        "InstanceType" in condition_values(statement, "StringEquals", "ec2:Attribute")
        and M2_INSTANCE_ARN in statement_resources(statement)
        and set(condition_values(statement, "StringNotEquals", "ec2:InstanceType")) == set(ALLOWED_TYPES)
        for statement in resize_denies
    )
    if not valid_resize_deny:
        errors.append("Falta un Deny de resize con ec2:Attribute, ec2:InstanceType y resource instance/*")

    if not any(
        ALLOWED_REGION in condition_values(statement, "StringNotEquals", "aws:RequestedRegion")
        for statement in denies
    ):
        errors.append(f"Falta el Deny de regiones distintas a {ALLOWED_REGION}")

    missing_denies = DENIED_M2_SERVICE_ACTIONS - deny_actions
    if missing_denies:
        errors.append("Faltan denegaciones explícitas: " + ", ".join(sorted(missing_denies)))

    sensitive_lifecycle_actions = {
        "ec2:RunInstances",
        "ec2:CreateTags",
        "ec2:TerminateInstances",
        "ec2:CreateSecurityGroup",
        "ec2:AuthorizeSecurityGroupIngress",
        "ec2:ModifyInstanceAttribute",
        "ssm:GetParameter",
    }
    for statement in allows:
        actions = statement_actions(statement)
        resources = statement_resources(statement)
        for action in actions:
            if not (action.startswith("ec2:") or action == "ssm:GetParameter"):
                errors.append(f"acción fuera del alcance permitido en un Allow: {action}")
            if action in sensitive_lifecycle_actions and "*" in resources:
                errors.append(f"{action} no debe usar Resource '*' en Milestone 2")

    required_tag_checks = [
        ("ec2:RunInstances", "request", M2_INSTANCE_ARN),
        ("ec2:CreateTags", "request", None),
        ("ec2:CreateSecurityGroup", "request", None),
        ("ec2:CreateSecurityGroup", "resource", M2_VPC_ARN),
        ("ec2:ModifyInstanceAttribute", "resource", M2_INSTANCE_ARN),
        ("ec2:TerminateInstances", "resource", M2_INSTANCE_ARN),
        ("ec2:AuthorizeSecurityGroupIngress", "resource", None),
    ]
    for action, tag_scope, required_resource in required_tag_checks:
        matches = [
            statement for statement in allows
            if action in statement_actions(statement)
            and (required_resource is None or required_resource in statement_resources(statement))
        ]
        checker = has_request_project_tag if tag_scope == "request" else has_resource_project_tag
        if not any(checker(statement) for statement in matches):
            errors.append(f"Falta la condición de etiqueta {PROJECT_TAG_KEY} para {action}")

    create_tag_allows = [
        statement for statement in allows
        if "ec2:CreateTags" in statement_actions(statement)
    ]
    if not any(
        has_request_project_tag(statement)
        and set(condition_values(statement, "StringEquals", "ec2:CreateAction")) >= {"RunInstances", "CreateSecurityGroup"}
        for statement in create_tag_allows
    ):
        errors.append("Falta un Allow de CreateTags con ec2:CreateAction para RunInstances y CreateSecurityGroup")
    if not any(
        has_request_project_tag(statement) and has_resource_project_tag(statement)
        for statement in create_tag_allows
    ):
        errors.append("Falta un Allow de CreateTags para recursos existentes con Project en la petición y en el recurso")
    for statement in create_tag_allows:
        create_actions = set(condition_values(statement, "StringEquals", "ec2:CreateAction"))
        tag_keys = set(condition_values(statement, "ForAllValues:StringEquals", "aws:TagKeys"))
        if not tag_keys or not tag_keys <= {"Project", "Name"}:
            errors.append("Todo Allow de CreateTags debe restringir aws:TagKeys a Project y Name")
        if create_actions and not has_request_project_tag(statement):
            errors.append("Todo Allow de CreateTags con ec2:CreateAction debe exigir aws:RequestTag/Project")
        if not create_actions and not (
            has_request_project_tag(statement) and has_resource_project_tag(statement)
        ):
            errors.append("Todo Allow de CreateTags sin ec2:CreateAction debe exigir Project en la petición y en el recurso")

    modify_allows = [
        statement for statement in allows
        if "ec2:ModifyInstanceAttribute" in statement_actions(statement)
    ]
    if not any(
        "InstanceType" in condition_values(statement, "StringEquals", "ec2:Attribute")
        and set(condition_values(statement, "StringEquals", "ec2:InstanceType")) == set(ALLOWED_TYPES)
        for statement in modify_allows
    ):
        errors.append("El Allow de ModifyInstanceAttribute debe usar ec2:Attribute y tipos permitidos")

    missing_allows = [
        action for action in sorted(REQUIRED_M2_ALLOW_ACTIONS)
        if not action_covered(allow_actions, action)
    ]
    if missing_allows:
        errors.append("Faltan permisos requeridos por Milestone 2: " + ", ".join(missing_allows))

    return errors


def validate_budget(document, require_email=True):
    errors = []
    if document.get("BudgetLimit", {}).get("Amount") != "1.00":
        errors.append("El límite del presupuesto debe ser 1.00 USD")
    if document.get("BudgetLimit", {}).get("Unit") != "USD":
        errors.append("La unidad del presupuesto debe ser USD")
    if document.get("TimeUnit") != "MONTHLY":
        errors.append("El periodo del presupuesto debe ser MONTHLY")
    if document.get("BudgetType") != "COST":
        errors.append("El tipo de presupuesto debe ser COST")

    notifications = document.get("NotificationsWithSubscribers", [])
    actual = [
        item for item in notifications
        if item.get("Notification", {}).get("NotificationType") == "ACTUAL"
    ]
    forecasted = [
        item for item in notifications
        if item.get("Notification", {}).get("NotificationType") == "FORECASTED"
    ]
    actual_thresholds = {
        item["Notification"].get("Threshold") for item in actual
    }
    if not {50, 80, 100}.issubset(actual_thresholds):
        errors.append("Deben existir notificaciones ACTUAL en 50, 80 y 100 por ciento")
    if not forecasted:
        errors.append("Debe existir una notificación FORECASTED al 100 por ciento")

    for item in notifications:
        subscribers = item.get("Subscribers", [])
        if not subscribers:
            errors.append("Toda notificación debe tener al menos un suscriptor")
        for subscriber in subscribers:
            address = subscriber.get("Address", "")
            if require_email and address != EMAIL_PLACEHOLDER and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", address):
                errors.append(f"Dirección de notificación inválida: {address!r}")

    return errors


def render_budget(document, email):
    rendered = deepcopy(document)
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email or ""):
        raise ValueError("El correo de notificación no es válido")
    for item in rendered.get("NotificationsWithSubscribers", []):
        for subscriber in item.get("Subscribers", []):
            if subscriber.get("Address") == EMAIL_PLACEHOLDER:
                subscriber["Address"] = email
    return rendered


def find_exposed_credentials(document):
    text = json.dumps(document)
    patterns = (
        r"AKIA[0-9A-Z]{16}",
        r"(?i)aws_secret_access_key\s*[:=]",
        r"(?i)password\s*[:=]\s*['\"][^'\"]{4,}",
    )
    return [pattern for pattern in patterns if re.search(pattern, text)]
