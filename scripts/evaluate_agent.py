"""
Evaluate cost optimization strategies against a batch of sample queries.

Usage:
    python scripts/evaluate_agent.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUERY_FILE = ROOT / "scripts" / "test_queries.json"

sys.path.insert(0, str(ROOT))

from app.cost_optimization import CostAnalyzer, OptimizationStrategy, FeedbackLoop


def load_queries() -> list[dict]:
    if QUERY_FILE.exists():
        payload = json.loads(QUERY_FILE.read_text())
        return payload.get("test_queries", [])

    return [
        {"question": "What is the travel policy?", "role": "engineer", "category": "policy"},
        {"question": "Who can approve expenses over $5000?", "role": "manager", "category": "approval"},
        {"question": "What is the NYC per diem rate?", "role": "finance", "category": "lookup"},
        {"question": "What is the compensation policy?", "role": "hr", "category": "hr"},
    ]


def synthetic_response(query: str, model: str, docs: int) -> str:
    return (
        f"Model {model} answered: {query} "
        f"using {docs} retrieved docs. "
        "This is a concise synthetic evaluation response."
    )


def main() -> None:
    queries = load_queries()
    analyzer = CostAnalyzer()
    strategy = OptimizationStrategy()
    feedback = FeedbackLoop()

    print(f"Loaded {len(queries)} test queries")

    for index, item in enumerate(queries, start=1):
        question = item["question"]
        role = item.get("role", "engineer")

        model = strategy.select_model_by_complexity(question)
        docs = strategy.optimize_retrieval_count(15)
        response = strategy.enable_response_compression(synthetic_response(question, model, docs))
        cache_hit, response = strategy.apply_caching(question, response)

        retrieval_cost = round(docs * 0.08, 2)
        llm_cost = round(0.25 if model == "gemini-1.5-flash" else 0.5, 2)
        tool_cost = 0.0
        error_cost = 0.0
        total_cost = retrieval_cost + llm_cost + tool_cost + error_cost

        analyzer.record_query(
            {
                "query_text": question,
                "retrieval_cost": retrieval_cost,
                "llm_cost": llm_cost,
                "tool_cost": tool_cost,
                "error_cost": error_cost,
                "total_cost": total_cost,
            }
        )

        if index % 4 == 0:
            feedback.submit_correction(
                question,
                "Brief synthetic answer",
                "This corrected answer is longer, more specific, and gives the policy or optimization detail that was missing previously.",
                "manager",
            )

        print(
            f"{index:02d}. role={role:<9} model={model:<18} docs={docs:<2} cache_hit={cache_hit} cost=${total_cost:.2f}"
        )

    print()
    print("Cost Breakdown")
    print(json.dumps(analyzer.get_cost_breakdown(), indent=2))
    print()
    print("Spike Detection")
    print(json.dumps(analyzer.identify_cost_spikes(), indent=2))
    print()
    print("Optimization Impact")
    print(json.dumps(strategy.get_optimization_impact(), indent=2))
    print()
    print("Feedback Metrics")
    print(json.dumps(feedback.get_feedback_metrics(), indent=2))


if __name__ == "__main__":
    main()
