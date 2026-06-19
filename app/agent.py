"""
Week 5: Agent Architecture Starter Template

Build an AI agent that answers TechCorp questions using:
- Gemini 2.5 Pro LLM (free tier via Google AI API)
- SQLite database queries
- Policy document retrieval

Complete the TODO sections marked below.
"""

import json
import sqlite3
from typing import Dict, Any
import google.genai as genai
import logging
import os
from dotenv import load_dotenv
try:
    from .access_control import AccessController, RateLimiter, CostEnforcer
except ImportError:
    from access_control import AccessController, RateLimiter, CostEnforcer

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


load_dotenv()
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")


# TASK 1: Implement the Tool base class

class Tool:
    """Base class for tools the agent can call."""

    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description

    def execute(self, **kwargs) -> str:
        """Execute the tool.

        TODO: This is implemented by subclasses.
        Each subclass should override this method.
        """
        raise NotImplementedError


# TASK 2: Implement EmployeeLookupTool

class EmployeeLookupTool(Tool):
    """Look up employee information from SQLite database."""

    def __init__(self, db_path: str, access_controller: AccessController = None):
        super().__init__(
            "employee_lookup",
            "Find employee information by name or ID"
        )
        self.db_path = db_path
        self.access_controller = access_controller

    def execute(
        self,
        employee_name: str = None,
        employee_id: str = None,
        user_role: str = "engineer",
    ) -> str:
        """Look up employee by name or ID.

        TODO: Query the employees table:
        1. Connect to SQLite database at self.db_path
        2. If employee_id is provided:
           - SELECT * FROM employees WHERE id = ?
        3. If employee_name is provided:
           - SELECT * FROM employees WHERE name LIKE ?
        4. Convert results to JSON and return
        5. If no results found, return "Employee not found"

        Args:
            employee_name: Name to search for (partial match ok)
            employee_id: ID to search for (exact match)

        Returns:
            JSON string with employee info or error message
        """
        try:
            # TODO: implement
            self.conn = sqlite3.connect(self.db_path)
            if employee_id:
                query = "SELECT * FROM employees WHERE id = ?"
                params = (employee_id,)
            elif employee_name:
                query = "SELECT * FROM employees WHERE name LIKE ?"
                params = (f"%{employee_name}%",)
            else:
                return "Error: Must provide employee_name or employee_id"
            cursor = self.conn.cursor()
            cursor.execute(query, params)
            rows = cursor.fetchall()
            if not rows:
                return "Employee not found"
            # Convert to list of dicts
            columns = [desc[0] for desc in cursor.description]
            results = [dict(zip(columns, row)) for row in rows]
            results = [
                self._redact_employee_fields(result, user_role)
                for result in results
            ]
            return json.dumps(results, indent=2)
        
        except Exception as e:
            logger.error(f"Employee lookup error: {e}")
            return f"Error: {str(e)}"

    def _redact_employee_fields(
        self,
        employee: Dict[str, Any],
        user_role: str,
    ) -> Dict[str, Any]:
        if self.access_controller is None:
            return employee

        redacted = dict(employee)
        compensation_fields = {"bonus_eligible", "stock_options"}
        for field_name in redacted:
            policy_field = (
                "compensation"
                if field_name in compensation_fields
                else field_name
            )
            allowed = self.access_controller.can_view_field(user_role, policy_field)
            self.access_controller.log_access(
                user_role,
                resource=f"employee:{employee.get('id', 'unknown')}",
                allowed=allowed,
                field=field_name,
            )
            if not allowed:
                redacted[field_name] = "[REDACTED]"
        return redacted



# TASK 3: Implement PolicySearchTool

