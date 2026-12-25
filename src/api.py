"""Local single-user workspace. Run from the repository root."""
import io
import json
import os
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime
from pathlib import Path
from typing import Annotated
from tempfile import TemporaryDirectory

import pandas as pd
from docx import Document
from fastapi import Depends, FastAPI, HTTPException, Response, UploadFile
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError

from .table_style import TableStyle, populate
from .cluster_bundle import ClusterPlan, compute, package
from .engine.rule_engine import get_analysis_plan
from .executor.runner import AnalysisRunner
from .tools_catalog import catalog, registry
from .parser.survey_parser import parse_survey, survey_from_frame
from .utils.data_utils import get_numeric_columns

ROOT = Path(__file__).resolve().parents[1]
DB = Path(os.getenv("SURVEY_DB", Path.home() / ".survey-workspace.sqlite3"))
app = FastAPI()


@contextmanager
def database():
    with closing(sqlite3.connect(DB)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("CREATE TABLE IF NOT EXISTS projects(id INTEGER PRIMARY KEY, name TEXT, data TEXT, platform TEXT, types TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS runs(id INTEGER PRIMARY KEY, project INTEGER REFERENCES projects ON DELETE CASCADE, name TEXT, data TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS figures(run INTEGER REFERENCES runs ON DELETE CASCADE, pos INTEGER, title TEXT, png BLOB, PRIMARY KEY(run,pos))")
        yield db


def read(table, key):
    with database() as db:
        row = db.execute(f"SELECT * FROM {table} WHERE id=?", (key,)).fetchone()
    if not row:
        raise HTTPException(404, "记录不存在")
    return row


def load(key):
    row = read("projects", key)
    data = json.loads(row["data"])
    df = pd.DataFrame(data["data"], columns=data["columns"])
    return survey_from_frame(df, row["platform"], row["name"], json.loads(row["types"]))


@app.get("/api/methods")
def methods():
    return catalog()


@app.get("/api/projects")
def projects():
    with database() as db:
        return [dict(r) for r in db.execute("SELECT id,name FROM projects ORDER BY id DESC")]


@app.post("/api/projects")
def create(file: UploadFile | None = None):
    with TemporaryDirectory() as folder:
        path = ROOT / "tests/sample_data/sample_survey_data.csv"
        if file:
            path = Path(folder) / Path(file.filename).name
            path.write_bytes(file.file.read())
        try:
            survey = parse_survey(str(path))
        except Exception as exc:
            raise HTTPException(422, f"无法读取问卷，{exc}") from exc
        if not survey.n_questions or not survey.sample_size:
            raise HTTPException(422, "未找到题目或答卷")
        with database() as db:
            return db.execute("INSERT INTO projects(name,data,platform,types) VALUES(?,?,?,?)",
                              (path.stem if file else "消费体验调查 · 示例", survey.df.to_json(orient="split", date_format="iso", double_precision=15), survey.platform, "{}")).lastrowid


@app.get("/api/projects/{key}")
def detail(key: int):
    s = load(key)
    with database() as db:
        runs = [dict(r) for r in db.execute("SELECT id,name FROM runs WHERE project=? ORDER BY id DESC", (key,))]
    return dict(id=key, name=s.filepath, runs=runs, numeric=get_numeric_columns(s),
                questions=[dict(name=q.col_name, type=q.var_type, missing=q.n_missing) for q in s.questions],
                methods=[dict(id=m.method_id, name=m.name, description=m.description) for m in get_analysis_plan(s)],
                duplicates=int(s.df[[q.col_name for q in s.questions]].duplicated().sum()),
                **json.loads(s.df.to_json(orient="split", double_precision=15)))


@app.patch("/api/{table}/{key}")
def rename(table: str, key: int, name: str):
    if table not in ("projects", "runs") or not name.strip():
        raise HTTPException(422, "请填写名称")
    with database() as db:
        db.execute(f"UPDATE {table} SET name=? WHERE id=?", (name.strip(), key))


@app.delete("/api/{table}/{key}")
def remove(table: str, key: int):
    if table not in ("projects", "runs"):
        raise HTTPException(404)
    with database() as db:
        db.execute(f"DELETE FROM {table} WHERE id=?", (key,))


class Changes(BaseModel):
    data: list[list]
    types: dict[str, str]


@app.put("/api/projects/{key}")
def edit(key: int, changes: Changes):
    s = load(key)
    if not changes.data or any(len(row) != len(s.df.columns) for row in changes.data):
        raise HTTPException(422, "请保留完整的答卷列和至少一行数据")
    raw = json.dumps(dict(columns=list(s.df.columns), data=changes.data))
    with database() as db:
        db.execute("UPDATE projects SET data=?,types=? WHERE id=?", (raw, json.dumps(changes.types), key))


class Plan(BaseModel):
    methods: list[str]
    target: str | None = None
    fields: dict[str, list[str]] = Field(default_factory=dict)


@app.post("/api/projects/{key}/runs")
def execute(key: int, plan: Plan):
    s = load(key)
    available = registry()
    if not plan.methods or not set(plan.methods) <= available.keys():
        raise HTTPException(422, "请选择分析方法")
    report = AnalysisRunner(available).run(s, plan.methods, target=plan.target, fields=plan.fields)
    titles = {method["id"]: method["name"] for method in catalog()}
    for item in report.results:
        item.method_name = titles[item.method_id]
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    data = dict(project=s.filepath, count=s.sample_size, date=stamp, target=plan.target, fields=plan.fields,
                results=[r.to_dict() for r in report.results])
    with database() as db:
        return db.execute("INSERT INTO runs(project,name,data) VALUES(?,?,?)",
                          (key, stamp, pd.Series(data).to_json(force_ascii=False))).lastrowid


@app.post("/api/projects/{key}/cluster")
def cluster(key: int, plan: ClusterPlan):
    from .cluster_charts import render

    s = load(key)
    try:
        stats = compute(s.df, plan)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    charts = render(stats)
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    data = dict(project=s.filepath, count=s.sample_size, date=stamp,
                cluster=stats, figures=list(charts), results=[])
    with database() as db:
        rid = db.execute("INSERT INTO runs(project,name,data) VALUES(?,?,?)",
                         (key, "聚类 · " + stamp, json.dumps(data, allow_nan=False))).lastrowid
        db.executemany("INSERT INTO figures VALUES(?,?,?,?)",
                       [(rid, i, name, png) for i, (name, png) in enumerate(charts.items())])
    return rid


@app.get("/api/runs/{key}/figures/{pos}")
def figure(key: int, pos: int):
    with database() as db:
        item = db.execute("SELECT png FROM figures WHERE run=? AND pos=?", (key, pos)).fetchone()
    if not item:
        raise HTTPException(404)
    return Response(item[0], media_type="image/png", headers={"Cache-Control": "no-store"})


def table_options(style: str | None = None):
    if not style:
        return None
    try:
        return TableStyle.model_validate_json(style)
    except ValidationError as error:
        raise HTTPException(422, "表格样式参数无效") from error


def cluster_export(run, style=None):
    from .cluster_report import build

    with database() as db:
        charts = dict(db.execute("SELECT title,png FROM figures WHERE run=? ORDER BY pos", (run["id"],)))
    stats = run["cluster"]
    return charts, build(stats, charts, run["project"], stats["plan"]["source_note"], style)


@app.get("/api/runs/{key}/bundle")
def bundle(key: int, style: Annotated[TableStyle | None, Depends(table_options)] = None):
    run = result(key)
    if "cluster" not in run:
        raise HTTPException(404)
    return Response(package(run, *cluster_export(run, style)), media_type="application/zip",
                    headers={"Content-Disposition": f"attachment; filename=cluster-{key}.zip"})


@app.get("/api/runs/{key}")
def result(key: int):
    row = read("runs", key)
    return dict(id=key, name=row["name"], **json.loads(row["data"]))


@app.get("/api/runs/{key}/word")
def word(key: int, style: Annotated[TableStyle | None, Depends(table_options)] = None):
    run = result(key)
    if "cluster" in run:
        return Response(cluster_export(run, style)[1], media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        headers={"Content-Disposition": f"attachment; filename=cluster-{key}.docx"})
    doc = Document()
    doc.add_heading(run["project"], 0)
    doc.add_paragraph(f"{run['name']}   /   {run['count']} 份答卷   /   {run['date']}")
    for r in run["results"]:
        doc.add_heading(r["method_name"], 1)
        doc.add_paragraph(r["error_message"] or r["interpretation"])
        for warning in r["warnings"]:
            doc.add_paragraph(str(warning))
        for t in r["tables"]:
            raw = t["data"]
            rows = [{"指标": k, "值": v} for k, v in raw.items()] if isinstance(raw, dict) else raw
            if not rows:
                continue
            rows = [v if isinstance(v, dict) else {"值": v} for v in rows]
            df = pd.DataFrame(rows, dtype=object)
            df = df.where(df.notna(), "")
            for i in range(0, len(df.columns), 6):
                part = df.iloc[:, i:i+6]
                if i:
                    part = pd.concat([df.iloc[:, :1], part], axis=1)
                doc.add_heading(t["title"], 2)
                if style:
                    populate(doc.add_table(rows=0, cols=len(part.columns)), part.columns, part.values, style)
                    continue
                table = doc.add_table(rows=0, cols=len(part.columns), style="Light Shading Accent 1")
                for values in [part.columns, *part.values]:
                    for cell, value in zip(table.add_row().cells, values):
                        cell.text = str(value)
    stream = io.BytesIO()
    doc.save(stream)
    return Response(stream.getvalue(), media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": f"attachment; filename=survey-{key}.docx"})


if (ROOT / "web/dist").exists():
    app.mount("/", StaticFiles(directory=ROOT / "web/dist", html=True))
