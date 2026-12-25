import json
import unittest

import numpy as np
import pandas as pd
from scipy.stats import f_oneway

from src.cluster_stats import analyze


class ClusterStatsTest(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(77)
        self.df = pd.DataFrame(
            np.vstack([rng.normal(i, .1, (20, 3)) for i in (1, 4)]), columns=list("abc")
        )
        self.cols = list(self.df)

    def test_reference_and_repeatability(self):
        out = analyze(self.df, self.cols)
        self.assertEqual(out, analyze(self.df, self.cols))
        json.dumps(out, allow_nan=False)
        self.assertEqual(out["k"], 2)
        self.assertEqual(out["counts"], [20, 20])
        self.assertEqual(len(out["candidates"]), 8)
        self.assertIsNone(out["candidates"][0]["silhouette"])
        self.assertAlmostEqual(out["candidates"][0]["sse"], 120)
        self.assertAlmostEqual(out["silhouette"], np.mean(out["silhouettes"]))
        self.assertAlmostEqual(out["pca"][-1]["cumulative"], 100)
        weights = np.array(out["loadings"])
        np.testing.assert_allclose(weights @ weights.T, self.df.corr())
        for j, column in enumerate(self.cols):
            expected = f_oneway(self.df[column][:20], self.df[column][20:]).statistic
            self.assertAlmostEqual(out["anova"][j]["F"], expected)
        grouped = self.df.groupby(out["labels"]).mean()
        np.testing.assert_allclose(grouped, out["centers"])

    def test_manual_k_complete_cases_only(self):
        self.df.loc[0, "a"] = np.inf
        self.df.loc[4, "c"] = np.nan
        self.df["ignored"] = np.nan
        out = analyze(self.df, self.cols, k=3)
        self.assertEqual(out["k"], 3)
        self.assertEqual(out["excluded"], 2)
        self.assertEqual(out["row_numbers"], [2, 3, 4, *range(6, 41)])
        self.assertEqual(len(out["projection"]), 38)

    def test_duplicates_and_zero_residual_variance(self):
        df = pd.DataFrame({"x": [1, 1, 5, 5], "y": [0, 0, 2, 2]})
        out = analyze(df, df.columns)
        self.assertEqual(len(out["candidates"]), 2)
        self.assertIsNone(out["anova"][0]["F"])
        json.dumps(out, allow_nan=False)
        with self.assertRaises(ValueError):
            analyze(df, df.columns, 3)

    def test_invalid_input(self):
        with self.assertRaisesRegex(ValueError, "没有变异"):
            analyze(self.df.assign(c=1), self.cols)
        with self.assertRaises(ValueError):
            analyze(self.df, ["a", "a"])
        with self.assertRaises(ValueError):
            analyze(self.df.head(2), self.cols)
