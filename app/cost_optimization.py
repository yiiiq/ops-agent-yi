"""
Week 7: Cost Optimization & Feedback Loop Starter Template

Implement three systems:
1. CostAnalyzer - analyze and track query costs
2. OptimizationStrategy - optimize costs through caching, model selection, etc.
3. FeedbackLoop - collect and validate user corrections
"""

import logging
from typing import Dict, List, Any
from datetime import datetime
from statistics import mean, stdev

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ============================================================================
# TASK 1: Implement CostAnalyzer
# ============================================================================

class CostAnalyzer:
    """Analyze and track query costs by component."""

    def __init__(self):
        """Initialize cost analyzer.

        TODO: Initialize empty query history list
        """
        self.query_history = []

    def record_query(self, query: Dict[str, Any]):
        """Record a query and its cost breakdown.

        TODO: Store query dict with fields:
        - query_text: the user's question
        - retrieval_cost: cost of retrieving documents
        - llm_cost: cost of LLM inference
        - tool_cost: cost of tool calls
        - error_cost: cost of retries/errors
        - total_cost: sum of above
        - timestamp: when query was run (use datetime.utcnow().isoformat())
        """
        # Normalize component costs to floats so aggregate math is stable.
        retrieval_cost = float(query.get("retrieval_cost", 0.0) or 0.0)
        llm_cost = float(query.get("llm_cost", 0.0) or 0.0)
        tool_cost = float(query.get("tool_cost", 0.0) or 0.0)
        error_cost = float(query.get("error_cost", 0.0) or 0.0)
        provided_total = query.get("total_cost", None)

        if provided_total is None:
            total_cost = retrieval_cost + llm_cost + tool_cost + error_cost
        else:
            total_cost = float(provided_total)

        query_record = {
            "query_text": query.get("query_text", ""),
            "retrieval_cost": retrieval_cost,
            "llm_cost": llm_cost,
            "tool_cost": tool_cost,
            "error_cost": error_cost,
            "total_cost": total_cost,
            "timestamp": datetime.utcnow().isoformat()
        }
        self.query_history.append(query_record)

    def get_cost_breakdown(self) -> Dict[str, Any]:
        """Get breakdown of costs by component.

        TODO: Calculate totals for all queries:
        - retrieval_total
        - llm_total
        - tool_total
        - error_total
        - total_daily (sum of all)
        - query_count

        Return dict with these totals
        """
        retrieval_total = sum(q.get("retrieval_cost", 0.0) for q in self.query_history)
        llm_total = sum(q.get("llm_cost", 0.0) for q in self.query_history)
        tool_total = sum(q.get("tool_cost", 0.0) for q in self.query_history)
        error_total = sum(q.get("error_cost", 0.0) for q in self.query_history)
        total_daily = sum(q.get("total_cost", 0.0) for q in self.query_history)
        query_count = len(self.query_history)

        return {
            "retrieval_total": retrieval_total,
            "llm_total": llm_total,
            "tool_total": tool_total,
            "error_total": error_total,
            "total_daily": total_daily,
            "query_count": query_count
        }

    def identify_cost_spikes(self) -> List[Dict]:
        """Identify unusually expensive queries.

        TODO: Find statistical outliers:
        1. Calculate mean and standard deviation of query costs
        2. Find queries > mean + 2*stdev
        3. Return list of spike queries with details
        """
        if not self.query_history:
            return []

        query_costs = [float(q.get("total_cost", 0.0) or 0.0) for q in self.query_history]

        # With one sample, there is no useful variability signal.
        if len(query_costs) < 2:
            return []

        avg_cost = mean(query_costs)
        std_cost = stdev(query_costs)
        threshold = avg_cost + (2 * std_cost)

        spikes = []
        for query in self.query_history:
            total_cost = float(query.get("total_cost", 0.0) or 0.0)
            if total_cost > threshold:
                spikes.append({
                    "query_text": query.get("query_text", ""),
                    "total_cost": total_cost,
                    "timestamp": query.get("timestamp", ""),
                    "threshold": threshold,
                    "mean_cost": avg_cost,
                    "std_cost": std_cost
                })

        return sorted(spikes, key=lambda q: q["total_cost"], reverse=True)


# ============================================================================
# TASK 2: Implement OptimizationStrategy
# ============================================================================

