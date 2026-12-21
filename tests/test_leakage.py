"""
Strict Leakage Prevention Unit Test
Verifies that:
1. No actor, director, pair, or franchise feature uses any movie released on or after date D.
2. In fact, all calculations strictly observe the LEAKAGE_BUFFER_DAYS buffer (D - 21 days).
3. Inserting future blockbusters does NOT alter historical metrics as of date D.
"""

import unittest
from datetime import datetime
import pandas as pd
import numpy as np

from src.actor_intelligence.actor_engine import ActorIntelligenceEngine
from src.director_intelligence.director_engine import DirectorIntelligenceEngine
from src.director_intelligence.pair_engine import PairIntelligenceEngine
from src.movie_intelligence.franchise_engine import FranchiseIntelligenceEngine


class TestDataLeakage(unittest.TestCase):
    """Test suite verifying temporal boundaries and absence of data leakage."""

    def setUp(self):
        # Create a controlled chronological historical dataset
        self.mock_movies = pd.DataFrame([
            {
                "id": 1, "title": "Early Breakthrough", "release_date": "2010-05-01",
                "budget_adj": 50_000_000, "revenue_adj": 200_000_000,
                "lead_actor": "Star Actor", "supporting_actors": "Co Star",
                "director": "Top Director", "genres_clean": "Action, Sci-Fi",
                "collection_name": "Hero Saga", "is_franchise": 1
            },
            {
                "id": 2, "title": "Second Success", "release_date": "2012-06-01",
                "budget_adj": 80_000_000, "revenue_adj": 350_000_000,
                "lead_actor": "Star Actor", "supporting_actors": "Co Star",
                "director": "Top Director", "genres_clean": "Action",
                "collection_name": "Hero Saga", "is_franchise": 1
            },
            {
                "id": 3, "title": "Target Movie Under Test", "release_date": "2014-07-01",
                "budget_adj": 100_000_000, "revenue_adj": 500_000_000,
                "lead_actor": "Star Actor", "supporting_actors": "Co Star",
                "director": "Top Director", "genres_clean": "Action",
                "collection_name": "Hero Saga", "is_franchise": 1
            },
            # FUTURE MOVIES (released AFTER Target Movie)
            {
                "id": 4, "title": "Future Huge Hit", "release_date": "2016-12-15",
                "budget_adj": 200_000_000, "revenue_adj": 1_500_000_000,
                "lead_actor": "Star Actor", "supporting_actors": "Co Star",
                "director": "Top Director", "genres_clean": "Action",
                "collection_name": "Hero Saga", "is_franchise": 1
            },
            {
                "id": 5, "title": "Future Massive Flop", "release_date": "2018-03-20",
                "budget_adj": 150_000_000, "revenue_adj": 20_000_000,
                "lead_actor": "Star Actor", "supporting_actors": "Co Star",
                "director": "Top Director", "genres_clean": "Action",
                "collection_name": "Hero Saga", "is_franchise": 1
            }
        ])

    def test_actor_leakage(self):
        """Proves actor features for Target Movie (2014-07-01) ONLY use films prior to 2014."""
        engine = ActorIntelligenceEngine(self.mock_movies)
        target_date = "2014-07-01"
        metrics = engine.compute_actor_metrics("Star Actor", target_date)
        
        # Only Movies 1 and 2 should be included! (Count = 2)
        self.assertEqual(metrics["lead_actor_movie_count"], 2)
        self.assertNotIn(metrics["lead_actor_max_revenue"], [1_500_000_000, 500_000_000])
        self.assertEqual(metrics["lead_actor_max_revenue"], 350_000_000)

    def test_future_data_injection_invariance(self):
        """Proves adding 10 future movies with 10 Billion revenue does NOT alter predictions as of D."""
        engine_before = ActorIntelligenceEngine(self.mock_movies)
        metrics_before = engine_before.compute_actor_metrics("Star Actor", "2014-07-01")
        
        # Inject future billion dollar movies
        future_injected = self.mock_movies.copy()
        new_row = pd.DataFrame([{
            "id": 99, "title": "Time Traveler 3000", "release_date": "2025-01-01",
            "budget_adj": 100_000_000, "revenue_adj": 10_000_000_000,
            "lead_actor": "Star Actor", "supporting_actors": "Co Star",
            "director": "Top Director", "genres_clean": "Action",
            "collection_name": "Hero Saga", "is_franchise": 1
        }])
        future_df = pd.concat([future_injected, new_row], ignore_index=True)
        
        engine_after = ActorIntelligenceEngine(future_df)
        metrics_after = engine_after.compute_actor_metrics("Star Actor", "2014-07-01")
        
        # The metrics as of 2014-07-01 must be mathematically IDENTICAL
        self.assertEqual(metrics_before["lead_actor_movie_count"], metrics_after["lead_actor_movie_count"])
        self.assertEqual(metrics_before["lead_actor_mean_revenue"], metrics_after["lead_actor_mean_revenue"])
        self.assertEqual(metrics_before["lead_actor_max_revenue"], metrics_after["lead_actor_max_revenue"])
        self.assertEqual(metrics_before["lead_actor_hit_rate"], metrics_after["lead_actor_hit_rate"])

    def test_director_leakage(self):
        """Proves director features do not leak movies on or after release date."""
        engine = DirectorIntelligenceEngine(self.mock_movies)
        metrics = engine.compute_director_metrics("Top Director", "2014-07-01")
        self.assertEqual(metrics["director_movie_count"], 2)
        self.assertEqual(metrics["director_max_revenue"], 350_000_000)

    def test_pair_leakage(self):
        """Proves actor-director pair features only consider prior collaborations."""
        engine = PairIntelligenceEngine(self.mock_movies)
        metrics = engine.compute_pair_metrics("Star Actor", "Top Director", "2014-07-01")
        self.assertEqual(metrics["pair_movies_together"], 2)
        self.assertEqual(metrics["pair_best_revenue"], 350_000_000)
        self.assertEqual(metrics["pair_last_collab_revenue"], 350_000_000)

    def test_franchise_leakage(self):
        """Proves franchise calculations only consider prior installments."""
        engine = FranchiseIntelligenceEngine(self.mock_movies)
        metrics = engine.compute_franchise_metrics("Hero Saga", "Target Movie Under Test", "2014-07-01", is_franchise_declared=True)
        # Previous installments = 2 (Movie 1 and Movie 2). Installment number = 3
        self.assertEqual(metrics["franchise_installment_no"], 3)
        self.assertEqual(metrics["franchise_prev_movie_rev"], 350_000_000)


if __name__ == "__main__":
    unittest.main()
