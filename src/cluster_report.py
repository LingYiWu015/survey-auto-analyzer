"""Editable Chinese K-means reports generated from the saved numeric result."""
from io import BytesIO
from math import isfinite
from statistics import mean

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


def _fmt(value, digits=3):
    if value is None or not isfinite(value):
        return "—"
    return f"{value:.{digits}f}"


def _layout(doc):
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.left_margin = section.right_margin = Cm(2.4)
    section.top_margin = section.bottom_margin = Cm(2.2)
    for name, size, color, east in [
        ("Normal", 11.5, "203344", "宋体"),
        ("Title", 19, "123E60", "黑体"),
        ("Heading 1", 15, "155971", "黑体"),
        ("Caption", 10, "174D62", "黑体"),
        ("Header", 9, "147771", "黑体"),
        ("Footer", 9, "45687A", "宋体"),
    ]:
        style = doc.styles[name]
        style.font.name = "Times New Roman"
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor.from_string(color)
        style.font.italic = False
        fonts = style.element.rPr.rFonts
        for attr in list(fonts.attrib):
            if "theme" in attr.lower():
                del fonts.attrib[attr]
        fonts.set(qn("w:eastAsia"), east)
        fmt = style.paragraph_format
        fmt.space_before, fmt.space_after = Pt(0), Pt(6)
        fmt.line_spacing = 1.28 if name == "Normal" else 1.1
    for border in doc.styles["Title"].element.xpath("./w:pPr/w:pBdr/w:bottom"):
        border.set(qn("w:val"), "nil")
    section.header.paragraphs[0].text = "问卷分析工作台　　　 K-MEANS　聚类分析"
    footer = section.footer.paragraphs[0]
    footer.alignment = 1
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    footer._p.append(field)


