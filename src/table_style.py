"""Table formatting shared by the report and cluster downloads."""
import re
from decimal import Decimal, ROUND_HALF_UP, localcontext
from typing import Annotated, Literal

from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor
from pydantic import BaseModel, Field

Color = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]
Align = Literal["left", "center", "right"]


class TableStyle(BaseModel):
    font: Literal["宋体", "黑体", "微软雅黑", "楷体", "Arial", "Times New Roman"]
    size: float = Field(ge=7, le=24)
    heading: float = Field(ge=7, le=28)
    vertical: float = Field(ge=0, le=18)
    horizontal: float = Field(ge=0, le=20)
    line: float = Field(ge=0.25, le=4)
    digits: int = Field(ge=-1, le=8)
    percent: int = Field(ge=-1, le=6)
    grouping: bool
    bold: bool
    firstBold: bool
    headerAlign: Align
    align: Align
    first: Align
    border: Literal["three", "grid", "rows", "none"]
    ink: Color
    headInk: Color
    head: Color
    paper: Color
    stripe: Color
    rule: Color

    def number(self, value, digits=None):
        if isinstance(value, str) and self.percent >= 0 and re.fullmatch(r"-?\d+(?:\.\d+)?%", value):
            return self.number(float(value[:-1]), self.percent) + "%"
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            return str(value)
        precision = self.digits if digits is None else digits
        group = "," if self.grouping else ""
        if precision < 0 or (digits is None and int(value) == value):
            value = int(value) if int(value) == value else value
            return format(value, group)
        with localcontext() as ctx:
            ctx.prec = 330
            rounded = Decimal(str(value)).quantize(Decimal(1).scaleb(-precision), rounding=ROUND_HALF_UP)
        return format(rounded, f"{group}.{precision}f")


def node(name, **attrs):
    element = OxmlElement("w:" + name)
    for key, value in attrs.items():
        element.set(qn("w:" + key), str(value))
    return element


def populate(table, headers, rows, s):
    margins = node("tblCellMar")
    for side in ("top", "bottom", "left", "right"):
        pad = s.vertical if side in ("top", "bottom") else s.horizontal
        margins.append(node(side, w=round(20*pad), type="dxa"))
    table._tbl.tblPr.append(margins)
    align = {"left": 0, "center": 1, "right": 2}
    for i, values in enumerate([headers, *rows]):
        row = table.add_row()
        props = row._tr.get_or_add_trPr()
        props.append(node("cantSplit"))
        if not i:
            props.append(node("tblHeader"))
        for j, (cell, value) in enumerate(zip(row.cells, values)):
            tc = cell._tc.get_or_add_tcPr()
            borders = node("tcBorders")
            for side in ("top", "bottom", "left", "right"):
                show = (s.border == "grid" or
                        (side == "bottom" and (s.border == "rows" or
                         (s.border == "three" and i in (0, len(rows))))) or
                        (side == "top" and not i and s.border in ("three", "rows")))
                borders.append(node(side, val="single" if show else "nil",
                                    sz=round(8*s.line), color=s.rule[1:]))
            tc.append(borders)
            tc.append(node("shd", fill=(s.head if not i else s.stripe if i%2==0 else s.paper)[1:]))
            p = cell.paragraphs[0]
            p.alignment = align[s.headerAlign if not i else s.align if j else s.first]
            fmt = p.paragraph_format
            fmt.space_before = fmt.space_after = Pt(0)
            fmt.line_spacing = 1.25
            fmt.keep_with_next = not i
            r = p.add_run(s.number(value) if i else str(value))
            r.font.name = s.font
            r._r.rPr.rFonts.set(qn("w:eastAsia"), s.font)
            r.font.size = Pt(s.size if i else s.heading)
            r.font.color.rgb = RGBColor.from_string((s.ink if i else s.headInk)[1:])
            r.bold = s.bold if not i else s.firstBold and j == 0
