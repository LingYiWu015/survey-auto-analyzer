"""Deterministic diagnostics for K-means on complete, standardized survey scores."""
from numbers import Integral

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_samples
from sklearn.mixture import GaussianMixture
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits


SEED = 42
RESTARTS = 30


def _components(x):
    model = PCA(svd_solver="full").fit(x)
    # StandardScaler uses population variance, PCA uses sample variance.
    # Adjust eigenvalues to those of the correlation matrix (trace = p).
    eigenvalues = model.explained_variance_ratio_ * x.shape[1]
    var = model.explained_variance_ratio_ * 100
    summary = [
        dict(component=i, eigenvalue=float(e), variance=float(v), cumulative=float(c))
        for i, (e, v, c) in enumerate(zip(eigenvalues, var, var.cumsum()), 1)
    ]
    return dict(
        pca=summary,
        loadings=(model.components_.T * np.sqrt(eigenvalues)).tolist(),
        projection=model.transform(x)[:, :2].tolist(),
    )


def _describe(raw, labels, columns, k):
    """Descriptive F ratios only. Cluster membership was chosen from the data."""
    counts = np.bincount(labels, minlength=k)
    centers = np.stack([raw[labels == j].mean(axis=0) for j in range(k)])
    between = (counts @ (centers - raw.mean(axis=0)) ** 2) / (k - 1)
    within = np.sum((raw - centers[labels]) ** 2, axis=0) / (len(raw) - k)
    # Identical data within clusters can differ from their mean by round-off.
    tolerance = (np.finfo(float).eps * len(raw) * np.max(abs(raw), axis=0)) ** 2
    anova = [
        dict(variable=col, between_ms=float(b), within_ms=float(w) if w > tol else 0.,
             F=float(b / w) if w > tol else None)
        for col, b, w, tol in zip(columns, between, within, tolerance)
    ]
    return dict(counts=counts.tolist(), centers=centers.tolist(), anova=anova)


def analyze(df, columns, k=None):
    """Return JSON-ready diagnostics. Null F denotes zero within-group variance.

    Automatic selection maximizes the unrounded mean silhouette, preferring
    smaller k in ties. Spherical mixture BIC is a separate comparison only.
    """
    columns = list(columns)
    if len(columns) < 2 or len(set(columns)) != len(columns):
        raise ValueError("请至少选择两个不同的维度")
    if not set(columns).issubset(df.columns) or not df.columns.is_unique:
        raise ValueError("维度缺失或数据表中存在重名列")
    values = df[columns].apply(pd.to_numeric, errors="coerce").to_numpy(
        dtype=float, na_value=np.nan
    )
    valid = np.isfinite(values).all(axis=1)
    raw = values[valid]
    n = len(raw)
    if n < 3:
        raise ValueError("完整记录不足 3 条，无法比较轮廓系数")
    constant = [str(c) for c, span in zip(columns, np.ptp(raw, axis=0)) if span == 0]
    if constant:
        raise ValueError("以下维度没有变异，请移除后重试：" + "、".join(constant))

    x = StandardScaler().fit_transform(raw)
    maximum = min(8, n - 1, len(np.unique(x, axis=0)))
    if k is not None and (not isinstance(k, Integral) or not 2 <= k <= maximum):
        raise ValueError(f"当前数据的类别数须为 2 至 {maximum} 的整数")

    candidates = []
    best = None
    warnings = []
    with threadpool_limits(limits=1):
        for size in range(1, maximum + 1):
            km = KMeans(n_clusters=size, n_init=RESTARTS, random_state=SEED).fit(x)
            mixture = GaussianMixture(
                n_components=size, covariance_type="spherical", random_state=SEED,
                n_init=5, max_iter=300,
            ).fit(x)
            bic = float(mixture.bic(x)) if mixture.converged_ else None
            if bic is None:
                warnings.append(f"{size} 个分量的球形高斯混合模型未收敛，不报告其 BIC")
            score = None
            if size > 1:
                individual = silhouette_samples(x, km.labels_)
                score = float(individual.mean())
                improves = best is None or score > best["silhouette"] + 1e-12
                if size == k or (k is None and improves):
                    best = dict(k=size, silhouette=score, silhouettes=individual.tolist(),
                                labels=(km.labels_ + 1).tolist(),
                                **_describe(raw, km.labels_, columns, size))
            candidates.append(dict(k=size, sse=float(km.inertia_), silhouette=score, bic=bic))
        components = _components(x)
    return dict(
        n=n, excluded=len(df) - n, columns=columns,
        row_numbers=(np.flatnonzero(valid) + 1).tolist(),
        candidates=candidates, bic_model="球形高斯混合模型（独立拟合）",
        seed=SEED, n_init=RESTARTS, warnings=warnings, **best, **components,
    )