class OptimizationStrategy:
    """Optimize agent costs through multiple strategies."""

    def __init__(self):
        """Initialize optimization strategy.

        TODO: Initialize cache and strategy tracking
        """
        self.cache = {}  # {query: response}
        self.strategies_applied = []

    def apply_caching(self, query: str, response: str) -> tuple:
        """Cache query responses.

        TODO: Implement caching
        1. If query in cache, return (True, cached_response)
        2. Otherwise, store in cache and return (False, response)

        Args:
            query: user's question
            response: LLM's answer

        Returns:
            (is_cached_hit, response)
        """
        if query in self.cache:
            logger.info(f"Cache hit for query: {query[:50]}...")
            return True, self.cache[query]
        else:
            self.cache[query] = response
            if "caching" not in self.strategies_applied:
                self.strategies_applied.append("caching")
            logger.info(f"Cached new query. Cache size: {len(self.cache)}")
            return False, response

    def optimize_retrieval_count(self, num_docs: int) -> int:
        """Reduce number of documents retrieved.

        TODO: Reduce count intelligently
        - Input 15 docs → output 3 docs (top-k)
        - Reduces token cost

        Args:
            num_docs: original document count

        Returns:
            optimized document count
        """
        optimized = max(1, num_docs // 5)  # Simple: reduce by 5x
        if optimized < num_docs:  # Only track if actual optimization occurred
            if "retrieval_optimization" not in self.strategies_applied:
                self.strategies_applied.append("retrieval_optimization")
            logger.info(f"Optimized retrieval: {num_docs} docs → {optimized} docs")
        return optimized

    def select_model_by_complexity(self, query: str) -> str:
        """Choose cheaper model for simple queries.

        TODO: Analyze query complexity
        - Simple queries ("What is X?") → gemini-1.5-flash (cheaper, faster)
        - Complex queries ("Analyze...", "Compare...", "Design...") → gemini-2.5-pro

        Args:
            query: user's question

        Returns:
            model name to use
        """
        simple_keywords = ["what is", "who is", "when is", "where is", "define", "explain"]
        complex_keywords = ["analyze", "compare", "design", "implement", "debug", "optimize"]
        
        query_lower = query.lower()
        
        # Check for simple queries first
        if any(keyword in query_lower for keyword in simple_keywords):
            if "model_selection" not in self.strategies_applied:
                self.strategies_applied.append("model_selection")
            logger.info("Selected cheaper model for simple query")
            return "gemini-1.5-flash"
        
        # Check for complex queries
        if any(keyword in query_lower for keyword in complex_keywords):
            if "model_selection" not in self.strategies_applied:
                self.strategies_applied.append("model_selection")
            logger.info("Selected pro model for complex query")
        
        return "gemini-2.5-pro"

    def enable_response_compression(self, response: str) -> str:
        """Compress long responses while keeping essential info.

        TODO: Reduce response length
        1. Split into sentences
        2. Keep only first N essential sentences
        3. Return compressed response

        Args:
            response: original response

        Returns:
            compressed response
        """
        if not response:
            return response
        
        # Split by sentence delimiters
        sentences = [s.strip() for s in response.replace('!', '.').split('.')]
        sentences = [s for s in sentences if s]  # Remove empty strings
        
        # Keep only first 3 essential sentences to reduce token cost
        max_sentences = 3
        if len(sentences) > max_sentences:
            compressed = '. '.join(sentences[:max_sentences]) + '.'
            if "response_compression" not in self.strategies_applied:
                self.strategies_applied.append("response_compression")
            logger.info(f"Compressed response from {len(sentences)} to {max_sentences} sentences")
            return compressed
        
        return response

    def get_optimization_impact(self) -> Dict[str, Any]:
        """Estimate cost savings from applied optimizations.

        TODO: Return impact analysis:
        - total_savings_pct: estimated % cost reduction
        - strategies_applied: list of which strategies used
        - breakdown: savings estimate per strategy
        """
        # Estimate savings per strategy (conservative estimates)
        strategy_savings = {
            "caching": 0.30,  # 30% savings per cache hit
            "retrieval_optimization": 0.20,  # 20% savings from reducing doc count
            "model_selection": 0.15,  # 15% savings from using cheaper model
            "response_compression": 0.10  # 10% savings from shorter responses
        }
        
        # Calculate total savings based on strategies applied
        breakdown = {}
        total_savings = 0.0
        
        for strategy in self.strategies_applied:
            savings_pct = strategy_savings.get(strategy, 0.0)
            breakdown[strategy] = savings_pct
            total_savings += savings_pct
        
        # Cap total savings at 80% (realistic limit)
        total_savings_pct = min(total_savings, 0.80)
        
        return {
            "total_savings_pct": total_savings_pct,
            "strategies_applied": self.strategies_applied,
            "breakdown": breakdown
        }


# ============================================================================
# TASK 3: Implement FeedbackLoop
# ============================================================================

class FeedbackLoop:
    """Collect and validate user corrections for continuous improvement."""

    def __init__(self):
        """Initialize feedback loop.

        TODO: Initialize corrections list and validation rules
        """
        self.corrections = []
        # Authority hierarchy for role-based validation
        self.authority = {
            "intern": 0,
            "engineer": 1,
            "manager": 2,
            "director": 3,
            "executive": 4
        }

    def submit_correction(self, original_query: str, original_answer: str,
                         corrected_answer: str, user_role: str) -> Dict[str, Any]:
        """Submit a correction to the agent's answer.

        TODO: Validate and store correction
        1. Check user_role has sufficient authority
        2. Check corrected_answer is detailed enough (longer than original)
        3. Store in corrections list
        4. Return acceptance status

        Args:
            original_query: the question
            original_answer: agent's incorrect answer
            corrected_answer: user's correction
            user_role: user's role (for authority check)

        Returns:
            {"accepted": True/False, "reason": "..."}
        """
        # Check if user role is valid
        if user_role not in self.authority:
            return {"accepted": False, "reason": f"Invalid user role: {user_role}"}
        
        # Check user has sufficient authority (engineer or above: authority >= 1)
        if self.authority[user_role] < 1:
            return {"accepted": False, "reason": f"User role '{user_role}' lacks authority to submit corrections"}
        
        # Check if corrected answer is longer/more detailed than original
        if len(corrected_answer) <= len(original_answer):
            return {"accepted": False, "reason": "Correction must be more detailed than original answer"}
        
        # Correction passes validation - store it
        correction_record = {
            "original_query": original_query,
            "original_answer": original_answer,
            "corrected_answer": corrected_answer,
            "user_role": user_role,
            "user_authority_level": self.authority[user_role],
            "timestamp": datetime.utcnow().isoformat(),
            "is_valid": False  # Will be validated later
        }
        self.corrections.append(correction_record)
        logger.info(f"Correction accepted from {user_role} for query: {original_query[:50]}...")
        
        return {"accepted": True, "reason": "Correction stored and pending validation"}

    def validate_correction(self, index: int) -> bool:
        """Validate a stored correction is accurate.

        TODO: Check correction quality:
        1. User role has sufficient authority (manager+)
        2. Correction is more detailed than original
        3. Correction makes sense

        Args:
            index: index into corrections list

        Returns:
            True if correction is valid, False otherwise
        """
        # Check index is valid
        if index < 0 or index >= len(self.corrections):
            logger.warning(f"Invalid correction index: {index}")
            return False
        
        correction = self.corrections[index]
        
        # Require manager+ authority (authority >= 2) for validation
        if correction["user_authority_level"] < 2:
            logger.info(f"Correction from {correction['user_role']} lacks authority for validation")
            return False
        
        # Check correction is more detailed than original
        if len(correction["corrected_answer"]) <= len(correction["original_answer"]):
            logger.info("Correction not more detailed than original")
            return False
        
        # Check correction has minimum length (at least 50 chars) to be "sense-making"
        if len(correction["corrected_answer"]) < 50:
            logger.info("Correction too short to be considered meaningful")
            return False
        
        # Mark as valid
        correction["is_valid"] = True
        logger.info(f"Correction {index} validated successfully")
        return True

    def get_feedback_metrics(self) -> Dict[str, Any]:
        """Compute metrics on feedback quality.

        TODO: Calculate:
        - total_corrections: number of corrections received
        - validation_rate: % of corrections that are valid
        - avg_correction_length: average length of corrections
        - top_error_patterns: most common mistakes corrected

        Returns:
            dict with feedback metrics
        """
        total_corrections = len(self.corrections)
        
        if total_corrections == 0:
            return {
                "total_corrections": 0,
                "validation_rate": 0.0,
                "avg_correction_length": 0.0,
                "top_error_patterns": []
            }
        
        # Calculate validation rate
        valid_corrections = sum(1 for c in self.corrections if c.get("is_valid", False))
        validation_rate = valid_corrections / total_corrections if total_corrections > 0 else 0.0
        
        # Calculate average correction length
        correction_lengths = [len(c.get("corrected_answer", "")) for c in self.corrections]
        avg_correction_length = sum(correction_lengths) / total_corrections if total_corrections > 0 else 0.0
        
        # Extract error patterns from original queries (common topics/keywords)
        error_patterns = {}
        for correction in self.corrections:
            query = correction.get("original_query", "").lower()
            # Extract simple keywords (words > 3 chars) from query
            words = [w.strip('.,!?;:') for w in query.split() if len(w) > 3]
            for word in words:
                error_patterns[word] = error_patterns.get(word, 0) + 1
        
        # Get top 5 most common error patterns
        top_error_patterns = sorted(
            error_patterns.items(),
            key=lambda x: x[1],
            reverse=True
        )[:5]
        top_error_patterns = [{"pattern": pattern, "count": count} for pattern, count in top_error_patterns]
        
        return {
            "total_corrections": total_corrections,
            "validation_rate": round(validation_rate, 3),
            "avg_correction_length": round(avg_correction_length, 1),
            "top_error_patterns": top_error_patterns
        }
