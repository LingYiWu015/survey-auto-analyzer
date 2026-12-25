import {
  Appearance,
  Directory,
  Parameters,
  remember,
  Method,
  Fields,
} from "./Directory";
import { ClusterSetup, ClusterView } from "./Cluster";
import React, { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  ChartNoAxesCombined,
  LayoutDashboard,
  Table2,
  FlaskConical,
  Files,
  Plus,
  Download,
  Pencil,
  Trash2,
  ArrowRight,
} from "lucide-react";
import "./style.css";

type Item = { id: number; name: string };
type Cell = number | string | null;
type Project = Item & {
  columns: string[];
  data: Cell[][];
  duplicates: number;
  questions: { name: string; type: string; missing: number }[];
  numeric: string[];
  methods: { id: string; name: string; description: string }[];
  runs: Item[];
};
const types = {
  single_choice: "单选",
  multi_choice: "多选",
  likert_scale: "量表",
  continuous: "数值",
  text: "文本",
  nps: "NPS",
  demographic: "人口统计",
  unknown: "未知",
};
const pages = ["数据概览", "答卷明细", "模型分析", "历史报告"];
async function api(path: string, method = "GET", body?: any) {
  const form = body instanceof FormData;
  const r = await fetch("/api/" + path, {
    method,
    headers: form ? {} : { "Content-Type": "application/json" },
    body: form ? body : JSON.stringify(body),
  });
  if (!r.ok)
    throw Error(
      (await r.json().catch(() => null))?.detail ||
        "请求失败，请检查数据和服务",
    );
  return r.json();
}
function csv(rows: Cell[][], name: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([
      "\ufeff" +
        rows
          .map((row) =>
            row
              .map((v) => '"' + String(v ?? "").replaceAll('"', '""') + '"')
              .join(","),
          )
          .join("\r\n"),
    ]),
  );
  a.download = name + ".csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
