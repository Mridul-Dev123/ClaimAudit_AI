def adjudicate(bill_item, clause_rule):
    """
    Deterministic logic to calculate amounts based on rule types.
    """
    billed_amount = bill_item.cost * bill_item.quantity
    
    if clause_rule['type'] == "EXCLUSION":
        return {
            "decision": "REJECTED",
            "approved_amount": 0,
            "rejected_amount": billed_amount,
            "manual_review": False
        }
    
    if clause_rule['type'] == "LIMIT":
        limit = clause_rule['limit_value']
        approved = min(billed_amount, limit)
        return {
            "decision": "PARTIAL" if approved < billed_amount else "APPROVED",
            "approved_amount": approved,
            "rejected_amount": billed_amount - approved,
            "manual_review": False
        }

    # If the rule is complex/ambiguous, flag for human
    return {"decision": "PENDING", "manual_review": True}