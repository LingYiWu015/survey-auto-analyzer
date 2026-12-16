from pathlib import Path
import unittest

import numpy as np
import pandas as pd
from streamlit.testing.v1 import AppTest

from src.executor.methods import regression
from src.parser.survey_parser import survey_from_frame, get_analysis_summary

ROOT = Path(__file__).resolve().parents[1]


class SurveyWorkflow(unittest.TestCase):
    def test_edit_responses(self):
        df = pd.DataFrame({"score": [1, 2, 3]})
        df.loc[3] = 4
        df.loc[1, "score"] = 4
        survey = survey_from_frame(df.drop(0), corrections={"score": "continuous"})
        self.assertEqual(survey.sample_size, 3)
        self.assertEqual(survey.questions[0].n_unique, 2)
        self.assertEqual(get_analysis_summary(survey).iloc[0]["变量类型"], "continuous")

    def test_regression_ignores_unrelated_missing_values(self):
        df = pd.DataFrame(np.random.default_rng(8).normal(size=(60, 16)),
                          columns=[f"x{i}" for i in range(16)])
        types = dict.fromkeys(df.columns, "continuous")
        df["note"] = None
        result = regression.run(survey_from_frame(df, corrections=types), target="x15")
        self.assertIn("x15", result["tables"][0]["title"])

    def test_report_history(self):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()

        def click(label):
            next(x for x in app.button if label in x.label).click().run()
            self.assertFalse(app.exception)
            self.assertFalse(app.error)

        app.checkbox[0].uncheck().run()
        sample = ROOT / "tests/sample_data/sample_survey_data.csv"
        app.file_uploader[0].set_value((sample.name, sample.read_bytes(), "text/csv")).run()
        click("开始智能")
        click("生成草稿")
        next(t for t in app.text_input if t.label == "报告名称").set_value("example")
        click("重命名")
        self.assertEqual(next(iter(app.session_state.history.values()))["name"], "example")
        click("删除")
        self.assertFalse(app.session_state.history)
        click("移除当前")
        self.assertIsNone(app.session_state.survey_def)

    def test_example_and_results(self):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()

        def click(label):
            next(b for b in app.button if label in b.label).click().run()
            self.assertFalse(app.exception)
            self.assertFalse(app.error)

        click("体验示例")
        self.assertTrue(any(x.label == "查看题目" for x in app.selectbox))
        app.radio[0].set_value(app.radio[0].options[1]).run()
        click("开始智能")
        app.multiselect[0].set_value(["regression"]).run()
        click("开始执行")
        method = next(x for x in app.selectbox if x.label == "查看方法")
        method.set_value("regression").run()
        self.assertFalse(app.exception)
        self.assertTrue(any(b.label == "下载此表" for b in app.get("download_button")))
