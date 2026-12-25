import React, { useState } from "react";
import {
  Star,
  Search,
  ChartColumn,
  ScanLine,
  GitCompare,
  Network,
  ScatterChart,
  Medal,
  TextSearch,
  Check,
  Palette,
} from "lucide-react";
export type Method = {
  id: string;
  name: string;
  category: string;
  args: string[];
};
export type Fields = Record<string, string[]>;
const icons = [
  ChartColumn,
  ScanLine,
  GitCompare,
  Network,
  ScatterChart,
  Medal,
  TextSearch,
];
const aliases: Record<string, string> = {
  reliability: "alpha kmo bartlett",
  clustering: "kmeans k-means",
  ttest_anova: "anova tukey",
  factor_analysis: "efa varimax",
  regression: "ols lasso",
  chi_square: "chi2",
  correspondence: "ca mca",
  sentiment: "snownlp",
  runs_test: "runs",
  frequency: "频率",
  interval: "区间估计",
};
function read(key: string): string[] {
  return JSON.parse(localStorage.getItem(key) || "[]");
}
export function remember(ids: string[]) {
  localStorage.setItem(
    "recent",
    JSON.stringify([...new Set([...ids, ...read("recent")])].slice(0, 8)),
  );
}
export function Appearance() {
  const [theme, T] = useState(localStorage.getItem("theme") || "海松");
  const [size, setSize] = useState(localStorage.getItem("textSize") || "15");
  const [radius, setRadius] = useState(
    localStorage.getItem("corners") || "theme",
  );
  const [dense, D] = useState(localStorage.getItem("density") === "compact");
  React.useLayoutEffect(() => {
    const root = document.documentElement;
    root.style.setProperty("--size", size + "px");
    if (radius === "theme") root.style.removeProperty("--round");
    else root.style.setProperty("--round", radius + "px");
    localStorage.setItem("textSize", size);
    localStorage.setItem("corners", radius);
    document.documentElement.dataset.theme = theme;
    document.documentElement.dataset.density = dense ? "compact" : "normal";
    localStorage.setItem("theme", theme);
    localStorage.setItem("density", dense ? "compact" : "normal");
  }, [theme, dense, size, radius]);
  return (
    <details className="appearance">
      <summary>
        <Palette />
        外观
      </summary>
      <div>
        {["海松", "靛蓝", "陶土", "夜航"].map((name, i) => (
          <button
            key={name}
            aria-pressed={theme === name}
            onClick={() => T(name)}
          >
            <i
              style={{
                background: ["#41c6b0", "#879aff", "#f39c6a", "#ccd1df"][i],
              }}
            />
            {name}
            {theme === name && <Check />}
          </button>
        ))}
      </div>
      <label>
        字号
        <select value={size} onChange={(e) => setSize(e.target.value)}>
          <option value="15">标准</option>
          <option value="17">大</option>
          <option value="19">特大</option>
        </select>
      </label>
      <label>
        圆角
        <select value={radius} onChange={(e) => setRadius(e.target.value)}>
          <option value="theme">跟随主题</option>
          <option value="0">直角</option>
          <option value="10">柔和</option>
          <option value="24">圆润</option>
        </select>
      </label>
      <label>
        <input
          type="checkbox"
          checked={dense}
          onChange={(e) => D(e.target.checked)}
        />
        紧凑布局
      </label>
    </details>
  );
}
export function Directory({
  all,
  selected,
  onPick,
  recommended,
}: {
  all: Method[];
  selected?: string[];
  onPick: (key: string) => void;
  recommended?: string[];
}) {
  const [term, S] = useState(""),
    [group, G] = useState("全部"),
    [favorites, F] = useState(() => read("favorites"));
  const groups = [...new Set(all.map((m) => m.category))];
  const filters = {
    收藏: favorites,
    最近使用: read("recent"),
    ...(selected ? { 已选: selected, 推荐: recommended } : {}),
  };
  const active = filters[group];
  const shown = all.filter(
    (m) =>
      (group === "全部" || m.category === group || active?.includes(m.id)) &&
      [m.name, m.id, m.category, aliases[m.id]]
        .join(" ")
        .toLowerCase()
        .includes(term.trim().toLowerCase()),
  );
  return (
    <div className="directory">
      <div className="tools">
        <label>
          <Search />
          <input
            placeholder="搜索分析方法"
            value={term}
            onChange={(e) => S(e.target.value)}
          />
        </label>
        {["全部", ...Object.keys(filters)].map((g) => (
          <button key={g} aria-pressed={group === g} onClick={() => G(g)}>
            {g}
          </button>
        ))}
      </div>
      <div className="categories">
        {groups.map((g) => (
          <button
            key={g}
            aria-pressed={group === g}
            onClick={() => G(group === g ? "全部" : g)}
          >
            {g}
          </button>
        ))}
      </div>
      {!shown.length && <article>暂无匹配方法</article>}
      <div className="catalog">
        {groups.map((g, i) => {
          const items = shown.filter((m) => m.category === g);
          if (!items.length) return null;
          const Icon = icons[i];
          return (
            <article key={g}>
              <h3>
                <Icon />
                {g}
                <span>{items.length}</span>
              </h3>
              {items.map((m) => (
                <div key={m.id} className="method">
                  <button
                    aria-pressed={selected?.includes(m.id)}
                    onClick={() => onPick(m.id)}
                  >
                    {selected && <i>{selected.includes(m.id) && <Check />}</i>}
                    {m.name}
                  </button>
                  <button
                    aria-label={"收藏 " + m.name}
                    aria-pressed={favorites.includes(m.id)}
                    onClick={() => {
                      const ids = favorites.includes(m.id)
                        ? favorites.filter((x) => x !== m.id)
                        : [...favorites, m.id];
                      F(ids);
                      localStorage.setItem("favorites", JSON.stringify(ids));
                    }}
                  >
                    <Star />
                  </button>
                </div>
              ))}
            </article>
          );
        })}
      </div>
    </div>
  );
}
export function Parameters({
  items,
  fields,
  update,
  numeric,
  columns,
}: {
  items: Method[];
  fields: Fields;
  update: (f: Fields) => void;
  numeric: string[];
  columns: string[];
}) {
  return (
    <>
      {items
        .filter((m) => m.args.length)
        .map((m) => (
          <article className="params" key={m.id}>
            <h3>{m.name}</h3>
            {m.args.map((kind, i) => {
              const options = ["num", "multi"].includes(kind)
                ? numeric
                : columns;
              const value = fields[m.id] || [];
              if (kind === "multi")
                return (
                  <div className="choices" key={i}>
                    {options.map((c) => (
                      <label key={c}>
                        <input
                          type="checkbox"
                          checked={value.includes(c)}
                          onChange={(e) =>
                            update({
                              ...fields,
                              [m.id]: e.target.checked
                                ? [...value, c]
                                : value.filter((x) => x !== c),
                            })
                          }
                        />
                        {c}
                      </label>
                    ))}
                  </div>
                );
              const label = kind === "group" ? "分组变量" : "分析变量";
              return (
                <select
                  key={i}
                  aria-label={m.name + label + (i + 1)}
                  value={value[i] || ""}
                  onChange={(e) => {
                    const vals = [...value];
                    vals[i] = e.target.value;
                    update({ ...fields, [m.id]: vals });
                  }}
                >
                  <option value="">
                    {label} {i + 1}
                  </option>
                  {options.map((c) => (
                    <option
                      disabled={value.includes(c) && value[i] !== c}
                      key={c}
                    >
                      {c}
                    </option>
                  ))}
                </select>
              );
            })}
          </article>
        ))}
    </>
  );
}