def build(result, charts, title, source_note, style=None):
    """Return an editable DOCX, keeping chart numbers aligned with the ZIP."""
    doc = Document()
    _layout(doc)
    doc.core_properties.title = title
    doc.core_properties.author = ""
    k, n = result["k"], result["n"]
    cols, sizes = result["columns"], result["counts"]
    centers = result["centers"]
    plan = result.get("plan") or {}
    figures = list(enumerate(charts.items(), 1))
    used = set()
    table_number = 0

    def heading(text):
        doc.add_heading(text, level=1).paragraph_format.page_break_before = True

    def body(text, note=False):
        p = doc.add_paragraph()
        p.alignment = 3
        r = p.add_run(text)
        if note:
            r.font.size = Pt(9.5)
            r.font.color.rgb = RGBColor.from_string("466478")
        else:
            p.paragraph_format.first_line_indent = Pt(23)

    def caption(text, above):
        p = doc.add_paragraph(text, style="Caption")
        p.alignment = 1
        p.paragraph_format.keep_with_next = above

    def figure(key, height=7.0):
        for i, (name, png) in figures:
            if i in used or key not in name:
                continue
            used.add(i)
            p = doc.add_paragraph()
            p.alignment = 1
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.0
            image = p.add_run().add_picture(BytesIO(png), width=Cm(15.7))
            if image.height > Cm(height):
                image.width = int(image.width * Cm(height) / image.height)
                image.height = Cm(height)
            caption(f"图 {i}　{name}", False)

    def number(value, digits=3):
        if style and value is not None and isfinite(value):
            return style.number(value, digits if style.digits < 0 else style.digits)
        return _fmt(value, digits)

    def percent(value, digits=1):
        if style and style.percent >= 0:
            return style.number(value, style.percent) + "%"
        return f"{value:.{digits}f}%"

    def table(name, headers, rows, first=4.0):
        nonlocal table_number
        table_number += 1
        caption(f"表 {table_number}　{name}", True)
        t = doc.add_table(rows=0, cols=len(headers))
        t.autofit = False
        for i, column in enumerate(t.columns):
            column.width = Cm(first if i == 0 else (16.2-first)/(len(headers)-1))
        if style:
            from .table_style import populate
            populate(t, headers, rows, style)
            return
        for i, values in enumerate([headers, *rows]):
            row = t.add_row()
            props = row._tr.get_or_add_trPr()
            props.append(OxmlElement("w:cantSplit"))
            if i == 0:
                props.append(OxmlElement("w:tblHeader"))
            for j, (cell, value) in enumerate(zip(row.cells, values)):
                shade = OxmlElement("w:shd")
                shade.set(qn("w:fill"), "CDE6E6" if not i else ("F0F6F9" if i % 2 else "FFFFFF"))
                cell._tc.get_or_add_tcPr().append(shade)
                p = cell.paragraphs[0]
                p.alignment = 2 if j else 0
                p.paragraph_format.space_before = Pt(3)
                p.paragraph_format.space_after = Pt(3)
                p.paragraph_format.line_spacing = 1.05
                p.paragraph_format.keep_with_next = not i
                r = p.add_run(str(value))
                r.font.size = Pt(10)
                r.bold = not i

    doc.add_heading(title, 0)
    doc.add_heading("一、评价维度与样本范围", 1)
    excluded = result["excluded"]
    body(f"本次分析共读取{n+excluded:,}条记录，其中{n:,}条具备全部入模指标。"
         f"将{len(cols)}个维度分别标准化后，按评分组合划分为{k}类。"
         "表中各类占比均以纳入分析的记录数为分母。")
    body(f"数据来源　{source_note or '未注明'}。未纳入聚类的记录共{excluded:,}条。", True)
    figure("题项", 8)
    dims = plan.get("dimensions", [])
    if dims:
        table("指标构成与计分", ["评价维度", "题项数", "题项示例（首题）"],
              [(d["name"], len(d["columns"]), d["columns"][0]) for d in dims])
        body("每个维度取所含题项的算术平均值。任何一个所选题项缺失时，该条记录不参与聚类。", True)
    else:
        body("输入指标包括" + "、".join(cols) + "。")
    table("模型概要", ["算法", "输入维度", "类别数", "平均轮廓系数"],
          [("K-means", len(cols), k, number(result["silhouette"], 4))])

    heading("二、类别数的选择")
    candidates = result["candidates"]
    valid = [x for x in candidates if x.get("silhouette") is not None]
    best = max(valid, key=lambda x: x["silhouette"])
    body(f"按平均轮廓系数比较，候选方案中以{best['k']}类的得分最高"
         f"（{best['silhouette']:.4f}）。"
         + (f"本次按指定方案保留{k}类，与最高得分相差{best['silhouette'] - result['silhouette']:.6f}。" if plan.get("k") or k != best["k"] else
            f"据此采用{k}类方案。"))
    figure("类别数", 5.5)
    table("各方案的拟合与分离程度", ["类别数", "组内平方和", "平均轮廓系数", "混合模型 BIC"],
          [(c["k"], number(c["sse"], 2), number(c["silhouette"], 4), number(c.get("bic"), 2))
           for c in candidates], 2.4)
    body("增加类别通常会降低组内平方和。轮廓系数同时考虑同组记录的接近程度及与其他组的距离。单一类别没有组间距离，故不计算轮廓系数。", True)
    bic = [x for x in candidates if x.get("bic") is not None]
    if bic:
        optimum = min(bic, key=lambda x: x["bic"])
        figure("BIC", 5.1)
        body(f"另以球形协方差高斯混合模型作对照，BIC 在{optimum['k']}个成分时最低"
             f"（{optimum['bic']:.2f}）。该指标只比较混合模型的候选方案。", True)

    heading("三、各类规模与分组边界")
    groups = [[] for _ in sizes]
    for label, score in zip(result["labels"], result["silhouettes"]):
        groups[label-1].append(score)
    negative = [sum(x < 0 for x in group) for group in groups]
    body(f"各组规模介于{min(sizes)}至{max(sizes)}条之间。共{sum(negative)}条记录"
         f"（{sum(negative)/n:.1%}）到另一组的平均距离小于到本组其他记录的平均距离，"
         "其轮廓系数为负。")
    figure("个体轮廓", 6.6)
    figure("占比", 5.9)
    table("组内轮廓系数与负值记录", ["组别", "记录数", "占比", "平均值", "负值数", "负值率"],
          [(f"第{i+1}类", size, percent(size*100/n), number(mean(groups[i])),
            negative[i], percent(negative[i]*100/size)) for i, size in enumerate(sizes)], 2.5)

    heading("四、聚类中心与各组特征")
    body("为保留原量表的含义，下表列出各组的原始均值。各组特征则根据标准化后偏离全体均值最多的维度描述，避免不同计分范围影响比较。")
    figure("中心", 7.5)
    for start in range(0, k, 5):
        ids = range(start, min(start+5, k))
        table("各组的指标均值", ["维度", *[f"第{i+1}类" for i in ids]],
              [(name, *[number(centers[i][j], 2) for i in ids]) for j, name in enumerate(cols)])
    overall = [sum(size*x for size, x in zip(sizes, values))/n for values in zip(*centers)]
    errors = {a["variable"]: a for a in result["anova"]}
    def spread(j):
        a = errors[cols[j]]
        return ((a["between_ms"]*(k-1)+a["within_ms"]*(n-k))/n)**0.5
    scales = [spread(j) or 1 for j in range(len(cols))]
    for i, row in enumerate(centers):
        j = max(range(len(cols)), key=lambda j: abs(row[j]-overall[j])/scales[j])
        body(f"第{i+1}类（{sizes[i]/n:.1%}）　「{cols[j]}」均值为{row[j]:.2f}，"
             f"全体均值为{overall[j]:.2f}，标准化差值为{(row[j]-overall[j])/scales[j]:+.2f}。")

    heading("五、维度间的区分程度")
    body("组间均方衡量各组中心的差异，组内均方衡量同组记录的波动。两者之比为 F 值，数值越大，表示该维度上各组均值的差距相对于组内波动越大。")
    figure("F值", 8)
    table("聚类变量方差分解", ["维度", "组间均方", "组内均方", "F 值"],
          [(a["variable"], number(a["between_ms"]), number(a["within_ms"]), number(a["F"], 2))
           for a in result["anova"]])
    body(f"组间、组内自由度分别为{k-1}和{n-k}。这些维度已用于分组，F 值仅用于描述组间差异，不作为独立显著性检验。", True)

    heading("六、主成分与二维分布")
    pca = result["pca"]
    body(f"前两个主成分累计解释{pca[1]['cumulative']:.2f}%的变异。"
         "投影保留了原聚类的类别标签，图中的点位距离仅反映这两个方向上的差异。")
    figure("碎石", 5.1)
    table("主成分解释的变异", ["主成分", "特征值", "贡献率", "累计贡献率"],
          [(x["component"], number(x["eigenvalue"]), percent(x["variance"], 2),
            percent(x["cumulative"], 2)) for x in pca])
    figure("投影", 6.1)
    table("二维投影的主成分载荷", ["维度", "第一主成分", "第二主成分"],
          [(name, number(row[0]), number(row[1])) for name, row in zip(cols, result["loadings"])])
    figure("")
    stream = BytesIO()
    doc.save(stream)
    return stream.getvalue()
