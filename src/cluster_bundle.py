"""Portable cluster exports from a single saved analysis."""
import io
import json
import zipfile

import pandas as pd
from pydantic import BaseModel

from .utils.data_utils import ensure_numeric


class Dimension(BaseModel):
    name: str
    columns: list[str]


class ClusterPlan(BaseModel):
    dimensions: list[Dimension]
    k: int | None = None
    source_note: str = "上传数据，来源未核验"


def compute(df, plan):
    from .cluster_stats import analyze

    names = [d.name.strip() for d in plan.dimensions]
    cols = [c for d in plan.dimensions for c in d.columns]
    if len(names) < 2 or not all(names) or len(names) != len(set(names)):
        raise ValueError("请设置至少两个名称不同的维度")
    if len(set(cols)) != len(cols) or not set(cols) <= set(df.columns):
        raise ValueError("题项重复或不存在，请检查维度设置")
    numeric = ensure_numeric(df[cols], cols)
    scores = pd.DataFrame(index=df.index)
    for name, dim in zip(names, plan.dimensions):
        if not dim.columns:
            raise ValueError(f"请为「{name}」选择题项")
        scores[name] = numeric[dim.columns].mean(axis=1, skipna=False)
    result = analyze(scores, names, plan.k)
    result["plan"] = plan.model_dump()
    return result


def package(run, charts, word):
    result = run["cluster"]
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for i, (name, data) in enumerate(charts.items(), 1):
            safe = "".join(c if c.isalnum() else "_" for c in name)
            archive.writestr(f"图{i:02}_{safe}.png", data)
        archive.writestr("分析报告.docx", word)
        archive.writestr("结果与配置.json", json.dumps(result, ensure_ascii=False, indent=2))
        for key, title in [("candidates", "类别数比较"), ("anova", "方差分解"), ("pca", "主成分")]:
            frame = pd.DataFrame(result[key])
            archive.writestr(title + ".csv", frame.to_csv(index=False).encode("utf-8-sig"))
        frame = pd.DataFrame(result["centers"], columns=result["columns"])
        frame.insert(0, "类别编号", range(1, len(frame)+1))
        frame.insert(1, "记录数", result["counts"])
        archive.writestr("聚类中心.csv", frame.to_csv(index=False).encode("utf-8-sig"))
        rows = pd.DataFrame({"原始数据行号（不含表头）": result["row_numbers"],
                             "类别": result["labels"], "轮廓系数": result["silhouettes"]})
        archive.writestr("分组明细.csv", rows.to_csv(index=False).encode("utf-8-sig"))
    return output.getvalue()