function Results({ run }) {
  return (
    <>
      {run.results.map((r) => (
        <article key={r.method_id}>
          <h3>{r.method_name}</h3>
          {r.error_message && <p role="alert">{r.error_message}</p>}
          {r.interpretation && !r.tables.length && (
            <p role="status">{r.interpretation}</p>
          )}
          {r.interpretation && r.tables.length > 0 && (
            <details>
              <summary>分析结果</summary>
              <p>{r.interpretation}</p>
            </details>
          )}
          {r.warnings.map((w, i) => (
            <p key={i}>{w}</p>
          ))}
          {r.tables.map((t, i) => {
            const rows = Array.isArray(t.data)
              ? t.data.map((v) => (typeof v === "object" ? v : { 值: v }))
              : Object.entries(t.data).map(([指标, 值]) => ({ 指标, 值 }));
            const cols = Array.from(
              new Set<string>(rows.flatMap((v) => Object.keys(v))),
            );
            const data = rows.map((v) =>
              cols.map((c) =>
                typeof v[c] === "object" ? JSON.stringify(v[c]) : v[c],
              ),
            );
            return (
              <details key={i} open={i === 0}>
                <summary>{t.title}</summary>
                <div className="scroll">
                  <table>
                    <thead>
                      <tr>
                        {cols.map((c) => (
                          <th key={c}>{c}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {data.map((row, j) => (
                        <tr key={j}>
                          {row.map((v, k) => (
                            <td key={k}>{v}</td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <button onClick={() => csv([cols, ...data], t.title)}>
                  导出 CSV
                </button>
              </details>
            );
          })}
        </article>
      ))}
    </>
  );
}
function App() {
  const [all, A] = useState<Method[]>([]),
    [home, H] = useState(true),
    [fields, U] = useState<Fields>({}),
    [pending, J] = useState("");
  const [list, L] = useState<Item[]>([]),
    [p, P] = useState<Project>(),
    [page, G] = useState(0),
    [q, Q] = useState(0),
    [run, R] = useState<any>(),
    [methods, M] = useState(["descriptive"]),
    [target, T] = useState(""),
    [busy, B] = useState(false),
    [error, E] = useState(""),
    [dirty, D] = useState(false),
    [filter, F] = useState(""),
    [limit, limitTo] = useState(10),
    [offset, O] = useState(0);
  async function task(fn) {
    B(true);
    E("");
    try {
      await fn();
    } catch (e) {
      E(String(e));
    } finally {
      B(false);
    }
  }
  async function load(id?: number, tab = 0, rid?: number) {
    const items = await api("projects");
    L(items);
    const key = id ?? items[0]?.id;
    const project = key ? await api("projects/" + key) : undefined;
    P(project);
    U({});
    H(!project);
    J("");
    window.scrollTo(0, 0);
    G(tab);
    D(false);
    Q(0);
    limitTo(10);
    O(0);
    F("");
    T("");
    M(["descriptive"]);
    const last = rid ?? project?.runs[0]?.id;
    R(last && tab === 3 ? await api("runs/" + last) : null);
  }
  useEffect(() => {
    task(async () => {
      A(await api("methods"));
      await load();
      H(true);
    });
  }, []);
  useEffect(() => {
    const warn = (e: BeforeUnloadEvent) => {
      if (dirty) e.preventDefault();
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);
  const leave = () => !dirty || confirm("放弃未保存的修改？");
  function create(file?: File) {
    if (!leave()) return;
    const body = new FormData();
    if (file) body.append("file", file);
    task(async () => {
      await load(await api("projects", "POST", body), pending ? 2 : 0);
      if (pending) M([pending]);
    });
  }
  function actions(item: Item, isRun = false) {
    const path = (isRun ? "runs/" : "projects/") + item.id;
    return (
      <>
        <button
          title="重命名"
          onClick={() => {
            if (!leave()) return;
            const name = prompt("名称", item.name);
            if (name?.trim())
              task(async () => {
                await api(path + "?name=" + encodeURIComponent(name), "PATCH");
                await load(p.id, page, isRun ? item.id : undefined);
              });
          }}
        >
          <Pencil />
        </button>
        <button
          title="删除"
          onClick={() => {
            if (confirm(isRun ? "删除这份报告？" : "删除项目及所有历史报告？"))
              task(async () => {
                await api(path, "DELETE");
                await load(isRun ? p.id : undefined, isRun ? 3 : 0);
              });
          }}
        >
          <Trash2 />
        </button>
      </>
    );
  }
  const save = () =>
    task(async () => {
      await api("projects/" + p.id, "PUT", {
        data: p.data,
        types: Object.fromEntries(p.questions.map((x) => [x.name, x.type])),
      });
      await load(p.id, page);
    });
  const question = p?.questions[q],
    index = p?.columns.indexOf(question?.name);
  const counts = new Map<string, number>();
  if (question)
    p.data.forEach((row) => {
      const v = row[index];
      if (v != null) counts.set(String(v), (counts.get(String(v)) || 0) + 1);
    });
  const ranked = [...counts].sort((a, b) => b[1] - a[1]);
  const matches = p?.data
    .map((row, i) => ({ row, i }))
    .filter(({ row }) => row.join(" ").includes(filter));
  function change(rows: Cell[][]) {
    P({ ...p, data: rows });
    D(true);
  }
  return (
    <>
      <aside>
        <h2>
          <ChartNoAxesCombined /> 问卷研究室
        </h2>
        <button
          className={home ? "active" : ""}
          onClick={() => {
            if (leave()) {
              H(true);
              J("");
              window.scrollTo(0, 0);
            }
          }}
        >
          <LayoutDashboard />
          功能导览
        </button>
        <Appearance />
        <label className="primary">
          <Plus />
          导入问卷
          <input
            hidden
            type="file"
            accept=".csv,.xlsx,.xls"
            onChange={(e) => {
              if (e.target.files[0]) create(e.target.files[0]);
              e.target.value = "";
            }}
          />
        </label>
        <h3 className="lib">项目库 · {list.length}</h3>
        {list.map((x) => (
          <button
            key={x.id}
            className={!home && x.id === p?.id ? "active" : ""}
            onClick={() => leave() && task(() => load(x.id))}
          >
            {x.name}
          </button>
        ))}
      </aside>
      <main>
        {error && <p role="alert">{error}</p>}
        {home || !p ? (
          <>
            <header>
              <h1>功能导览</h1>
              {p && (
                <select
                  aria-label="当前项目"
                  value={p.id}
                  onChange={(e) => {
                    const key = +e.target.value;
                    task(async () => {
                      await load(key);
                      H(true);
                    });
                  }}
                >
                  {list.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name}
                    </option>
                  ))}
                </select>
              )}
              <button onClick={() => create()}>
                打开示例项目 <ArrowRight />
              </button>
            </header>
            {p && (
              <div className="quick">
                {[LayoutDashboard, Table2, FlaskConical, Files].map(
                  (Icon, i) => (
                    <button key={i} onClick={() => task(() => load(p.id, i))}>
                      <Icon />
                      {pages[i]}
                    </button>
                  ),
                )}
              </div>
            )}
            {pending && (
              <article className="pending">
                <h3>{all.find((m) => m.id === pending)?.name}</h3>
                <label className="primary">
                  导入数据
                  <input
                    type="file"
                    hidden
                    accept=".csv,.xlsx,.xls"
                    onChange={(e) =>
                      e.target.files[0] && create(e.target.files[0])
                    }
                  />
                </label>
                <button onClick={() => create()}>使用示例</button>
                <button onClick={() => J("")}>取消</button>
              </article>
            )}
            <Directory
              all={all}
              onPick={(key) => {
                if (!p) {
                  J(key);
                  window.scrollTo(0, 0);
                  return;
                }
                task(async () => {
                  await load(p.id, 2);
                  M([key]);
                });
              }}
            />
          </>
        ) : (
          <>
            <header>
              <h1>{p.name}</h1>
              {actions(p)}
            </header>
            <nav>
              {[LayoutDashboard, Table2, FlaskConical, Files].map((Icon, i) => (
                <button
                  key={i}
                  className={page === i ? "on" : ""}
                  onClick={() => {
                    if (i === page) return;
                    if (leave()) task(() => load(p.id, i));
                  }}
                >
                  <Icon />
                  {pages[i]}
                </button>
              ))}
            </nav>
            {dirty && (
              <header>
                <b>有未保存的修改</b>
                <button className="primary" onClick={save}>
                  保存修改
                </button>
              </header>
            )}
            {page === 0 && (
              <>
                <section>
                  {[
                    ["答卷总数", p.data.length],
                    ["调查题目", p.questions.length],
                    [
                      "题目缺失率",
                      (
                        (100 * p.questions.reduce((n, x) => n + x.missing, 0)) /
                        p.data.length /
                        p.questions.length
                      ).toFixed(1) + "%",
                    ],
                    ["答案完全重复行", p.duplicates],
                  ].map(([k, v]) => (
                    <article key={k}>
                      <div>{k}</div>
                      <strong>{v}</strong>
                    </article>
                  ))}
                </section>
                <div className="grid">
                  <article>
                    <h3>答案分布</h3>
                    <select value={q} onChange={(e) => Q(+e.target.value)}>
                      {p.questions.map((x, i) => (
                        <option key={i} value={i}>
                          {x.name}
                        </option>
                      ))}
                    </select>
                    {question && (
                      <>
                        <p>
                          有效 {p.data.length - question.missing}　缺失{" "}
                          {question.missing}　
                          {question.type === "multi_choice" ? "选项组合" : ""}
                          {counts.size > 10 && (
                            <select
                              aria-label="显示数量"
                              value={limit}
                              onChange={(e) => limitTo(+e.target.value)}
                            >
                              <option value={10}>前 10</option>
                              <option value={20}>前 20</option>
                              <option value={0}>全部</option>
                            </select>
                          )}
                        </p>
                        {ranked
                          .slice(0, limit || ranked.length)
                          .map(([name, n]) => {
                            const pct =
                              (
                                (100 * n) /
                                (p.data.length - question.missing)
                              ).toFixed(1) + "%";
                            return (
                              <div key={name} className="bar">
                                <header>
                                  <span>{name}</span>
                                  <b>
                                    {n} · {pct}
                                  </b>
                                </header>
                                <div>
                                  <i style={{ width: pct }} />
                                </div>
                              </div>
                            );
                          })}
                        <header>
                          题型
                          <select
                            value={question.type}
                            onChange={(e) => {
                              question.type = e.target.value;
                              P({ ...p });
                              D(true);
                            }}
                          >
                            {Object.entries(types).map(([k, v]) => (
                              <option key={k} value={k}>
                                {v}
                              </option>
                            ))}
                          </select>
                        </header>
                      </>
                    )}
                  </article>
                  <article>
                    <h3>缺失情况</h3>

                    {p.questions
                      .map((x, i) => ({ ...x, i }))
                      .sort((a, b) => b.missing - a.missing)
                      .slice(0, 7)
                      .map((x) => (
                        <button
                          className="line"
                          key={x.i}
                          onClick={() => Q(x.i)}
                        >
                          <span>{x.name}</span>
                          <b>{x.missing} 份</b>
                        </button>
                      ))}
                  </article>
                </div>
              </>
            )}
            {page === 1 && (
              <article>
                <header>
                  <input
                    placeholder="搜索答卷"
                    value={filter}
                    onChange={(e) => {
                      F(e.target.value);
                      O(0);
                    }}
                  />
                  <button
                    onClick={() => {
                      F("");
                      O(Math.floor(p.data.length / 20) * 20);
                      change([...p.data, p.columns.map(() => null)]);
                    }}
                  >
                    新增答卷
                  </button>
                  <button onClick={() => csv([p.columns, ...p.data], p.name)}>
                    导出全部
                  </button>
                </header>
                <div className="scroll">
                  <table>
                    <thead>
                      <tr>
                        <th>行号</th>
                        {p.columns.map((c) => (
                          <th key={c}>{c}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {matches.slice(offset, offset + 20).map(({ row, i }) => (
                        <tr key={i}>
                          <td>
                            <button
                              disabled={p.data.length === 1}
                              onClick={() => {
                                change(p.data.filter((_, j) => j !== i));
                                if (matches.length === offset + 1)
                                  O(Math.max(0, offset - 20));
                              }}
                            >
                              {i + 1}
                              <Trash2 />
                            </button>
                          </td>
                          {row.map((v, j) => (
                            <td key={j}>
                              <input
                                value={v ?? ""}
                                onChange={(e) => {
                                  const value = e.target.value;
                                  row[j] =
                                    value === ""
                                      ? null
                                      : typeof p.data.find(
                                            (r) => r[j] != null,
                                          )?.[j] === "number" &&
                                          String(Number(value)) === value
                                        ? Number(value)
                                        : value;
                                  change(p.data);
                                }}
                              />
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <header>
                  <button disabled={!offset} onClick={() => O(offset - 20)}>
                    上一页
                  </button>
                  {matches.length ? offset + 1 : 0}–
                  {Math.min(offset + 20, matches.length)} / {matches.length}
                  <button
                    disabled={offset + 20 >= matches.length}
                    onClick={() => O(offset + 20)}
                  >
                    下一页
                  </button>
                </header>
              </article>
            )}
            {page === 2 && (
              <>
                <div className="selection">
                  <b>已选 {methods.length} 项</b>
                  {methods.map((key) => (
                    <button
                      key={key}
                      onClick={() => M(methods.filter((x) => x !== key))}
                    >
                      {all.find((m) => m.id === key)?.name} ×
                    </button>
                  ))}
                  <button onClick={() => M([])}>清空</button>
                </div>
                <Parameters
                  items={all.filter((m) => methods.includes(m.id))}
                  fields={fields}
                  update={U}
                  numeric={p.numeric}
                  columns={p.questions.map((q) => q.name)}
                />
                {methods.includes("clustering") && (
                  <ClusterSetup
                    key={p.id}
                    columns={p.numeric}
                    submit={(plan) =>
                      task(async () => {
                        const id = await api(
                          "projects/" + p.id + "/cluster",
                          "POST",
                          plan,
                        );
                        remember(["clustering"]);
                        await load(p.id, 3, id);
                      })
                    }
                  />
                )}
                <header>
                  <h3>批量分析</h3>
                  <button
                    className="primary"
                    disabled={
                      !methods.length ||
                      all.some(
                        (m) =>
                          methods.includes(m.id) &&
                          m.args.length &&
                          (m.args[0] === "multi"
                            ? (fields[m.id]?.length || 0) < 2
                            : m.args.some((_, i) => !fields[m.id]?.[i])),
                      )
                    }
                    onClick={() =>
                      task(async () => {
                        const id = await api(
                          "projects/" + p.id + "/runs",
                          "POST",
                          {
                            methods,
                            fields: Object.fromEntries(
                              methods.map((k) => [k, fields[k] || []]),
                            ),
                            target:
                              (methods.includes("regression") && target) ||
                              null,
                          },
                        );
                        remember(methods);
                        await load(p.id, 3, id);
                      })
                    }
                  >
                    运行分析 <ArrowRight />
                  </button>
                </header>
                {methods.includes("regression") && (
                  <select value={target} onChange={(e) => T(e.target.value)}>
                    <option value="">自动选择回归因变量</option>
                    {p.numeric.map((c) => (
                      <option key={c}>{c}</option>
                    ))}
                  </select>
                )}
                <Directory
                  all={all}
                  selected={methods}
                  recommended={p.methods.map((m) => m.id)}
                  onPick={(key) =>
                    M(
                      methods.includes(key)
                        ? methods.filter((x) => x !== key)
                        : [...methods, key],
                    )
                  }
                />
              </>
            )}
            {page === 3 &&
              (run ? (
                <>
                  <header>
                    <select
                      value={run.id}
                      onChange={(e) =>
                        task(async () => R(await api("runs/" + e.target.value)))
                      }
                    >
                      {p.runs.map((x) => (
                        <option key={x.id} value={x.id}>
                          {x.name}
                        </option>
                      ))}
                    </select>
                    {actions(run, true)}
                    <a
                      className="primary"
                      href={"/api/runs/" + run.id + "/word"}
                    >
                      <Download />
                      Word
                    </a>
                  </header>
                  <p>
                    {run.date} · {run.count} 份答卷
                  </p>
                  {run.cluster ? (
                    <ClusterView key={run.id} run={run} />
                  ) : (
                    <Results run={run} />
                  )}
                </>
              ) : (
                <article>尚无报告，请先运行模型分析。</article>
              ))}
          </>
        )}
      </main>
      {busy && <div className="busy">正在处理…</div>}
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
