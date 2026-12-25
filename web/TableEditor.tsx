import { useRef, useState } from "react";
import { SlidersHorizontal } from "lucide-react";

const base = {
  font: "宋体",
  size: 10.5,
  heading: 11,
  vertical: 4,
  horizontal: 6,
  line: 1,
  digits: -1,
  percent: -1,
  grouping: false,
  bold: true,
  firstBold: false,
  headerAlign: "center",
  align: "right",
  first: "left",
  border: "three",
  ink: "#17202a",
  headInk: "#111111",
  head: "#ffffff",
  paper: "#ffffff",
  stripe: "#ffffff",
  rule: "#161616",
};
export type Format = typeof base;
const builtins: Record<string, Format> = {
  学术三线: base,
  青绿竞赛: {
    ...base,
    head: "#b7db9c",
    headInk: "#14341f",
    align: "center",
    rule: "#163e2b",
  },
  深蓝商务: {
    ...base,
    font: "微软雅黑",
    head: "#173659",
    headInk: "#ffffff",
    stripe: "#edf4fa",
    border: "none",
    vertical: 6,
  },
  精简网格: {
    ...base,
    head: "#eff2f5",
    rule: "#abb5bf",
    border: "grid",
    size: 9,
    heading: 10,
    vertical: 2,
    horizontal: 3,
    line: 0.5,
  },
  暖灰横线: {
    ...base,
    head: "#f3ece3",
    rule: "#bfb1a1",
    border: "rows",
    firstBold: true,
    line: 0.5,
  },
};
const key = "survey.tables.v1";
type Library = { active: string; style: Format; saved: Record<string, Format> };
export function useTables() {
  const [lib, set] = useState<Library>(
    () =>
      JSON.parse(localStorage.getItem(key) || "null") || {
        active: "学术三线",
        style: base,
        saved: {},
      },
  );
  const update = (patch: Partial<Library>) => {
    const next = { ...lib, ...patch };
    localStorage.setItem(key, JSON.stringify(next));
    set(next);
  };
  return {
    lib,
    update,
    query: "?style=" + encodeURIComponent(JSON.stringify(lib.style)),
  };
}
const colors = {
  head: "表头底色",
  headInk: "表头文字",
  ink: "正文文字",
  paper: "正文底色",
  stripe: "偶数行底色",
  rule: "边线颜色",
};
const measures = {
  heading: ["表头字号", 7, 28, 0.5],
  size: ["正文字号", 7, 24, 0.5],
  vertical: ["上下边距", 0, 18, 0.5],
  horizontal: ["左右边距", 0, 20, 0.5],
  line: ["线宽", 0.25, 4, 0.25],
} as const;
const aligns = { left: "左对齐", center: "居中", right: "右对齐" };
function Measure({ value, onChange, spec }) {
  const [label, min, max, step] = spec;
  const [draft, set] = useState<string | null>(null);
  return (
    <label>
      {label} (pt)
      <input
        type="number"
        min={min}
        max={max}
        step={step}
        value={draft ?? value}
        onChange={(e) => {
          const t = e.target;
          set(t.value);
          if (t.value && t.validity.valid) onChange(t.valueAsNumber);
        }}
        onBlur={() => set(null)}
      />
    </label>
  );
}
export function TableEditor({
  tables,
}: {
  tables: ReturnType<typeof useTables>;
}) {
  const {
    lib: { style: s, active, saved },
    update,
  } = tables;
  const presets = { ...builtins, ...saved };
  const custom = Object.hasOwn(saved, active);
  const change = (k: string, v: unknown) => update({ style: { ...s, [k]: v } });
  function save(rename = false) {
    const name = prompt("预设名称", rename ? active : "")?.trim();
    if (!name || (name === active && rename)) return;
    if (Object.hasOwn(presets, name)) {
      alert("预设名称已存在");
      return;
    }
    const next = { ...saved, [name]: rename ? saved[active] : s };
    if (rename) delete next[active];
    update({ active: name, saved: next });
  }
  function select(k: string, label: string, options: Record<string, string>) {
    return (
      <label>
        {label}
        <select
          aria-label={label}
          value={s[k]}
          onChange={(e) =>
            change(
              k,
              typeof s[k] === "number"
                ? Number(e.target.value)
                : e.target.value,
            )
          }
        >
          {Object.entries(options).map(([v, t]) => (
            <option key={v} value={v}>
              {t}
            </option>
          ))}
        </select>
      </label>
    );
  }
  const precision = (max: number) =>
    Object.fromEntries([
      ["-1", "原值"],
      ...Array.from({ length: max + 1 }, (_, i) => [i, i + " 位"]),
    ]);
  return (
    <article className="editor">
      <header>
        <SlidersHorizontal />
        <strong>表格样式</strong>
        <select
          aria-label="表格预设"
          value={active}
          onChange={(e) =>
            update({ active: e.target.value, style: presets[e.target.value] })
          }
        >
          {Object.keys(presets).map((n) => (
            <option key={n}>{n}</option>
          ))}
        </select>
        <button onClick={() => update({ style: presets[active] })}>重置</button>
        <button onClick={() => save()}>另存预设</button>
        {custom && (
          <>
            <button
              disabled={JSON.stringify(s) === JSON.stringify(saved[active])}
              onClick={() => update({ saved: { ...saved, [active]: s } })}
            >
              更新预设
            </button>
            <button onClick={() => save(true)}>重命名预设</button>
            <button
              onClick={() => {
                if (confirm("删除预设「" + active + "」？")) {
                  const next = { ...saved };
                  delete next[active];
                  update({ active: "学术三线", style: base, saved: next });
                }
              }}
            >
              删除预设
            </button>
          </>
        )}
      </header>
      <details>
        <summary>自定义表格</summary>
        <div className="tableOptions">
          {select(
            "font",
            "字体",
            Object.fromEntries(
              [
                "宋体",
                "黑体",
                "微软雅黑",
                "楷体",
                "Arial",
                "Times New Roman",
              ].map((x) => [x, x]),
            ),
          )}
          {Object.entries(measures).map(([k, spec]) => (
            <Measure
              key={k + active}
              spec={spec}
              value={s[k]}
              onChange={(v) => change(k, v)}
            />
          ))}
          {select("border", "边框", {
            three: "三线表",
            grid: "网格",
            rows: "横线",
            none: "无边框",
          })}
          {select("headerAlign", "表头", aligns)}
          {select("first", "首列", aligns)}
          {select("align", "其余列", aligns)}
          {select("digits", "小数位", precision(8))}
          {select("percent", "百分比小数位", precision(6))}
          {Object.entries(colors).map(([k, label]) => (
            <label key={k}>
              {label}
              <input
                type="color"
                value={s[k]}
                onChange={(e) => change(k, e.target.value)}
              />
            </label>
          ))}
          {Object.entries({
            bold: "表头加粗",
            firstBold: "首列加粗",
            grouping: "千分位",
          }).map(([k, label]) => (
            <label key={k}>
              {label}
              <input
                type="checkbox"
                checked={s[k]}
                onChange={(e) => change(k, e.target.checked)}
              />
            </label>
          ))}
        </div>
      </details>
    </article>
  );
}

