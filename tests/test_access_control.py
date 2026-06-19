import os
import sys
from unittest.mock import patch


sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.access_control import AccessController, RateLimiter, CostEnforcer


POLICY_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data",
    "access_control.json",
)


def test_access_controller_loads_policy():
    controller = AccessController(POLICY_PATH)

    assert "roles" in controller.policy
    assert "sensitive_fields" in controller.policy
    assert controller.audit_log == []


def test_can_view_document_enforces_sensitivity_rules():
    controller = AccessController(POLICY_PATH)

    assert controller.can_view_document("engineer", {"sensitivity": "public"}) is True
    assert controller.can_view_document("engineer", {"sensitivity": "confidential"}) is False
    assert controller.can_view_document("finance", {"sensitivity": "restricted"}) is True
    assert controller.can_view_document("intern", {"sensitivity": "public"}) is False


def test_redact_response_removes_sensitive_values_for_unauthorized_role():
    controller = AccessController(POLICY_PATH)
    response = 'Employee salary: $100,000. ssn: 123-45-6789. "address": "1 Main St"'

    redacted = controller.redact_response("engineer", response)

    assert "$100,000" not in redacted
    assert "123-45-6789" not in redacted
    assert "1 Main St" not in redacted
    assert redacted.count("[REDACTED]") >= 3


def test_log_access_and_filter_documents_record_audit_entries():
    controller = AccessController(POLICY_PATH)
    documents = [
        {"id": "doc-1", "sensitivity": "public"},
        {"id": "doc-2", "sensitivity": "restricted"},
    ]

    allowed_documents = controller.filter_documents("engineer", documents)
    audit_log = controller.get_audit_log()

    assert allowed_documents == [{"id": "doc-1", "sensitivity": "public"}]
    assert len(audit_log) == 2
    assert audit_log[0]["resource"] == "doc-1"
    assert audit_log[1]["allowed"] is False
    assert "timestamp" in audit_log[0]


def test_rate_limiter_blocks_after_limit_and_recovers_after_window():
    limiter = RateLimiter(max_queries_per_minute=2)

    with patch("app.access_control.time", side_effect=[0, 10, 20, 61]):
        assert limiter.is_allowed("user-1") is True
        assert limiter.is_allowed("user-1") is True
        assert limiter.is_allowed("user-1") is False
        assert limiter.is_allowed("user-1") is True


def test_get_remaining_queries_uses_last_minute_only():
    limiter = RateLimiter(max_queries_per_minute=3)

    with patch("app.access_control.time", side_effect=[0, 10, 70, 70]):
        assert limiter.is_allowed("user-1") is True
        assert limiter.is_allowed("user-1") is True
        assert limiter.get_remaining_queries("user-1") == 2


def test_cost_enforcer_blocks_when_budget_exceeded():
    enforcer = CostEnforcer()

    assert enforcer.can_afford_query("new-user", 10.0) is True

    enforcer.add_cost("user-1", "engineer", 95.0)
    assert enforcer.can_afford_query("user-1", 4.0) is True
    assert enforcer.can_afford_query("user-1", 6.0) is False
    assert enforcer.get_budget_remaining("user-1") == 5.0


def test_cost_enforcer_tracks_role_normalization():
    enforcer = CostEnforcer()

    enforcer.add_cost("user-2", " Manager ", 100.0)

    assert enforcer.user_spending["user-2"]["role"] == "manager"
    assert enforcer.get_budget_remaining("user-2") == 400.0