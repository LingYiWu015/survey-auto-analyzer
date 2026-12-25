"""Render the saved diagnostics, without refitting or changing group labels."""

from io import BytesIO
from threading import RLock

import numpy as np
from matplotlib import font_manager
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.text import Text

INK, TEAL, GRID = "#163852", "#007C79", "#DFE9EF"
PALETTE = ["#18789C", "#D27832", "#008870", "#9B557F",
           "#5866AB", "#9A7822", "#487073", "#AA4E3C"]
_LOCK = RLock()


def _font():
    fonts = {f.name for f in font_manager.fontManager.ttflist}
    for family in ("Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC",
                   "Source Han Sans SC", "WenQuanYi Zen Hei", "SimHei",
                   "DengXian", "SimSun", "Arial Unicode MS", "Noto Sans CJK JP"):
        if family in fonts:
            return family
    raise ValueError("绘制中文图表需要中文字体，请安装 Noto Sans CJK SC 后重启服务")


def _name(i, name):
    text = " ".join(str(name).split())
    return f"{i:02}  " + (text if len(text) <= 15 else text[:14] + "…")


def _figure(title, height=4.45, panels=1):
    fig = Figure(figsize=(9, height), dpi=225, layout="constrained")
    FigureCanvasAgg(fig)
    fig.suptitle(title, fontsize=15, color=INK, weight="bold")
    axes = fig.subplots(1, panels, squeeze=False)[0]
    for ax in axes:
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, pad=7, labelsize=11, colors=INK)
        ax.set_axisbelow(True)
        ax.grid(axis="y", color=GRID, linewidth=.8)
    return fig, axes if panels > 1 else axes[0]


def _curve(ax, x, values, title, chosen=None, xlabel="类别数 K"):
    x, values = np.asarray(x), np.asarray(values, dtype=float)
    keep = np.isfinite(values)
    if not keep.any():
        ax.text(.5, .5, "无可用估计值", transform=ax.transAxes, ha="center")
        return
    ax.plot(x, values, "o-", color=TEAL, lw=2)
    ax.set_title(title, color=INK, fontsize=12)
    ax.set_xlabel(xlabel)
    ax.set_xticks(x if len(x) <= 16 else x[::int(np.ceil(len(x) / 16))])
    ax.margins(x=.10, y=.26)
    if chosen is not None and chosen in x[keep]:
        v = values[x == chosen][0]
        ax.scatter(chosen, v, color=PALETTE[1], s=85, zorder=4)
        ax.annotate(f"K={chosen}   {v:.4f}", (chosen, v), xytext=(0, 12),
                    textcoords="offset points", ha="center", color=INK, weight="bold",
                    bbox=dict(boxstyle="round,pad=.22", fc="white", ec="none", alpha=.95))


def render(result):
    """Return report-ready PNGs in reading order, each drawn from the same run."""
    # Font caches and text layout in matplotlib are not thread-safe.
    with _LOCK:
        return _render(result)


