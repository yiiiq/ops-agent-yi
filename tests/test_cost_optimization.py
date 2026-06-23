"""
Unit tests for app.cost_optimization.

Run:
    pytest tests/test_cost_optimization.py -v
"""

import json
import os
import sys

import pytest


sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.cost_optimization import CostAnalyzer, OptimizationStrategy, FeedbackLoop


class TestCostAnalyzer:
    def test_initial_state(self):
        analyzer = CostAnalyzer()
        assert analyzer.query_history == []

    def test_record_query_populates_history(self):
        analyzer = CostAnalyzer()
        analyzer.record_query(
            {
                "query_text": "What is the travel policy?",
                "retrieval_cost": 1.25,
                "llm_cost": 2.5,
                "tool_cost": 0.75,
                "error_cost": 0.5,
            }
        )

        assert len(analyzer.query_history) == 1
        record = analyzer.query_history[0]
        assert record["query_text"] == "What is the travel policy?"
        assert record["total_cost"] == pytest.approx(5.0)
        assert record["timestamp"]

    def test_get_cost_breakdown_sums_components(self):
        analyzer = CostAnalyzer()
        analyzer.record_query({"query_text": "q1", "retrieval_cost": 1, "llm_cost": 2, "tool_cost": 3, "error_cost": 4})
        analyzer.record_query({"query_text": "q2", "retrieval_cost": 0.5, "llm_cost": 1.5, "tool_cost": 0, "error_cost": 0.5})

        breakdown = analyzer.get_cost_breakdown()
        assert breakdown == {
            "retrieval_total": pytest.approx(1.5),
            "llm_total": pytest.approx(3.5),
            "tool_total": pytest.approx(3.0),
            "error_total": pytest.approx(4.5),
            "total_daily": pytest.approx(12.5),
            "query_count": 2,
        }

    def test_identify_cost_spikes_uses_threshold_logic(self, monkeypatch):
        analyzer = CostAnalyzer()
        analyzer.query_history = [
            {"query_text": "low 1", "total_cost": 1.0, "timestamp": "t1"},
            {"query_text": "low 2", "total_cost": 2.0, "timestamp": "t2"},
            {"query_text": "spike", "total_cost": 5.0, "timestamp": "t3"},
        ]

        monkeypatch.setattr("app.cost_optimization.mean", lambda values: 2.0)
        monkeypatch.setattr("app.cost_optimization.stdev", lambda values: 1.0)

        spikes = analyzer.identify_cost_spikes()

        assert len(spikes) == 1
        assert spikes[0]["query_text"] == "spike"
        assert spikes[0]["threshold"] == pytest.approx(4.0)
        assert spikes[0]["mean_cost"] == pytest.approx(2.0)
        assert spikes[0]["std_cost"] == pytest.approx(1.0)