export function OutputTable({
  s,
  cols,
  data,
}: {
  s: Format;
  cols: string[];
  data: any[][];
}) {
  const format = (digits: number) =>
    new Intl.NumberFormat("en-US", {
      useGrouping: s.grouping,
      minimumFractionDigits: Math.max(0, digits),
      maximumFractionDigits: digits < 0 ? 20 : digits,
    });
  const decimal = format(s.digits),
    pct = format(s.percent),
    integer = format(0);
  function display(v) {
    if (typeof v === "string" && s.percent >= 0 && /^-?\d+(\.\d+)?%$/.test(v))
      return pct.format(Number(v.slice(0, -1))) + "%";
    if (typeof v !== "number") return v;
    if (Number.isInteger(v)) return integer.format(v);
    return s.digits < 0
      ? s.grouping && !String(v).includes("e")
        ? decimal.format(v)
        : String(v)
      : decimal.format(v);
  }
  const ref = useRef<HTMLTableElement>(null);
  const [status, setStatus] = useState("复制表格");
  async function copy() {
    const table = ref.current;
    try {
      await navigator.clipboard.write([
        new ClipboardItem({
          "text/html": new Blob([table.outerHTML], { type: "text/html" }),
          "text/plain": new Blob([table.innerText], { type: "text/plain" }),
        }),
      ]);
      setStatus("已复制");
    } catch {
      setStatus("复制失败");
    }
    setTimeout(() => setStatus("复制表格"), 1800);
  }
  const rule = s.line + "pt solid " + s.rule;
  return (
    <>
      <div className="scroll">
        <table
          ref={ref}
          className="output"
          style={{
            fontFamily: s.font + ", serif",
            fontSize: s.size + "pt",
            lineHeight: 1.25,
            borderCollapse: "collapse",
          }}
        >
          <tbody>
            {[cols, ...data].map((row, i) => {
              const Cell = i ? "td" : "th";
              return (
                <tr key={i}>
                  {row.map((v, j) => (
                    <Cell
                      key={j}
                      style={{
                        background: !i ? s.head : i % 2 ? s.paper : s.stripe,
                        color: i ? s.ink : s.headInk,
                        fontWeight: (i ? s.firstBold && j === 0 : s.bold)
                          ? 700
                          : 400,
                        fontSize: (i ? s.size : s.heading) + "pt",
                        padding: s.vertical + "pt " + s.horizontal + "pt",
                        textAlign: (!i
                          ? s.headerAlign
                          : j
                            ? s.align
                            : s.first) as any,
                        borderLeft: s.border === "grid" ? rule : "none",
                        borderRight: s.border === "grid" ? rule : "none",
                        borderTop:
                          s.border === "grid" || (!i && s.border !== "none")
                            ? rule
                            : "none",
                        borderBottom:
                          s.border === "grid" ||
                          s.border === "rows" ||
                          (s.border === "three" && (!i || i === data.length))
                            ? rule
                            : "none",
                      }}
                    >
                      {i ? display(v) : v}
                    </Cell>
                  ))}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <button onClick={copy}>{status}</button>
    </>
  );
}
