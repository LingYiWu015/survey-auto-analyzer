import unittest

import numpy as np
import pandas as pd
from scipy import stats

from src.tools_catalog import analyze, registry, catalog, EXTRA
from src.parser.survey_parser import survey_from_frame


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.df = pd.DataFrame({"x":[1,2,3,5,6,7,8,13],"y":[7,1,9,3,2,6,8,4],
                                "group":list("aaaabbbb"),"flag":list("yyynnynn")})
        self.s = survey_from_frame(self.df)

    def test_ids_and_execution(self):
        ids = [m["id"] for m in catalog()]
        self.assertCountEqual(ids, list(registry()))
        for key, (_, specification) in EXTRA.items():
            with self.subTest(method=key):
                fields = {"":[], "num":["x"], "any":["group"], "num num":["x","y"],
                          "num group":["x","group"], "group group":["group","flag"],
                          "multi":["x","y"]}[specification]
                output = analyze(key,self.s,{key:fields})
                self.assertTrue(output["tables"][0]["data"])

    def test_pairwise_missing(self):
        self.df.loc[1,"x"] = np.nan
        self.df.loc[2,"y"] = np.nan
        s = survey_from_frame(self.df)
        r = analyze("spearman", s, {"spearman":["x","y"]})
        self.assertIn("N = 6", r["interpretation"])
        self.assertAlmostEqual(r["tables"][0]["data"]["统计量"],self.df.x.corr(self.df.y, method="spearman"))

    def test_welch(self):
        r = analyze("welch",self.s,{"welch":["x","group"]})
        expected = stats.ttest_ind(self.df.x[:4], self.df.x[4:], equal_var=False)
        self.assertAlmostEqual(r["tables"][-1]["data"]["统计量"], expected.statistic)

    def test_same_column(self):
        with self.assertRaises(ValueError):
            analyze("paired",self.s,{"paired":["x","x"]})