class PolicySearchTool(Tool):
    """Search policy documents by keyword."""

    def __init__(self, access_controller: AccessController = None):
        super().__init__(
            "policy_search",
            "Search policy documents by keyword or topic"
        )
        self.access_controller = access_controller
        self.documents = []
        data_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "documents.json")
        try:
            with open(data_path, "r") as f:
                self.documents = json.load(f)
            logger.info(f"Loaded {len(self.documents)} policy documents")
        except Exception as e:
            logger.error(f"Failed to load policy documents: {e}")
        

    def execute(self, query: str, limit: int = 5, user_role: str = "engineer") -> str:
        """Search policies by keyword.

        TODO: Implement policy search:
        1. Load documents (from JSON file in data/ folder)
        2. Search documents by keyword match
        3. Return top-N matching documents
        4. Include title and snippet (first 500 chars) for each

        Args:
            query: Search term
            limit: Max results to return

        Returns:
            Formatted string with matching documents
        """
        try:
            query_lower = query.lower()
            matches = []
            for doc in self.documents:
                searchable = (doc.get("title", "") + " " + doc.get("content", "")).lower()
                if query_lower in searchable and self._can_view_document(user_role, doc):
                    matches.append(doc)
            if not matches:
                return "No matching policy documents found that this user is allowed to view."
            results = []
            for doc in matches[:limit]:
                snippet = doc.get("content", "")[:500].strip()
                results.append(f"**{doc.get('title', 'Untitled')}**\n{snippet}")
            return "\n\n---\n\n".join(results)
        except Exception as e:
            logger.error(f"Policy search error: {e}")
            return f"Error: {str(e)}"

    def _can_view_document(self, user_role: str, doc: Dict[str, Any]) -> bool:
        if self.access_controller is None:
            return True

        allowed = self.access_controller.can_view_document(user_role, doc)
        self.access_controller.log_access(
            user_role,
            resource=doc.get("id", doc.get("title", "unknown")),
            allowed=allowed,
        )
        return allowed


# TASK 4: Implement ExpenseQueryTool

