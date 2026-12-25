"""Method directory and small, explicitly parameterized statistical tools."""
from types import SimpleNamespace
from functools import partial

import numpy as np
import pandas as pd
from scipy import stats

from .engine.rules import get_all_methods
from .utils.data_utils import ensure_numeric

GROUPS = {
    "基础统计": ["descriptive", "frequency", "interval", "quantiles", "outliers"],
    "量表与质量": ["reliability", "runs_test", "normality", "missing", "factor_analysis", "pca"],
    "差异检验": ["ttest_anova", "welch", "paired", "wilcoxon", "mann", "kruskal", "levene"],
    "关联与回归": ["correlation", "spearman", "kendall", "chi_square", "fisher", "regression"],
    "分群与定位": ["clustering", "correspondence", "fsqca"],
    "综合评价": ["nps", "ccsi_acsi", "fuzzy_eval", "sdgs"],
    "文本挖掘": ["sentiment", "tfidf", "lda_topic", "so_pmi"],
}

# Arguments in display order. A grouping field is always categorical.
EXTRA = {
    "frequency": ("频数与占比", "any"),
    "interval": ("均值置信区间", "num"),
    "quantiles": ("分位数统计", "num"),
    "outliers": ("IQR 异常值", "num"),
    "missing": ("缺失值统计", ""),
    "normality": ("Shapiro-Wilk 正态性检验", "num"),
    "pca": ("主成分分析 PCA", "multi"),
    "welch": ("Welch t 检验", "num group"),
    "paired": ("配对 t 检验", "num num"),
    "wilcoxon": ("Wilcoxon 符号秩检验", "num num"),
    "mann": ("Mann-Whitney U 检验", "num group"),
    "kruskal": ("Kruskal-Wallis 检验", "num group"),
    "levene": ("Levene 方差齐性检验", "num group"),
    "spearman": ("Spearman 秩相关", "num num"),
    "kendall": ("Kendall τ-b", "num num"),
    "fisher": ("Fisher 精确检验", "group group"),
}


def catalog():
    base = get_all_methods()
    result = []
    for group, ids in GROUPS.items():
        for key in ids:
            name, args = EXTRA[key] if key in EXTRA else (base[key].name, "")
            if key == "fsqca":
                name = "fsQCA 简化分析"
            if key == "ccsi_acsi":
                name = "满意度单因子 SEM"
            result.append(dict(id=key, name=name, category=group, args=args.split()))
    return result