def _render(r):
    font = _font()
    charts = {}
    groups = np.arange(1, r["k"] + 1)
    counts = np.asarray(r["counts"])
    labels = np.asarray(r["labels"])
    colors = [PALETTE[i % len(PALETTE)] for i in range(len(groups))]
    names = [_name(i, x) for i, x in enumerate(r["columns"], 1)]
    height = max(4.45, .4 * len(names) + 1.4)
    titles = [f"第 {i} 类" for i in groups]

    def save(fig):
        title = fig.texts[0].get_text()
        for text in fig.findobj(Text):
            text.set_fontfamily([font, "DejaVu Sans"])
            text.set_parse_math(False)
        buf = BytesIO()
        fig.savefig(buf, format="png", bbox_inches="tight", pad_inches=.14)
        charts[title] = buf.getvalue()
        fig.clear()

    def bars(title, ylabs, values, fills, format_value, xlabel, h=4.45):
        fig, ax = _figure(title, h)
        ax.grid(False)
        ax.grid(axis="x", color=GRID)
        ax.set_yticks(range(len(ylabs)), labels=ylabs)
        ax.invert_yaxis()
        ax.set_xlabel(xlabel)
        vmax = max((v for v in values if v is not None and np.isfinite(v)), default=0) or 1
        ax.set_xlim(0, vmax * 1.4)
        ax.set_ylim(len(ylabs) - .5, -.5)
        for i, (value, color) in enumerate(zip(values, fills)):
            valid = value is not None and np.isfinite(value)
            width = value if valid else 0
            ax.barh(i, width, color=color, height=.55)
            ax.text(width + .018 * vmax, i, format_value(i, value) if valid else "未定义",
                    va="center", fontsize=11, color=INK)
        save(fig)

    dims = r.get("plan", {}).get("dimensions")
    if dims:
        bars("聚类维度与题项数", [_name(i, d["name"]) for i, d in enumerate(dims, 1)],
             [len(d["columns"]) for d in dims], [TEAL] * len(dims),
             lambda i, x: f"{x} 项", "题项数量", max(height, .4 * len(dims) + 1.4))

    candidates = r["candidates"]
    ks = [c["k"] for c in candidates]
    fig, axes = _figure("类别数与聚类质量", panels=2)
    _curve(axes[0], ks, [c["sse"] for c in candidates], "组内误差平方和 SSE", r["k"])
    _curve(axes[1], ks, [c["silhouette"] for c in candidates], "平均轮廓系数", r["k"])
    save(fig)

    fig, ax = _figure("高斯混合模型的BIC")
    bic = [c["bic"] for c in candidates]
    best = min((c for c in candidates if c["bic"] is not None and np.isfinite(c["bic"])),
               key=lambda c: c["bic"], default={})
    _curve(ax, ks, bic, "球形协方差假设下，BIC 越低越优", best.get("k"), "混合成分数 K")
    save(fig)

    fig, ax = _figure("个体轮廓系数")
    ax.grid(False)
    gap = max(1, len(labels) * .015)
    y, ticks = 0, []
    for g, color in zip(groups, colors):
        values = np.sort(np.asarray(r["silhouettes"])[labels == g])
        ticks.append(y + len(values) / 2)
        ax.stairs(values, np.arange(len(values) + 1) + y, orientation="horizontal",
                  fill=True, color=color)
        y += len(values) + gap
    ax.set_yticks(ticks, labels=titles)
    ax.set(xlim=(-1, 1), ylim=(y, -gap), xlabel="轮廓系数（每组高度与记录数成比例）")
    ax.axvline(0, color=INK, lw=.9)
    ax.axvline(r["silhouette"], color=INK, ls="--", label=f"均值 {r['silhouette']:.3f}")
    ax.legend(loc="upper left", frameon=False)
    save(fig)

    bars("各类样本占比", titles, counts / counts.sum() * 100, colors,
         lambda i, v: f"{v:.1f}%   ({counts[i]})", "组内记录数占全部分组记录的百分比（%）")

    fig, ax = _figure("聚类中心", height)
    centers = np.asarray(r["centers"]).T
    ax.grid(False)
    image = ax.imshow(centers, cmap="GnBu", aspect="auto")
    ax.set_xticks(range(len(groups)), labels=titles)
    ax.set_yticks(range(len(names)), labels=names)
    for (i, j), v in np.ndenumerate(centers):
        ax.text(j, i, f"{v:.2f}", ha="center", va="center",
                color="white" if image.norm(v) > .67 else INK, fontsize=11)
    ax.set_xlabel("各组原始量表均分")
    save(fig)

    bars("各维度的F值", names, [a["F"] for a in r["anova"]], [TEAL] * len(names),
         lambda i, v: f"{v:.2f}", "组间均方与组内均方之比（描述性比较）", height)

    fig, ax = _figure("主成分碎石图")
    pcs = r["pca"]
    _curve(ax, list(range(1, len(pcs) + 1)), [c["eigenvalue"] for c in pcs],
           "相关矩阵的特征值", xlabel="主成分序号")
    ax.axhline(1, ls="--", color=PALETTE[1], lw=1)
    save(fig)

    fig, ax = _figure("主成分投影", 5)
    xy = np.asarray(r["projection"])[:, :2]
    for g, title, color in zip(groups, titles, colors):
        points = xy[labels == g]
        ax.scatter(*points.T, color=color, s=20, alpha=.58, linewidths=0, label=title)
        ax.scatter(*points.mean(axis=0), marker="X", color=color, s=120, zorder=5,
                   edgecolors=INK, linewidths=.9)
    ax.grid(True, color=GRID)
    ax.set_xlabel(f"第一主成分（{pcs[0]['variance']:.2f}%）")
    ax.set_ylabel(f"第二主成分（{pcs[1]['variance']:.2f}%）")
    ax.legend(loc="center left", bbox_to_anchor=(1, .5), frameon=False, title="叉号为组中心")
    save(fig)
    return charts
