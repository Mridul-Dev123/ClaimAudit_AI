import pytest
from backend.services.adjudicator import adjudicate

def test_exclusion_rule():
    bill = {"cost": 100, "quantity": 1}
    rule = {"type": "EXCLUSION"}
    result = adjudicate(bill, rule)
    assert result['decision'] == "REJECTED"
    assert result['approved_amount'] == 0