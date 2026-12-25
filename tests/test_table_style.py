import unittest
from io import BytesIO
from unittest.mock import patch

from docx import Document
from docx.oxml.ns import qn

from src.api import word, table_options
from src.table_style import TableStyle


class TableExportTest(unittest.TestCase):
    def test_word_style(self):
        style = TableStyle(
            font="宋体", size=10.5, heading=14, vertical=5, horizontal=6, line=1.5,
            digits=2, percent=1, grouping=True, bold=True, firstBold=False,
            headerAlign="center", align="right", first="left", border="three",
            ink="#112233", headInk="#222222", head="#b7db9c", paper="#ffffff",
            stripe="#eeeeee", rule="#334455",
        )
        rows = [{"组别": "一", "数值": 1234.125, "比例": "15.45%"},
                {"组别": "二", "数值": 42, "比例": "84.55%"}]
        run = dict(project="测试", name="示例", count=2, date="2026",
                   results=[dict(method_name="统计", error_message="", interpretation="",
                                 warnings=[], tables=[dict(title="表一", data=rows)])])
        with patch("src.api.result", return_value=run):
            doc = Document(BytesIO(word(1, table_options(style.model_dump_json())).body))
        table = doc.tables[0]
        header = table.cell(0, 0)
        self.assertEqual(header.paragraphs[0].runs[0].font.size.pt, 14)
        self.assertEqual(header._tc.xpath("./w:tcPr/w:shd")[0].get(qn("w:fill")), "b7db9c")
        self.assertEqual(header._tc.xpath("./w:tcPr/w:tcBorders/w:top")[0].get(qn("w:sz")), "12")
        self.assertEqual(table.cell(1, 1).text, "1,234.13")
        self.assertEqual(table.cell(1, 2).text, "15.5%")
        self.assertEqual(table.cell(2, 1).text, "42")
        self.assertEqual(rows[0]["数值"], 1234.125)
