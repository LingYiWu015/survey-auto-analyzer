import unittest

import pandas as pd

from src.cluster_bundle import ClusterPlan, Dimension, compute
from src.parser.variable_classifier import classify_column


class ClusterInputTests(unittest.TestCase):
    def test_channel_question_is_not_platform_metadata(self):
        answers = pd.Series(["非常同意", "比较同意", "一般", "不太同意", "非常不同意"] * 10)
        self.assertEqual(classify_column("有渠道监督流程", answers), "likert_scale")
        self.assertEqual(classify_column("渠道", answers), "metadata")

    def test_groups_and_original_row_positions(self):
        df = pd.DataFrame({"a": [1, 2, 3, 4, 5], "b": [1, None, 3, 4, 5],
                           "c": ["非常同意", "一般", "一般", "不同意", "非常不同意"]})
        plan = ClusterPlan(k=2, dimensions=[Dimension(name="A", columns=["a", "b"]),
                                            Dimension(name="B", columns=["c"])])
        result = compute(df, plan)
        self.assertEqual(result["row_numbers"], [1, 3, 4, 5])
        self.assertEqual(result["excluded"], 1)
        plan.dimensions[1].columns.append("a")
        with self.assertRaisesRegex(ValueError, "重复"):
            compute(df, plan)
