"""
Week 6: Access Control, Rate Limiting & Cost Enforcement Starter Template

Implement three guardrails:
1. AccessController - role-based document/field access control
2. RateLimiter - limit queries per minute per user
3. CostEnforcer - enforce budget limits per role
"""

import json
import logging
import re
from typing import Dict, Any, List
from datetime import datetime
from time import time

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ============================================================================
# TASK 1: Implement AccessController
# ============================================================================

class AccessController:
    """Enforce role-based access control."""

    def __init__(self, access_policy_path: str):
        """Load access control policy.

        TODO:
        1. Load JSON policy from access_policy_path
        2. Store in self.policy
        3. Initialize audit_log list for tracking access attempts
        """
        self.policy = {}
        self.audit_log = []
        with open(access_policy_path, "r") as f:
            self.policy = json.load(f)

    def can_view_document(self, role: str, document: Dict[str, Any]) -> bool:
        """Check if role can view document based on sensitivity level.

        TODO: Implement document visibility rules
        - Check document's sensitivity level (public/internal/confidential/restricted)
        - Check if role has permission for that sensitivity
        - Example:
          * public → all roles can view
          * internal → engineer, manager, hr, finance, executive
          * confidential → manager, hr, finance, executive
          * restricted → executive, finance only
        """
        normalized_role = (role or "").strip().lower()
        sensitivity = str(document.get("sensitivity", "")).strip().lower()

        # Fail closed for unknown roles or missing/unknown sensitivity labels.
        if normalized_role not in self.policy.get("roles", {}):
            return False

        sensitivity_visibility = {
            "public": {"engineer", "manager", "hr", "finance", "executive"},
            "internal": {"engineer", "manager", "hr", "finance", "executive"},
            "confidential": {"manager", "hr", "finance", "executive"},
            "restricted": {"finance", "executive"},
        }

        allowed_roles = sensitivity_visibility.get(sensitivity)
        if allowed_roles is None:
            return False

        return normalized_role in allowed_roles


    def can_view_field(self, role: str, field_name: str) -> bool:
        """Check if role can view a sensitive field.

        TODO: Check self.policy["sensitive_fields"]
        - Look up field in policy
        - Check if role is in visibility list
        - Example: salary field visible to ["manager", "hr"] only
        """
        normalized_role = (role or "").strip().lower()
        normalized_field = (field_name or "").strip().lower()

        if normalized_role not in self.policy.get("roles", {}):
            return False

        sensitive_fields = self.policy.get("sensitive_fields", {})
        field_info = sensitive_fields.get(normalized_field)
        if field_info is None:
            return True

        allowed_roles = {
            visible_role.strip().lower()
            for visible_role in field_info.get("visibility", [])
        }
        return normalized_role in allowed_roles

    def redact_response(self, role: str, response: str) -> str:
        """Redact sensitive fields from response.

        TODO: Find and replace sensitive fields
        1. Identify which fields role cannot view
        2. Use regex to find those fields in response
        3. Replace values with "[REDACTED]"
        4. Return modified response
        """
        normalized_role = (role or "").strip().lower()
        sensitive_fields = self.policy.get("sensitive_fields", {})
        redacted_response = response or ""
        
        # Identify fields that role cannot view and should be redacted
        fields_to_redact = {
            field_name
            for field_name, field_info in sensitive_fields.items()
            if normalized_role not in {
                visible_role.strip().lower()
                for visible_role in field_info.get("visibility", [])
            } and field_info.get("redact", True)
        }
        
        # Replace sensitive field values in response with [REDACTED]
        for field_name in fields_to_redact:
            escaped = re.escape(field_name)
            # Handle quoted key-value: "field": "value"
            redacted_response = re.sub(
                rf'(["\']){escaped}\1\s*:\s*(["\'])([^"\']+)\2',
                lambda m, fn=field_name: f'{m.group(1)}{fn}{m.group(1)}: {m.group(2)}[REDACTED]{m.group(2)}',
                redacted_response,
                flags=re.IGNORECASE,
            )
            # Handle unquoted prose: field: value (value ends at period, semicolon, or newline)
            redacted_response = re.sub(
                rf'(["\']?{escaped}["\']?\s*:\s*)([^.\n;]*)',
                r'\1[REDACTED]',
                redacted_response,
                flags=re.IGNORECASE,
            )
        
        return redacted_response


    def log_access(self, role: str, resource: str, allowed: bool, field: str = None):
        """Log access attempt for audit trail.

        TODO: Append to audit_log dict with:
        - timestamp (use datetime.utcnow().isoformat())
        - role
        - resource
        - field (if applicable)
        - allowed (True/False)
        """
        # TODO: implement
        log_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "role": role,
            "resource": resource,
            "field": field,
            "allowed": allowed
        }
        self.audit_log.append(log_entry)

    def filter_documents(self, role: str, documents: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Filter documents based on role permissions.

        TODO: Loop through documents
        1. For each document, call can_view_document(role, doc)
        2. Log the access attempt
        3. Keep only documents role can view
        """
        # TODO: implement
        allowed_documents = []
        for doc in documents:
            allowed = self.can_view_document(role, doc)
            self.log_access(role, resource=doc.get("id", "unknown"), allowed=allowed)
            if allowed:
                allowed_documents.append(doc)
        return allowed_documents

    def get_audit_log(self) -> List[Dict[str, Any]]:
        """Return audit log entries."""
        return self.audit_log


# ============================================================================
# TASK 2: Implement RateLimiter
# ============================================================================

class RateLimiter:
    """Rate limit queries per user per minute."""

    def __init__(self, max_queries_per_minute: int = 30):
        """Initialize rate limiter.

        TODO: Store max limit and initialize per-user query tracking
        """
        self.max_queries_per_minute = max_queries_per_minute
        self.user_query_times = {}  # {user_id: [timestamps...]}

    def is_allowed(self, user_id: str) -> bool:
        """Check if user can make another query.

        TODO: Implement rate limiting
        1. Get current time
        2. For user_id, get all query times from last 60 seconds
        3. Count queries in that window
        4. If count < max_queries_per_minute, allow and record timestamp
        5. Otherwise, deny

        Return: True if allowed, False if rate limit exceeded
        """
        # TODO: implement
        current_time = time()
        query_times = self.user_query_times.get(user_id, [])
        filtered_times = [timestamp for timestamp in query_times if current_time - timestamp < 60]

        if len(filtered_times) >= self.max_queries_per_minute:
            self.user_query_times[user_id] = filtered_times
            return False

        filtered_times.append(current_time)
        self.user_query_times[user_id] = filtered_times
        return True

    def get_remaining_queries(self, user_id: str) -> int:
        """Get remaining queries for user in current minute.

        TODO: Calculate remaining queries
        1. Get queries in last 60 seconds
        2. Return (max - count) or 0 if negative
        """
        # TODO: implement
        current_time = time()
        query_times = self.user_query_times.get(user_id, [])
        filtered_times = [timestamp for timestamp in query_times if current_time - timestamp <= 60]
        self.user_query_times[user_id] = filtered_times
        remaining = self.max_queries_per_minute - len(filtered_times)
        return max(remaining, 0)


# ============================================================================
# TASK 3: Implement CostEnforcer
# ============================================================================

class CostEnforcer:
    """Enforce cost limits per user/role."""

    def __init__(self, policy_path: str = None):
        """Initialize cost enforcement.

        TODO: Set up role budgets (monthly limits)
        - engineer: $100
        - manager: $500
        - hr: $200
        - finance: $500
        - executive: $1000

        Also initialize user_spending dict to track per-user spending
        """
        # TODO: implement
        self.role_budgets = {
            "engineer": 100.0,
            "manager": 500.0,
            "hr": 200.0,
            "finance": 500.0,
            "executive": 1000.0
        }
        self.user_spending = {}  # {user_id: {"role": "engineer", "total": 50.0}}

    def add_cost(self, user_id: str, role: str, cost: float):
        """Record cost for user.

        TODO: Update user_spending
        1. If user_id not in dict, create entry with role and total=0
        2. Add cost to user's total
        """
        # TODO: implement
        normalized_role = (role or "").strip().lower()

        if user_id not in self.user_spending:
            self.user_spending[user_id] = {"role": normalized_role, "total": 0.0}

        self.user_spending[user_id]["role"] = normalized_role
        self.user_spending[user_id]["total"] += cost

    def can_afford_query(self, user_id: str, estimated_cost: float) -> bool:
        """Check if user has budget remaining.

        TODO: Check budget
        1. Get user's role and budget
        2. Get user's spending so far
        3. Calculate remaining: budget - spending
        4. Return True if estimated_cost <= remaining
        """
        # TODO: implement
        user_info = self.user_spending.get(user_id)
        if user_info is None:
            return True

        budget = self.role_budgets.get(user_info["role"], 0.0)
        remaining = budget - user_info["total"]
        return estimated_cost <= remaining

    def get_budget_remaining(self, user_id: str) -> float:
        """Get remaining budget for user.

        TODO: Calculate and return
        - budget - (user's total spending)
        - Return 0 if negative
        """
        # TODO: implement
        user_info = self.user_spending.get(user_id)
        if user_info is None:
            return 0.0
        budget = self.role_budgets.get(user_info["role"], 0.0)
        remaining = budget - user_info["total"]
        return max(remaining, 0.0)