class TestOptimizationStrategy:
    def test_apply_caching_miss_then_hit(self):
        strategy = OptimizationStrategy()

        first = strategy.apply_caching("What is the travel policy?", "response v1")
        second = strategy.apply_caching("What is the travel policy?", "response v2")

        assert first == (False, "response v1")
        assert second == (True, "response v1")
        assert strategy.cache["What is the travel policy?"] == "response v1"
        assert strategy.strategies_applied.count("caching") == 1

    def test_optimize_retrieval_count_reduces_and_clamps(self):
        strategy = OptimizationStrategy()

        assert strategy.optimize_retrieval_count(15) == 3
        assert strategy.optimize_retrieval_count(2) == 1

    def test_select_model_by_complexity(self):
        strategy = OptimizationStrategy()

        assert strategy.select_model_by_complexity("What is the travel policy?") == "gemini-1.5-flash"
        assert strategy.select_model_by_complexity("Analyze the policy gaps and compare options") == "gemini-2.5-pro"
        assert "model_selection" in strategy.strategies_applied

    def test_enable_response_compression_truncates_long_response(self):
        strategy = OptimizationStrategy()
        compressed = strategy.enable_response_compression("One. Two. Three. Four. Five.")

        assert compressed == "One. Two. Three."
        assert "response_compression" in strategy.strategies_applied

    def test_enable_response_compression_leaves_short_response(self):
        strategy = OptimizationStrategy()
        response = "One. Two."

        assert strategy.enable_response_compression(response) == response
        assert strategy.strategies_applied == []

    def test_get_optimization_impact_reports_breakdown(self):
        strategy = OptimizationStrategy()
        strategy.apply_caching("q", "r")
        strategy.optimize_retrieval_count(10)
        strategy.select_model_by_complexity("What is X?")
        strategy.enable_response_compression("One. Two. Three. Four.")

        impact = strategy.get_optimization_impact()

        assert impact["total_savings_pct"] == pytest.approx(0.75)
        assert set(impact["strategies_applied"]) == {
            "caching",
            "retrieval_optimization",
            "model_selection",
            "response_compression",
        }
        assert impact["breakdown"] == {
            "caching": 0.30,
            "retrieval_optimization": 0.20,
            "model_selection": 0.15,
            "response_compression": 0.10,
        }


class TestFeedbackLoop:
    def test_submit_correction_rejects_invalid_role(self):
        loop = FeedbackLoop()
        result = loop.submit_correction("q", "a", "a better answer with more detail than before", "finance")

        assert result["accepted"] is False
        assert "Invalid user role" in result["reason"]
        assert loop.corrections == []

    def test_submit_correction_rejects_low_authority(self):
        loop = FeedbackLoop()
        result = loop.submit_correction("q", "a", "a better answer with more detail than before", "intern")

        assert result == {
            "accepted": False,
            "reason": "User role 'intern' lacks authority to submit corrections",
        }

    def test_submit_correction_accepts_engineer(self):
        loop = FeedbackLoop()
        result = loop.submit_correction(
            "What is deep learning?",
            "AI",
            "Deep learning is a subset of machine learning that uses neural networks with many layers to learn representations from data.",
            "engineer",
        )

        assert result["accepted"] is True
        assert len(loop.corrections) == 1
        assert loop.corrections[0]["is_valid"] is False

    def test_validate_correction_requires_manager_authority(self):
        loop = FeedbackLoop()
        loop.submit_correction(
            "What is deep learning?",
            "AI",
            "Deep learning is a subset of machine learning that uses neural networks with many layers to learn representations from data and solve complex tasks.",
            "engineer",
        )

        assert loop.validate_correction(0) is False
        assert loop.corrections[0]["is_valid"] is False

    def test_validate_correction_accepts_manager_submission(self):
        loop = FeedbackLoop()
        loop.submit_correction(
            "What is deep learning?",
            "AI",
            "Deep learning is a subset of machine learning that uses neural networks with many layers to learn representations from data and solve complex tasks.",
            "manager",
        )

        assert loop.validate_correction(0) is True
        assert loop.corrections[0]["is_valid"] is True

    def test_get_feedback_metrics_reports_quality(self):
        loop = FeedbackLoop()
        loop.submit_correction(
            "What is deep learning?",
            "AI",
            "Deep learning is a subset of machine learning that uses neural networks with many layers to learn representations from data and solve complex tasks.",
            "manager",
        )
        loop.validate_correction(0)
        loop.submit_correction(
            "Compare retrieval methods",
            "basic",
            "Retrieval methods differ in precision, recall, latency, and cost, and the best option depends on the workload and quality target.",
            "engineer",
        )

        metrics = loop.get_feedback_metrics()

        assert metrics["total_corrections"] == 2
        assert metrics["validation_rate"] == pytest.approx(0.5)
        assert metrics["avg_correction_length"] > 50
        assert metrics["top_error_patterns"]
        assert any(item["pattern"] == "deep" for item in metrics["top_error_patterns"])
