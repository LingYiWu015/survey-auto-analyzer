import { OutputTable } from "./TableEditor";
import React, { useState } from "react";
import { Download, Plus, Trash2 } from "lucide-react";

type Dimension = { name: string; columns: string[] };
type Plan = { dimensions: Dimension[]; k: number | null; source_note: string };
export function ClusterSetup({
  columns,
  submit,
}: {
  columns: string[];
  submit: (plan: Plan) => void;
}) {
  const [dims, setDims] = useState<Dimension[]>([]);
  const [k, K] = useState("");
  const [note, N] = useState("上传数据，来源未核验");
  const [message, setMessage] = useState("");
  const change = (index: number, d: Dimension) =>
    setDims(dims.map((v, i) => (i === index ? d : v)));
  const used = new Set(dims.flatMap((d) => d.columns));
  async function restore(file: File) {
    try {
      const plan: Plan = JSON.parse(await file.text()).plan;
      if (
        !plan.dimensions.every((d) =>
          d.columns.every((c) => columns.includes(c)),
        )
      )
        throw Error();
      setDims(plan.dimensions);
      K(String(plan.k ?? ""));
      setMessage("已恢复题项设置，请核对本批数据来源。");
    } catch {
      setMessage(
        "请选择资料包中的结果与配置.json，并确认题目名称与本项目一致。",
      );
    }
  }
  return (
    <article>
      <header>
        <h3>K-means 聚类专题</h3>
        <label className="primary">
          复用配置
          <input
            type="file"
            hidden
            accept=".json"
            onChange={(e) => e.target.files[0] && restore(e.target.files[0])}
          />
        </label>
      </header>
      {message && <p role="status">{message}</p>}
      <details>
        <summary>选择题项与维度 · 已选 {used.size} 题</summary>
        <header>
          <button
            onClick={() =>
              setDims(
                columns.slice(0, 4).map((c) => ({ name: c, columns: [c] })),
              )
            }
          >
            试用前四个数值题
          </button>
          <button
            onClick={() =>
              setDims([
                ...dims,
                { name: "维度" + (dims.length + 1), columns: [] },
              ])
            }
          >
            <Plus />
            新增维度
          </button>
        </header>
        {dims.map((d, i) => (
          <div className="dimension" key={i}>
            <header>
              <input
                aria-label="维度名称"
                value={d.name}
                onChange={(e) => change(i, { ...d, name: e.target.value })}
              />
              <button
                title="移除维度"
                onClick={() => setDims(dims.filter((_, j) => j !== i))}
              >
                <Trash2 />
              </button>
            </header>
            <select
              aria-label="添加题项"
              value=""
              onChange={(e) =>
                change(i, { ...d, columns: [...d.columns, e.target.value] })
              }
            >
              <option value="" disabled>
                添加题项
              </option>
              {columns
                .filter((c) => !used.has(c))
                .map((c) => (
                  <option key={c}>{c}</option>
                ))}
            </select>
            {d.columns.map((c) => (
              <button
                key={c}
                onClick={() =>
                  change(i, { ...d, columns: d.columns.filter((v) => v !== c) })
                }
              >
                {c} ×
              </button>
            ))}
          </div>
        ))}
      </details>
      <header>
        <select
          aria-label="类别数"
          value={k}
          onChange={(e) => K(e.target.value)}
        >
          <option value="">按轮廓系数选 K</option>
          {[2, 3, 4, 5, 6, 7, 8].map((n) => (
            <option key={n} value={n}>
              K = {n}
            </option>
          ))}
        </select>
        <select
          aria-label="数据来源"
          value={note}
          onChange={(e) => N(e.target.value)}
        >
          {[
            "上传数据，来源未核验",
            "模拟数据，仅供流程验证",
            "混合数据，含模拟记录，仅供讨论",
            "预调研记录",
            "正式调查记录",
          ].map((v) => (
            <option key={v}>{v}</option>
          ))}
        </select>
        <button
          className="primary"
          disabled={dims.length < 2 || dims.some((d) => !d.columns.length)}
          onClick={() =>
            submit({
              dimensions: dims,
              k: k ? Number(k) : null,
              source_note: note,
            })
          }
        >
          生成聚类图表
        </button>
      </header>
    </article>
  );
}

export function ClusterView({ run, tables }) {
  const c = run.cluster;
  const digits = tables.lib.style.digits < 0 ? 2 : tables.lib.style.digits;
  const meanFormat = new Intl.NumberFormat("en-US", {
    useGrouping: tables.lib.style.grouping,
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
  const base = "/api/runs/" + run.id;
  const [i, set] = useState(0);
  return (
    <article>
      <header>
        <h3>
          {c.k} 类 · 纳入 {c.n} 条 · 排除 {c.excluded} 条
        </h3>
        <a className="primary" href={base + "/bundle" + tables.query}>
          <Download />
          下载完整资料包
        </a>
      </header>
      <p>
        {c.plan.source_note}　平均轮廓系数 {c.silhouette.toFixed(3)}
      </p>
      <details open>
        <summary>各组的指标均值</summary>
        <OutputTable
          s={tables.lib.style}
          cols={["维度", ...c.centers.map((_, i) => "第" + (i + 1) + "类")]}
          data={c.columns.map((name, j) => [
            name,
            ...c.centers.map((row) => meanFormat.format(row[j])),
          ])}
        />
      </details>
      <div className="plotmenu">
        {run.figures.map((title, j) => (
          <button key={j} aria-pressed={i === j} onClick={() => set(j)}>
            {title}
          </button>
        ))}
      </div>
      <img
        className="clusterplot"
        alt={run.figures[i]}
        src={base + "/figures/" + i}
      />
      <a download={run.figures[i] + ".png"} href={base + "/figures/" + i}>
        <Download />
        下载当前图
      </a>
      <details>
        <summary>题项与计分设置</summary>
        {c.plan.dimensions.map((d) => (
          <p key={d.name}>
            <b>{d.name}</b>　{d.columns.join(" · ")}
          </p>
        ))}
      </details>
    </article>
  );
}
