from collections.abc import Mapping
from typing import Any


def _read_value(source: Any, field_name: str, default: Any = None) -> Any:
    if isinstance(source, Mapping):
        return source.get(field_name, default)
    return getattr(source, field_name, default)


def adjudicate(bill_item, clause_rule):
    """Apply deterministic policy rules to a single bill line item."""
    cost = float(_read_value(bill_item, "cost", 0) or 0)
    quantity = int(_read_value(bill_item, "quantity", 1) or 1)
    billed_amount = round(cost * quantity, 2)

    rule_type = str(
        _read_value(clause_rule, "type", _read_value(clause_rule, "rule_type", "UNKNOWN"))
    ).upper()

    if rule_type == "EXCLUSION":
        return {
            "decision": "REJECTED",
            "approved_amount": 0.0,
            "rejected_amount": billed_amount,
            "manual_review": False,
        }

    if rule_type == "LIMIT":
        limit_value = _read_value(clause_rule, "limit_value")
        if limit_value is None:
            return {
                "decision": "PENDING",
                "approved_amount": 0.0,
                "rejected_amount": billed_amount,
                "manual_review": True,
            }

        approved_amount = round(min(billed_amount, float(limit_value)), 2)
        return {
            "decision": "PARTIAL" if approved_amount < billed_amount else "APPROVED",
            "approved_amount": approved_amount,
            "rejected_amount": round(billed_amount - approved_amount, 2),
            "manual_review": False,
        }

    if rule_type in {"COVERED", "INCLUSION"}:
        return {
            "decision": "APPROVED",
            "approved_amount": billed_amount,
            "rejected_amount": 0.0,
            "manual_review": False,
        }

    return {
        "decision": "PENDING",
        "approved_amount": 0.0,
        "rejected_amount": billed_amount,
        "manual_review": True,
    }
