#!/usr/bin/env python3
"""
Screenshot-friendly demo for Week 7 cost optimization.

Run:
    python scripts/demo_cost_optimization.py

This prints three sections that are easy to capture in screenshots:
1. Cost breakdown
2. Optimization impact
3. Feedback loop examples
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.cost_optimization import CostAnalyzer, OptimizationStrategy, FeedbackLoop


def print_banner(title: str) -> None:
    line = "=" * 80
    print(f"\n{line}\n{title}\n{line}")


def print_json(title: str, payload: object) -> None:
    print(f"\n{title}")
    print(json.dumps(payload, indent=2))


def build_sample_queries() -> list[dict[str, str]]:
    return [
        {"question": "What is the travel policy?", "role": "engineer", "category": "policy"},
        {"question": "Who can approve expenses over $5000?", "role": "manager", "category": "approval"},
        {"question": "What is the NYC per diem rate?", "role": "finance", "category": "lookup"},
        {"question": "What is the compensation policy?", "role": "hr", "category": "hr"},
        {"question": "Analyze the travel policy for approval gaps.", "role": "manager", "category": "analysis"},
        {"question": "Compare the expense approval workflow across departments.", "role": "engineer", "category": "analysis"},
        {"question": "Define the reimbursement process.", "role": "intern", "category": "definition"},
        {"question": "Explain how tool calls affect query cost.", "role": "engineer", "category": "cost"},
        {"question": "Where is the policy for remote work?", "role": "manager", "category": "policy"},
        {"question": "Debug why a query would need extra retrieval documents.", "role": "engineer", "category": "optimization"},
        {"question": "Optimize the response for a short summary.", "role": "manager", "category": "optimization"},
        {"question": "What is the employee onboarding policy?", "role": "hr", "category": "policy"},
    ]


def synthetic_response(query: str, model: str, docs: int) -> str:
    return (
        f"Model {model} answered: {query}. "
        f"It used {docs} retrieved documents and a compressed response. "
        "This synthetic answer is designed for screenshot demos."
    )


def main() -> None:
    queries = build_sample_queries()
    analyzer = CostAnalyzer()
    strategy = OptimizationStrategy()
    feedback = FeedbackLoop()

    print_banner("Week 7 Demo: Cost Optimization")
    print(f"Queries loaded: {len(queries)}")

    print_banner("1. Cost Breakdown")
    for index, item in enumerate(queries, start=1):
        question = item["question"]
        model = strategy.select_model_by_complexity(question)
        docs = strategy.optimize_retrieval_count(15)
        response = strategy.enable_response_compression(synthetic_response(question, model, docs))
        cache_hit, _ = strategy.apply_caching(question, response)

        retrieval_cost = round(docs * 0.08, 2)
        llm_cost = round(0.25 if model == "gemini-1.5-flash" else 0.5, 2)
        total_cost = retrieval_cost + llm_cost

        analyzer.record_query(
            {
                "query_text": question,
                "retrieval_cost": retrieval_cost,
                "llm_cost": llm_cost,
                "tool_cost": 0.0,
                "error_cost": 0.0,
                "total_cost": total_cost,
            }
        )

        print(
            f"{index:02d}. {question}\n"
            f"    model={model} | docs={docs} | cache_hit={cache_hit} | total_cost=${total_cost:.2f}"
        )

    print_json("Cost Breakdown Summary", analyzer.get_cost_breakdown())
    print_json("Spike Detection", analyzer.identify_cost_spikes())

    print_banner("2. Optimization Impact")
    print_json("Optimization Summary", strategy.get_optimization_impact())

    print_banner("3. Feedback Loop Examples")
    rejected = feedback.submit_correction(
        "What is the travel policy?",
        "Short answer",
        "A more detailed answer that still fails authority requirements.",
        "intern",
    )
    accepted = feedback.submit_correction(
        "What is deep learning?",
        "AI",
        "Deep learning is a subset of machine learning that uses neural networks with many layers to learn representations from data and solve complex tasks.",
        "manager",
    )
    validated = feedback.validate_correction(0)

    print_json(
        "Feedback Examples",
        {
            "rejected_submission": rejected,
            "accepted_submission": accepted,
            "validated_index_0": validated,
            "metrics": feedback.get_feedback_metrics(),
        },
    )

    print_banner("Done")
    print("Capture screenshots from each section above.")


if __name__ == "__main__":
    main()