class ExpenseQueryTool(Tool):
    """Query expense policies and approval limits."""

    def __init__(self, db_path: str):
        super().__init__(
            "expense_query",
            "Query expense approval limits and per-diem rates"
        )
        self.db_path = db_path

    def execute(self, query_type: str, **kwargs) -> str:
        """Query expense information.

        TODO: Implement two query types:

        1. query_type="approval_limit" with role="engineer"
           SELECT approval_limit FROM expense_policies WHERE role = ?
           Return: "Approval limit for engineer: $5000"

        2. query_type="per_diem" with location="NYC"
           SELECT daily_limit FROM per_diem WHERE location = ?
           Return: "Per diem for NYC: $250/day"

        Args:
            query_type: "approval_limit" or "per_diem"
            **kwargs: role or location parameters

        Returns:
            String with query result
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                if query_type == "approval_limit":
                    role = kwargs.get("role")
                    if not role:
                        return "Provide role parameter for approval_limit query"
                    cursor.execute(
                        "SELECT approval_limit FROM expense_policies WHERE role = ?", (role,)
                    )
                    row = cursor.fetchone()
                    if not row:
                        return f"No approval limit found for role: {role}"
                    return f"Approval limit for {role}: ${row[0]}"
                elif query_type == "per_diem":
                    location = kwargs.get("location")
                    if not location:
                        return "Provide location parameter for per_diem query"
                    cursor.execute(
                        "SELECT daily_limit FROM per_diem WHERE location = ?", (location,)
                    )
                    row = cursor.fetchone()
                    if not row:
                        return f"No per diem rate found for location: {location}"
                    return f"Per diem for {location}: ${row[0]}/day"
                else:
                    return f"Unknown query_type: {query_type}. Use 'approval_limit' or 'per_diem'"
        except Exception as e:
            logger.error(f"Expense query error: {e}")
            return f"Error: {str(e)}"



# TASK 5: Implement the Agent class


class Agent:
    """AI agent that answers questions using Gemini LLM + tools."""

    def __init__(self, db_path: str, api_key: str = None):
        """Initialize the agent.

        TODO:
        1. Get API key from parameter or GOOGLE_API_KEY environment variable
        2. Raise ValueError if no API key provided
        3. Initialize Google GenAI client with api_key
        4. Initialize all tools (EmployeeLookup, PolicySearch, ExpenseQuery)
        5. Initialize token and cost tracking variables

        Args:
            db_path: Path to SQLite database
            api_key: Google AI API key (or use GOOGLE_API_KEY env var)
        """
        self.db_path = db_path
        self.api_key = api_key or GOOGLE_API_KEY

        if not self.api_key:
            raise ValueError(
                "GOOGLE_API_KEY not set. Get free key at: "
                "https://aistudio.google.com/app/apikey"
            )

        # TODO: Initialize Google GenAI client
        self.client = genai.Client(api_key=self.api_key)

        self.access_controller = AccessController("data/access_control.json")

        # TODO: Initialize tools dictionary
        self.tools = {
            "employee_lookup": EmployeeLookupTool(db_path, self.access_controller),
            "policy_search": PolicySearchTool(self.access_controller),
            "expense_query": ExpenseQueryTool(db_path),
        }

        # TODO: Initialize metrics
        self.token_count = 0
        self.total_cost = 0.0
        self.queries_run = 0
        self.rate_limiter = RateLimiter(max_queries_per_minute=30)
        self.cost_enforcer = CostEnforcer()

    def query(self, user_query: str, user_id: str, user_role: str = "engineer") -> Dict[str, Any]:
        """Answer a question using LLM + tools.

        TODO: Implement the reasoning loop:

        1. Build system prompt describing available tools
           - List all tools and their descriptions
           - Example: "Available tools: employee_lookup, policy_search, ..."

        2. Call Gemini LLM with system prompt + user question
           - self.client.models.generate_content(model="gemini-2.5-flash", ...)

        3. Parse LLM response to identify tool calls
           - Check if response mentions any tool names
           - Extract parameters from response

        4. Execute tools with extracted parameters
           - tool.execute() with parameters
           - Collect results

        5. Synthesize final answer
           - Pass tool results back to LLM
           - Get final answer

        6. Track tokens and cost
           - Count tokens in request/response
           - Calculate cost: (tokens / 1_000_000) * rate
           - Update totals

        Args:
            user_query: The question to answer
            user_id: Unique user identifier for rate limiting and budget tracking
            user_role: User's role (for access control in future weeks)

        Returns:
            Dict with keys:
            - "answer": str - the response
            - "tokens_used": int - total tokens
            - "cost": float - cost in dollars
            - "user_id": str - unique user identifier
            - "role": str - user role
        """
        logger.info(f"Processing query: {user_query}")
        user_id = (user_id or "").strip()
        if not user_id:
            return {"error": "user_id is required"}

        user_role = (user_role or "engineer").strip().lower()

        if user_id not in self.cost_enforcer.user_spending:
            self.cost_enforcer.user_spending[user_id] = {
                "role": user_role,
                "total": 0.0,
            }

        # Check access
        if not self.rate_limiter.is_allowed(user_id):
            return {"error": "Rate limit exceeded"}

        estimated_cost = 0.01  # Estimate
        if not self.cost_enforcer.can_afford_query(user_id, estimated_cost):
            return {"error": "Budget exceeded"}

        # Step 1: Build system prompt
        system_prompt = self._build_system_prompt(user_role)

        # Step 2: First LLM call — ask which tool to use (if any)
        first_response = self.client.models.generate_content(
            model="gemini-2.5-flash",
            contents=user_query,
            config={"system_instruction": system_prompt},
        )
        llm_text = first_response.text
        logger.info(f"First LLM response: {llm_text}")

        # Step 3: Parse tool call — LLM responds with JSON when a tool is needed
        tool_name = None
        tool_params = {}
        tool_result = ""
        try:
            cleaned = llm_text.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("\n", 1)[1].rsplit("```", 1)[0].strip()
            parsed = json.loads(cleaned)
            tool_name = parsed.get("tool")
            tool_params = parsed.get("params", {})
        except (json.JSONDecodeError, AttributeError):
            pass  # LLM answered directly without a tool call

        # Step 4: Execute the tool if one was identified
        if tool_name and tool_name in self.tools:
            if tool_name in {"employee_lookup", "policy_search"}:
                tool_params["user_role"] = user_role
            logger.info(f"Calling tool '{tool_name}' with params: {tool_params}")
            tool_result = self.tools[tool_name].execute(**tool_params)
            logger.info(f"Tool result: {tool_result}")

        # Step 5: Synthesize final answer
        if tool_name and tool_result:
            followup_prompt = (
                f"User question: {user_query}\n"
                f"Tool used: {tool_name}\n"
                f"Tool result: {tool_result}\n"
                "Please give a concise, helpful answer based on the tool result."
            )
            final_response = self.client.models.generate_content(
                model="gemini-2.5-flash",
                contents=followup_prompt,
            )
            answer = final_response.text
            input_tokens = (
                (first_response.usage_metadata.prompt_token_count or 0)
                + (final_response.usage_metadata.prompt_token_count or 0)
            )
            output_tokens = (
                (first_response.usage_metadata.candidates_token_count or 0)
                + (final_response.usage_metadata.candidates_token_count or 0)
            )
        else:
            answer = llm_text
            input_tokens = first_response.usage_metadata.prompt_token_count or 0
            output_tokens = first_response.usage_metadata.candidates_token_count or 0

        # Step 6: Track tokens and cost
        cost = self._estimate_query_cost(input_tokens, output_tokens)
        self.token_count += input_tokens + output_tokens
        self.total_cost += cost
        self.queries_run += 1
        self.cost_enforcer.add_cost(user_id, user_role, cost)
        
        # Redact response
        answer = self.access_controller.redact_response(user_role, answer)
        
        return {
            "answer": answer,
            "tokens_used": input_tokens + output_tokens,
            "cost": cost,
            "user_id": user_id,
            "role": user_role,
        }

    def _build_system_prompt(self, user_role: str) -> str:
        """Build system prompt describing available tools.

        TODO: Create a prompt that:
        1. Describes the agent's purpose
        2. Lists all available tools with descriptions
        3. Explains how to use them
        4. Sets the user's role context

        Returns:
            System prompt string
        """
        tool_list = "\n".join(
            f"  - {name}: {tool.description}"
            for name, tool in self.tools.items()
        )
        return (
            "You are a helpful TechCorp internal assistant. "
            f"The current user's role is: {user_role}.\n\n"
            "When you need to look up information, respond ONLY with a JSON object "
            "(no extra text, no markdown) in this exact format:\n"
            '  {"tool": "<tool_name>", "params": {<param_key>: <param_value>}}\n\n'
            "Available tools and their EXACT parameter names:\n"
            "  - employee_lookup: Find employee info. Params: employee_name (str) OR employee_id (str)\n"
            "  - policy_search: Search policy documents by keyword. Params: query (str), limit (int, optional)\n"
            "  - expense_query: Query expense limits. Params: query_type ('approval_limit' or 'per_diem'), role (str) OR location (str)\n\n"
            "If you can answer directly without a tool, respond in plain text."
        )
        

    def _estimate_query_cost(self, input_tokens: int, output_tokens: int) -> float:
        """Calculate cost based on tokens.

        Gemini 2.5 Pro pricing:
        - Input: $0.075 per 1M tokens
        - Output: $0.3 per 1M tokens
        """
        input_cost = (input_tokens / 1_000_000) * 0.075
        output_cost = (output_tokens / 1_000_000) * 0.3
        return input_cost + output_cost

    def get_metrics(self) -> Dict[str, Any]:
        """Return performance metrics.

        TODO: Return dict with:
        - total_queries: number of queries processed
        - total_tokens: cumulative tokens used
        - total_cost: cumulative cost in dollars
        - avg_cost_per_query: average cost per query
        """
        # TODO: implement
        return {
            "total_queries": self.queries_run,
            "total_tokens": self.token_count,
            "total_cost": self.total_cost,
            "avg_cost_per_query": (self.total_cost / self.queries_run) if self.queries_run > 0 else 0.0,
        }


# TASK 6: Test your implementation

if __name__ == "__main__":
    """Quick test of agent functionality."""
    import sys

    try:
        # Initialize agent
        agent = Agent("data/techcorp.db")
        print("Agent initialized successfully")

        # Test a query
        user_role = input(
            "\nWhat type of user is this demo? "
            "(engineer/manager/hr/finance/executive) [engineer]: "
        ).strip().lower() or "engineer"
        user_id = f"demo-{user_role}"

       # Ask user question and get answer
        question = input("\nAsk a question about TechCorp policies or employees: ").strip()
        result = agent.query(
            question,
            user_id=user_id,
            user_role=user_role,
        )
        print(f"Answer: {result['answer']}")
        print(f"Tokens: {result['tokens_used']}")
        print(f"Cost: ${result['cost']:.6f}")

        # Check metrics
        metrics = agent.get_metrics()
        print(f"\nMetrics: {metrics}")

    except Exception as e:
        print(f"Error: {e}")
        logger.exception("Error during test")
        sys.exit(1)