def analyze(method, survey, fields=None, **kwargs):
    name, spec = EXTRA[method]
    cols = (fields or {}).get(method, [])
    kinds = spec.split()
    if spec == "multi":
        kinds = ["num"] * len(cols)
        if len(cols) < 2:
            raise ValueError("至少选择两列")
    if len(cols) != len(kinds) or len(set(cols)) != len(cols) or not set(cols) <= set(survey.df):
        raise ValueError("请选择不同的有效变量")
    numeric = [c for c, kind in zip(cols, kinds) if kind == "num"]
    data = ensure_numeric(survey.df[cols], numeric).replace([np.inf, -np.inf], np.nan)
    data = data.dropna()
    n = len(data)
    tables = []

    def add(title, rows):
        tables.append({"title": title, "data": rows})

    if method == "missing":
        add(name, [{"变量": c, "缺失数": int(s.isna().sum()), "缺失率": f"{s.isna().mean():.2%}"}
                   for c, s in survey.df.items()])
    elif not n:
        raise ValueError("没有可用记录")
    elif method == "frequency":
        add(name, [{"取值": str(v), "频数": int(count), "占比": f"{count/n:.2%}"}
                   for v, count in data.iloc[:, 0].value_counts().items()])
    elif method == "fisher":
        table = pd.crosstab(data.iloc[:, 0], data.iloc[:, 1])
        if table.shape != (2, 2):
            raise ValueError("Fisher 检验需要两个二分类变量")
        odds, prob = stats.fisher_exact(table.to_numpy())
        add("列联表", [{"行类别": str(i), "列类别": str(j), "频数": int(table.loc[i,j])}
                     for i in table.index for j in table.columns])
        add(name, {"优势比": float(odds) if np.isfinite(odds) else "∞", "双侧 p": float(prob)})
    elif method == "pca":
        from sklearn.decomposition import PCA
        sd = data.std()
        if n < 3 or (sd == 0).any():
            raise ValueError("至少需要三条记录且各列不能为常量")
        model = PCA(svd_solver="full").fit((data-data.mean()) / sd)
        rates = model.explained_variance_ratio_
        add(name, [{"成分": i+1, "特征值": float(e), "贡献率": f"{rates[i]:.2%}",
                    "累计贡献率": f"{rates[:i+1].sum():.2%}"} for i,e in enumerate(model.explained_variance_)])
        weights = model.components_.T * np.sqrt(model.explained_variance_)
        add("未旋转载荷", [{"变量": c, **{f"PC{j+1}": float(w) for j,w in enumerate(row)}}
                         for c,row in zip(cols,weights)])
    else:
        x = data.iloc[:,0].to_numpy(dtype=float)
        if n < 3:
            raise ValueError("有效记录不足三条")
        if method == "interval":
            margin = stats.t.ppf(.975,n-1) * stats.sem(x)
            add(name, {"均值": x.mean(), "95% 下限": x.mean()-margin, "95% 上限": x.mean()+margin})
        elif method in ("quantiles","outliers"):
            q1, q3 = np.quantile(x,[.25,.75])
            if method == "quantiles":
                add(name, {f"P{q}": np.percentile(x,q) for q in (0,5,25,50,75,95,100)})
            else:
                lo, hi = q1-1.5*(q3-q1), q3+1.5*(q3-q1)
                mask = (x < lo) | (x > hi)
                add(name, {"下界": lo,"上界": hi,"异常数": int(mask.sum())})
                if mask.any():
                    add("异常记录", [{"数据行号": int(i)+1, "取值": float(v)} for i,v in zip(data.index[mask],x[mask])])
        else:
            if method == "normality":
                if n > 5000 or np.ptp(x)==0:
                    raise ValueError("需要 3–5000 条有变异的记录")
                test = stats.shapiro(x)
            elif kinds[-1] == "group":
                groups = list(data.groupby(cols[1], sort=False))
                if len(groups)<2 or min(len(g) for _,g in groups)<2:
                    raise ValueError("至少两组，每组至少两条有效记录")
                if method in ("welch","mann") and len(groups)!=2:
                    raise ValueError("请选择恰好两个类别的分组变量")
                values = [g.iloc[:,0].to_numpy(dtype=float) for _,g in groups]
                add("分组概况", [{"组别": str(key), "样本量": len(v), "均值": v.mean(), "中位数": np.median(v)}
                             for (key,_),v in zip(groups,values)])
                test = {"welch": partial(stats.ttest_ind,equal_var=False), "mann":stats.mannwhitneyu,
                        "kruskal":stats.kruskal,"levene":stats.levene}[method](*values)
            else:
                test = {"paired":stats.ttest_rel, "wilcoxon":stats.wilcoxon,
                        "spearman":stats.spearmanr,"kendall":stats.kendalltau}[method](x,data.iloc[:,1].to_numpy(dtype=float))
            if not np.isfinite([test.statistic,test.pvalue]).all():
                raise ValueError("统计量无定义，请检查常量或完全相同的变量")
            add(name, {"统计量": float(test.statistic), "p 值": f"{test.pvalue:.6g}"})
    return {"tables": tables, "interpretation": f"{' × '.join(cols)}　N = {n}"}


def registry():
    base = {key: f"src.executor.methods.{key}" for key in get_all_methods()}
    base.update({key: SimpleNamespace(run=partial(analyze,key)) for key in EXTRA})
    return base
