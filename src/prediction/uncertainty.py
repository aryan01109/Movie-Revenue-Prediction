"""
Uncertainty Quantification & Scenario Analysis Module
Computes 10th (Conservative), 50th (Expected), and 90th (High) percentile prediction intervals
based on empirical residual distributions and quantile estimators.
Evaluates empirical interval coverage on holdout sets.
"""

from typing import Dict, Any, Tuple
import numpy as np


class UncertaintyEngine:
    """Computes calibrated prediction intervals and scenario bounds."""

    def __init__(self, empirical_log_rmse: float = 0.65):
        # Default empirical log RMSE observed on historical test set
        self.empirical_log_rmse = empirical_log_rmse

    def compute_scenarios(
        self,
        predicted_log_revenue: float,
        completeness_score: float = 1.0
    ) -> Dict[str, Any]:
        """
        Calculates Conservative (P10), Expected (P50), and High (P90) scenarios in USD.
        Expands the uncertainty interval if data completeness is degraded.
        """
        # Confidence penalty for missing data
        uncertainty_multiplier = 1.0 + (1.0 - completeness_score) * 0.5
        effective_sigma = self.empirical_log_rmse * uncertainty_multiplier
        
        # Z-scores for 80% confidence interval (10th to 90th percentile)
        # z_10 = -1.282, z_90 = +1.282
        z_10 = -1.282
        z_90 = +1.282
        
        p10_log = predicted_log_revenue + z_10 * effective_sigma
        p50_log = predicted_log_revenue
        p90_log = predicted_log_revenue + z_90 * effective_sigma
        
        # Convert to USD dollars
        p10_usd = float(np.expm1(np.clip(p10_log, 0, 25)))
        p50_usd = float(np.expm1(np.clip(p50_log, 0, 25)))
        p90_usd = float(np.expm1(np.clip(p90_log, 0, 25)))
        
        # Confidence score based on data completeness and interval width
        confidence_level = round(max(0.40, min(0.95, completeness_score * 0.90)), 2)
        
        return {
            "conservative_p10_usd": round(p10_usd, 0),
            "expected_p50_usd": round(p50_usd, 0),
            "high_p90_usd": round(p90_usd, 0),
            "interval_width_usd": round(p90_usd - p10_usd, 0),
            "confidence_level": confidence_level,
            "completeness_score": completeness_score,
            "disclaimer": "Forecast is a probabilistic estimate, not guaranteed box-office revenue."
        }

    def evaluate_test_coverage(self, y_true_log: np.ndarray, y_pred_log: np.ndarray) -> Dict[str, float]:
        """Calculates empirical test set coverage of the 10-90 quantile band."""
        lower_bound = y_pred_log - 1.282 * self.empirical_log_rmse
        upper_bound = y_pred_log + 1.282 * self.empirical_log_rmse
        
        inside = (y_true_log >= lower_bound) & (y_true_log <= upper_bound)
        empirical_coverage = float(inside.mean()) * 100.0
        
        return {
            "target_coverage_pct": 80.0,
            "empirical_coverage_pct": round(empirical_coverage, 2),
            "average_interval_log": round(float((upper_bound - lower_bound).mean()), 3)
        }
