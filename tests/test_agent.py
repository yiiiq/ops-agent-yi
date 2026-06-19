"""
Unit tests for app_starter.py — Tools and Agent class.

Run:
    pytest tests/test_agent.py -v
"""

import json
import sqlite3
import os
import sys
import pytest
from unittest.mock import MagicMock, patch

# Make sure project root is on the path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from week5.app_starter import (
    Tool,
    EmployeeLookupTool,
    PolicySearchTool,
    ExpenseQueryTool,
    Agent,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def db_path(tmp_path):
    """Create a temporary SQLite DB with the required tables and sample data."""
    path = str(tmp_path / "test.db")
    conn = sqlite3.connect(path)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE employees (
            id TEXT PRIMARY KEY,
            name TEXT,
            department TEXT,
            role TEXT,
            salary INTEGER
        )
    """)
    cursor.execute("""
        INSERT INTO employees VALUES ('E001', 'Alice Smith', 'Engineering', 'engineer', 120000)
    """)
    cursor.execute("""
        INSERT INTO employees VALUES ('E002', 'Bob Jones', 'Sales', 'manager', 95000)
    """)

    cursor.execute("""
        CREATE TABLE expense_policies (
            role TEXT PRIMARY KEY,
            approval_limit INTEGER
        )
    """)
    cursor.execute("INSERT INTO expense_policies VALUES ('engineer', 5000)")

    cursor.execute("""
        CREATE TABLE per_diem (
            location TEXT PRIMARY KEY,
            daily_limit INTEGER
        )
    """)
    cursor.execute("INSERT INTO per_diem VALUES ('NYC', 250)")

    conn.commit()
    conn.close()
    return path


@pytest.fixture
def mock_agent(db_path):
    """Agent with the Gemini client mocked out (no real API key needed)."""
    with patch("app_starter.genai.Client"):
        agent = Agent(db_path=db_path, api_key="fake-key")
    return agent


# ---------------------------------------------------------------------------
# TASK 1 — Tool base class
# ---------------------------------------------------------------------------

class TestToolBaseClass:
    def test_init_stores_name_and_description(self):
        tool = Tool("my_tool", "Does something useful")
        assert tool.name == "my_tool"
        assert tool.description == "Does something useful"

    def test_execute_raises_not_implemented(self):
        tool = Tool("base", "base tool")
        with pytest.raises(NotImplementedError):
            tool.execute()


# ---------------------------------------------------------------------------
# TASK 2 — EmployeeLookupTool
# ---------------------------------------------------------------------------

class TestEmployeeLookupTool:
    def test_init_name_and_description(self, db_path):
        tool = EmployeeLookupTool(db_path)
        assert tool.name == "employee_lookup"
        assert "employee" in tool.description.lower()

    def test_lookup_by_name_found(self, db_path):
        tool = EmployeeLookupTool(db_path)
        result = tool.execute(employee_name="Alice")
        data = json.loads(result)
        assert len(data) == 1
        assert data[0]["name"] == "Alice Smith"

    def test_lookup_by_name_partial_match(self, db_path):
        tool = EmployeeLookupTool(db_path)
        result = tool.execute(employee_name="jones")
        data = json.loads(result)
        assert data[0]["name"] == "Bob Jones"

    def test_lookup_by_id_found(self, db_path):
        tool = EmployeeLookupTool(db_path)
        result = tool.execute(employee_id="E001")
        data = json.loads(result)
        assert data[0]["id"] == "E001"

    def test_lookup_not_found(self, db_path):
        tool = EmployeeLookupTool(db_path)
        result = tool.execute(employee_name="Nobody")
        assert result == "Employee not found"

    def test_lookup_missing_params(self, db_path):
        tool = EmployeeLookupTool(db_path)
        result = tool.execute()
        assert "provide" in result.lower() or "error" in result.lower()


# ---------------------------------------------------------------------------
# TASK 3 — PolicySearchTool
# ---------------------------------------------------------------------------

class TestPolicySearchTool:
    def test_init_name_and_description(self):
        tool = PolicySearchTool()
        assert tool.name == "policy_search"
        assert "policy" in tool.description.lower() or "keyword" in tool.description.lower()

    def test_init_loads_documents(self):
        tool = PolicySearchTool()
        # documents.json exists and has content
        assert isinstance(tool.documents, list)
        assert len(tool.documents) > 0

    def test_search_returns_match(self):
        tool = PolicySearchTool()
        tool.documents = [
            {"title": "Travel Policy", "content": "All travel must be approved by a manager."},
            {"title": "PTO Policy", "content": "Employees receive 15 days of paid time off."},
        ]
        result = tool.execute(query="travel")
        assert "Travel Policy" in result
        assert "PTO Policy" not in result

    def test_search_no_match(self):
        tool = PolicySearchTool()
        tool.documents = [
            {"title": "Travel Policy", "content": "All travel must be approved."},
        ]
        result = tool.execute(query="xyznotfound")
        assert "no matching" in result.lower()

    def test_search_respects_limit(self):
        tool = PolicySearchTool()
        tool.documents = [
            {"title": f"Policy {i}", "content": "keyword content here"} for i in range(10)
        ]
        result = tool.execute(query="keyword", limit=3)
        # Only 3 titles should appear
        assert result.count("Policy") == 3

    def test_search_case_insensitive(self):
        tool = PolicySearchTool()
        tool.documents = [
            {"title": "Expense Policy", "content": "Submit receipts for REIMBURSEMENT."},
        ]
        result = tool.execute(query="reimbursement")
        assert "Expense Policy" in result


# ---------------------------------------------------------------------------
# TASK 4 — ExpenseQueryTool
# ---------------------------------------------------------------------------

class TestExpenseQueryTool:
    def test_init_name_and_description(self, db_path):
        tool = ExpenseQueryTool(db_path)
        assert tool.name == "expense_query"
        assert "expense" in tool.description.lower()

    def test_approval_limit_found(self, db_path):
        tool = ExpenseQueryTool(db_path)
        result = tool.execute(query_type="approval_limit", role="engineer")
        assert "5000" in result
        assert "engineer" in result

    def test_approval_limit_not_found(self, db_path):
        tool = ExpenseQueryTool(db_path)
        result = tool.execute(query_type="approval_limit", role="intern")
        assert "not found" in result.lower() or "no " in result.lower()

    def test_approval_limit_missing_role(self, db_path):
        tool = ExpenseQueryTool(db_path)
        result = tool.execute(query_type="approval_limit")
        assert "role" in result.lower() or "provide" in result.lower()

    def test_per_diem_found(self, db_path):
        tool = ExpenseQueryTool(db_path)
        result = tool.execute(query_type="per_diem", location="NYC")
        assert "250" in result
        assert "NYC" in result

    def test_per_diem_not_found(self, db_path):
        tool = ExpenseQueryTool(db_path)
        result = tool.execute(query_type="per_diem", location="MARS")
        assert "not found" in result.lower() or "no " in result.lower()

    def test_per_diem_missing_location(self, db_path):
        tool = ExpenseQueryTool(db_path)
        result = tool.execute(query_type="per_diem")
        assert "location" in result.lower() or "provide" in result.lower()

    def test_unknown_query_type(self, db_path):
        tool = ExpenseQueryTool(db_path)
        result = tool.execute(query_type="unknown_type")
        assert "unknown" in result.lower()


# ---------------------------------------------------------------------------
# TASK 5 — Agent
# ---------------------------------------------------------------------------

class TestAgent:
    def test_init_raises_without_api_key(self, db_path):
        with patch.dict(os.environ, {}, clear=True):
            with patch("app_starter.GOOGLE_API_KEY", ""):
                with pytest.raises(ValueError, match="GOOGLE_API_KEY"):
                    Agent(db_path=db_path, api_key=None)

    def test_init_creates_all_tools(self, mock_agent):
        assert "employee_lookup" in mock_agent.tools
        assert "policy_search" in mock_agent.tools
        assert "expense_query" in mock_agent.tools

    def test_init_tool_types(self, mock_agent):
        assert isinstance(mock_agent.tools["employee_lookup"], EmployeeLookupTool)
        assert isinstance(mock_agent.tools["policy_search"], PolicySearchTool)
        assert isinstance(mock_agent.tools["expense_query"], ExpenseQueryTool)

    def test_init_metrics_start_at_zero(self, mock_agent):
        assert mock_agent.token_count == 0
        assert mock_agent.total_cost == 0.0
        assert mock_agent.queries_run == 0

    def test_get_metrics_initial(self, mock_agent):
        metrics = mock_agent.get_metrics()
        assert metrics["total_queries"] == 0
        assert metrics["total_tokens"] == 0
        assert metrics["total_cost"] == 0.0
        assert metrics["avg_cost_per_query"] == 0.0

    def test_get_metrics_avg_no_division_by_zero(self, mock_agent):
        # Should not raise even with 0 queries
        metrics = mock_agent.get_metrics()
        assert metrics["avg_cost_per_query"] == 0.0


# ---------------------------------------------------------------------------
# Cost calculation
# ---------------------------------------------------------------------------

class TestCostCalculation:
    def test_zero_tokens(self, mock_agent):
        assert mock_agent._estimate_query_cost(0, 0) == 0.0

    def test_input_cost_only(self, mock_agent):
        # 1M input tokens = $0.075
        cost = mock_agent._estimate_query_cost(1_000_000, 0)
        assert abs(cost - 0.075) < 1e-9

    def test_output_cost_only(self, mock_agent):
        # 1M output tokens = $0.30
        cost = mock_agent._estimate_query_cost(0, 1_000_000)
        assert abs(cost - 0.30) < 1e-9

    def test_combined_cost(self, mock_agent):
        # 1M input + 1M output = $0.375
        cost = mock_agent._estimate_query_cost(1_000_000, 1_000_000)
        assert abs(cost - 0.375) < 1e-9

    def test_small_query_cost(self, mock_agent):
        # A typical small query: ~500 input, ~200 output tokens
        cost = mock_agent._estimate_query_cost(500, 200)
        expected = (500 / 1_000_000) * 0.075 + (200 / 1_000_000) * 0.3
        assert abs(cost - expected) < 1e-12
