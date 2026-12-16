"""Survey Auto Analyzer — 智能问卷分析系统

Streamlit Web Application.
Upload survey data → Auto-detect question types → AI-powered method recommendations
→ Execute analyses → Download HTML report.

Usage:
    streamlit run app.py
"""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

import streamlit as st
import pandas as pd
import json
import tempfile
from uuid import uuid4
from datetime import datetime
from src.parser.survey_parser import survey_from_frame
from src.parser.variable_classifier import _type_label
from src.utils.data_utils import get_numeric_columns
from typing import Dict, List, Optional

# Import project modules
from src.config import config
from src.parser.survey_parser import parse_survey, get_analysis_summary
from src.engine.rule_engine import get_analysis_plan, summarize_plan
from src.engine.rules import SurveyContext
from src.ranker.scorer import score_methods
from src.ranker.dependency import resolve_stages
from src.executor.runner import AnalysisRunner, ExecutionReport
from src.reporter.generator import generate_draft_report, generate_full_report

# ─── Method Registry ─────────────────────────────────────────────────

def _build_method_registry() -> Dict:
    """Build the method registry for the execution runner."""
    return {
        "reliability": "src.executor.methods.reliability",
        "descriptive": "src.executor.methods.descriptive",
        "ttest_anova": "src.executor.methods.ttest_anova",
        "correlation": "src.executor.methods.correlation",
        "regression": "src.executor.methods.regression",
        "factor_analysis": "src.executor.methods.factor_analysis",
        "clustering": "src.executor.methods.clustering",
        "correspondence": "src.executor.methods.correspondence",
        "chi_square": "src.executor.methods.chi_square",
        "runs_test": "src.executor.methods.runs_test",
        "nps": "src.executor.methods.nps",
        "sentiment": "src.executor.methods.sentiment",
        "lda_topic": "src.executor.methods.lda_topic",
        "tfidf": "src.executor.methods.tfidf",
        "so_pmi": "src.executor.methods.so_pmi",
        "sdgs": "src.executor.methods.sdgs",
        "fuzzy_eval": "src.executor.methods.fuzzy_eval",
        "ccsi_acsi": "src.executor.methods.ccsi_acsi",
        "fsqca": "src.executor.methods.fsqca",
    }


# ─── Page Config ─────────────────────────────────────────────────────

st.set_page_config(
    page_title="Survey Auto Analyzer",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── CSS ─────────────────────────────────────────────────────────────

st.markdown("""
<style>
    .main-header { font-size: 2rem; font-weight: 700; color: #1a73e8; margin-bottom: 0; }
    .sub-header { color: #666; font-size: 0.9rem; margin-top: 0; }
    .method-card { background: #f8f9fa; border-radius: 8px; padding: 12px 16px; margin: 6px 0; border-left: 4px solid #1a73e8; }
    .method-card.foundational { border-left-color: #34a853; }
    .method-card.high { border-left-color: #1a73e8; }
    .method-card.medium { border-left-color: #fbbc04; }
    .method-card.low { border-left-color: #ea4335; }
    .score-badge { display: inline-block; padding: 4px 10px; border-radius: 12px; color: white; font-weight: 600; font-size: 0.85rem; }
    .success-box { background: #e8f5e9; border-radius: 8px; padding: 16px; }
    .error-box { background: #ffebee; border-radius: 8px; padding: 16px; }
</style>
""", unsafe_allow_html=True)

# ─── Session State Init ──────────────────────────────────────────────

_defaults = {
    "survey_def": None,
    "recommendations": None,
    "scored_methods": None,
    "llm_result": None,
    "execution_report": None,
    "selected_methods": [],
    "report_html": None,
}
for k, v in _defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v


def reset_analysis(survey=None):
    st.session_state.update(_defaults)
    st.session_state.survey_def = survey
    st.session_state.pop("_method_multiselect", None)
    if survey is None:
        st.session_state.corrections = {}
    st.session_state.revision = st.session_state.get("revision", 0) + 1


def apply_changes(frame, corrections):
    old = st.session_state.survey_def
    updated = survey_from_frame(frame, old.platform, old.filepath, corrections)
    st.session_state.corrections = corrections
    reset_analysis(updated)
    st.rerun()


def save_report(html, kind):
    st.session_state.report_html = html
    st.session_state.history[uuid4().hex] = {
        "name": Path(st.session_state.survey_def.filepath).stem,
        "details": f"{kind} · {datetime.now():%m-%d %H:%M}",
        "html": html,
    }
    st.rerun()


# Sidebar

with st.sidebar:
    st.markdown("## ⚙️ 配置")

    # DeepSeek API Key
    api_key = st.text_input(
        "DeepSeek API Key",
        value=config.deepseek_api_key or "",
        type="password",
        help="从 https://platform.deepseek.com 获取",
    )
    if api_key:
        config.deepseek_api_key = api_key

    st.divider()

    # Output depth
    output_depth = st.radio(
        "📝 输出深度",
        options=["草稿（推荐+假设）", "成品（完整分析报告）"],
        index=0,
        help="草稿：仅方法推荐和AI假设 | 成品：执行所有分析并生成完整报告",
    )
    is_full_mode = "成品" in output_depth

    st.divider()

    # LLM toggle
    use_llm = st.checkbox(
        "🤖 启用 DeepSeek AI 语义分析",
        value=True,
        help="使用AI理解题目含义并生成研究假设",
    )

    st.divider()
    st.markdown("*Survey Auto Analyzer v1.0*")
    st.markdown("[📖 方法手册](../surveys_project/)")

    # ── History ──
    history = st.session_state.setdefault("history", {})
    if history:
        st.markdown("#### 本次会话的报告")
        for uid, item in reversed(history.items()):
            with st.expander(item["name"]):
                st.caption(item["details"])
                name = st.text_input("报告名称", item["name"], key=f"name_{uid}")
                if st.button("重命名", key=f"rename_{uid}", disabled=not name.strip()):
                    item["name"] = name.strip()
                    st.rerun()
                st.download_button("下载", item["html"], item["name"] + ".html",
                                   "text/html", key=f"download_{uid}")
                if st.button("删除", key=f"delete_{uid}"):
                    if st.session_state.report_html is item["html"]:
                        st.session_state.report_html = None
                    del history[uid]
                    st.rerun()


# ─── Main Content ────────────────────────────────────────────────────

st.markdown('<p class="main-header">📊 Survey Auto Analyzer</p>', unsafe_allow_html=True)
st.markdown('<p class="sub-header">上传问卷数据 → 智能匹配分析方法 → 自动生成报告</p>', unsafe_allow_html=True)

# Step indicator
step = 1
if st.session_state.survey_def is not None:
    step = 2
if st.session_state.scored_methods is not None:
    step = 3
if st.session_state.execution_report is not None:
    step = 4

steps_text = ["📥 上传数据", "🧠 智能分析", "⚙️ 执行分析", "📄 生成报告"]
step_indicators = "  →  ".join(
    f"**{s}**" if i + 1 == step else s
    for i, s in enumerate(steps_text)
)
st.caption(step_indicators)
st.divider()

# ─── Step 1: Upload ──────────────────────────────────────────────────

st.markdown("### 📥 第一步：上传问卷数据")

def clear_upload():
    reset_analysis()
    st.session_state.upload_index = st.session_state.get("upload_index", 0) + 1


uploaded_file = st.file_uploader(
    key=f"upload_{st.session_state.get('upload_index', 0)}",
    label="拖拽或选择问卷数据文件",
    type=["csv", "xlsx", "xls"],
    on_change=reset_analysis,
)

if uploaded_file or st.session_state.survey_def is not None:
    st.button('移除当前问卷', on_click=clear_upload)
    try:
        survey_def = st.session_state.survey_def
        if survey_def is None:
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / Path(uploaded_file.name).name
                path.write_bytes(uploaded_file.getvalue())
                survey_def = parse_survey(str(path))
                survey_def.filepath = uploaded_file.name
                st.session_state.survey_def = survey_def

        # ─── Show parsing results ──────────────────────────────────
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("📋 样本量", survey_def.sample_size)
        with col2:
            st.metric("❓ 题目数", survey_def.n_questions)
        with col3:
            st.metric("📂 来源平台", survey_def.platform.upper())

        st.markdown("#### 题目类型识别结果")
        summary_df = get_analysis_summary(survey_def)
        # Filter out metadata
        display_df = summary_df[summary_df["变量类型"] != "metadata"]
        st.dataframe(
            display_df[["题目", "题型", "唯一值数", "缺失率", "示例值"]],
            width='stretch',
            height=min(400, 35 * len(display_df) + 38),
        )

        revision = st.session_state.revision
        corrections = st.session_state.corrections.copy()
        with st.expander("修正题型"), st.form(f"types_{revision}"):
            options = ["single_choice", "multi_choice", "likert_scale", "continuous",
                       "text", "nps", "demographic", "unknown"]
            for q in survey_def.questions:
                choice = st.selectbox(q.col_name, options, index=options.index(q.var_type),
                                      format_func=_type_label, key=f"{revision}_{q.col_name}")
                if choice != q.var_type:
                    corrections[q.col_name] = choice
            if st.form_submit_button("保存题型"):
                apply_changes(survey_def.df, corrections)

        with st.expander("查看和编辑答卷"):
            st.caption("双击修改，底部新增，选中行后可删除。保存后需重新分析，原文件不变。")
            with st.form(f"rows_{revision}"):
                frame = st.data_editor(survey_def.df, num_rows="dynamic", hide_index=True,
                                       key=f"responses_{revision}")
                if st.form_submit_button("保存答卷"):
                    if frame.empty:
                        st.warning("请保留至少一份答卷。")
                    else:
                        apply_changes(frame.reset_index(drop=True), st.session_state.corrections)
            st.download_button("下载当前数据", survey_def.df.to_csv(index=False).encode("utf-8-sig"),
                               "responses.csv", "text/csv")

    except Exception as e:
        st.error(f"❌ 文件解析失败: {e}")

# ─── Step 2: Analyze ─────────────────────────────────────────────────

if st.session_state.survey_def is not None:
    st.divider()
    st.markdown("### 🧠 第二步：智能分析")

    # ── Button: trigger analysis computation (only runs once per click) ──
    if st.button("🚀 开始智能分析", type="primary", width="stretch"):
        reset_analysis(st.session_state.survey_def)
        survey_def = st.session_state.survey_def
        llm_suggestions = None

        with st.spinner("🔧 规则引擎匹配分析方法..."):
            # LLM analysis (if enabled)
            if use_llm and config.deepseek_api_key:
                with st.spinner("🤖 DeepSeek AI 正在理解题目语义..."):
                    try:
                        from src.llm.deepseek_client import get_client

                        questions_for_llm = []
                        for q in survey_def.questions:
                            questions_for_llm.append({
                                "col_name": q.col_name,
                                "var_type": q.var_type,
                                "label": q.label,
                                "options": q.options[:10],
                            })

                        client = get_client()
                        llm_result = client.analyze_survey_semantics(questions_for_llm)
                        st.session_state.llm_result = llm_result

                        if llm_result:
                            llm_suggestions = llm_result.get("method_suggestions", [])
                            st.success(f"✅ AI 分析了 {len(llm_result.get('questions', []))} 道题目，生成了 {len(llm_result.get('hypotheses', []))} 个研究假设")
                    except Exception as e:
                        st.warning(f"⚠️ DeepSeek API 调用失败: {e}")

            # Get recommendations and score
            recommendations = get_analysis_plan(survey_def, llm_suggestions)
            st.session_state.recommendations = recommendations

            ctx = SurveyContext(survey_def)
            scored = score_methods(recommendations, ctx, llm_suggestions)
            st.session_state.scored_methods = scored

            # Initialize selected methods (only on first analysis)
            st.session_state.selected_methods = [
                rec.method_id for rec in scored if rec.total_score >= 50
            ]

    # ── Display: show results if analysis has been done (persists across reruns) ──
    if st.session_state.scored_methods is not None:
        survey_def = st.session_state.survey_def
        scored = st.session_state.scored_methods

        # ── Method recommendations as interactive table ──
        st.markdown("#### 🎯 推荐分析方法（按优先级排序）")

        # Build DataFrame for display
        method_rows = []
        for rec in scored:
            prereq_names = []
            for p in rec.prerequisites:
                info = None
                from src.engine.rules import get_method_info
                info = get_method_info(p)
                prereq_names.append(info.name if info else p)

            method_rows.append({
                "优先级": f"⭐{rec.total_score:.0f}" if rec.total_score >= 80 else (
                    f"📊{rec.total_score:.0f}" if rec.total_score >= 50 else f"🔍{rec.total_score:.0f}"
                ),
                "方法": rec.name,
                "类别": rec.category,
                "说明": rec.description,
                "数据适配": f"{rec.score_data_fit:.0f}/40",
                "语义相关": f"{rec.score_semantic:.0f}/30",
                "依赖": ", ".join(prereq_names) if prereq_names else "—",
            })

        method_df = pd.DataFrame(method_rows)
        st.dataframe(
            method_df,
            width='stretch',
            height=min(400, 35 * len(method_df) + 38),
            hide_index=True,
            column_config={
                "优先级": st.column_config.TextColumn("优先级", width="small"),
                "方法": st.column_config.TextColumn("方法", width="medium"),
                "类别": st.column_config.TextColumn("类别", width="small"),
                "说明": st.column_config.TextColumn("说明", width="large"),
                "数据适配": st.column_config.TextColumn("数据适配", width="small"),
                "语义相关": st.column_config.TextColumn("语义相关", width="small"),
                "依赖": st.column_config.TextColumn("前置依赖", width="medium"),
            },
        )

        # ── Dependency visualization ──
        from src.ranker.dependency import resolve_stages, validate_plan
        all_method_ids = [s.method_id for s in scored]
        stages = resolve_stages(all_method_ids)
        plan_warnings = validate_plan(all_method_ids)

        with st.expander("📊 方法依赖关系与执行顺序"):
            if plan_warnings:
                for w in plan_warnings:
                    st.warning(w)
            for stage in stages:
                method_names = []
                for mid in stage.methods:
                    info = None
                    from src.engine.rules import get_method_info
                    info = get_method_info(mid)
                    method_names.append(info.name if info else mid)
                arrow = "→" if stage.stage_id > 1 else ""
                st.markdown(f"**阶段 {stage.stage_id}:** {arrow} {' | '.join(method_names)}")
            st.caption("同阶段方法可并行执行；箭头表示依赖顺序")

        # ── Method selection (persistent via session_state) ──
        st.markdown("#### ✅ 选择要执行的分析方法")
        method_options = {rec.method_id: f"{rec.name} ({rec.total_score:.0f}分)" for rec in scored}

        # Use session_state to persist selections across reruns
        selected = st.multiselect(
            "勾选要运行的方法（可多选）",
            options=list(method_options.keys()),
            default=st.session_state.get("selected_methods", []),
            format_func=lambda x: method_options.get(x, x),
            key="_method_multiselect",
        )
        st.session_state.selected_methods = selected
        target = None
        if is_full_mode and "regression" in selected:
            columns = get_numeric_columns(survey_def)
            target = st.selectbox("回归因变量", [None, *columns],
                                  format_func=lambda col: col or "自动选择")
        settings = (is_full_mode, tuple(selected), target)
        if settings != st.session_state.get("settings"):
            st.session_state.settings = settings
            st.session_state.execution_report = None
            st.session_state.report_html = None

        # ── LLM hypotheses ──
        if st.session_state.llm_result:
            with st.expander("💡 查看 AI 生成的研究假设"):
                hypotheses = st.session_state.llm_result.get("hypotheses", [])
                if hypotheses:
                    for i, h in enumerate(hypotheses, 1):
                        conf = h.get("confidence", 0.5)
                        st.markdown(f"""
                        **假设{i}:** {h.get('text', '')}
                        *推荐方法: {h.get('recommended_method', '')} | 置信度: {conf:.0%}*
                        """)
                else:
                    st.info("AI 未生成研究假设")

        # ── Step 3: Execute (full mode) ──
        if is_full_mode and selected:
            st.divider()
            st.markdown("### ⚙️ 第三步：执行分析")

            if st.button("▶️ 开始执行分析", type="primary", width='stretch'):
                st.session_state.report_html = None
                registry = _build_method_registry()
                runner = AnalysisRunner(registry)

                # Progress tracking with per-method status
                progress_bar = st.progress(0)
                status_text = st.empty()
                method_status_container = st.empty()

                def progress_callback(status, method_id, current, total):
                    progress_bar.progress(current / max(total, 1))
                    from src.engine.rules import get_method_info
                    info = get_method_info(method_id)
                    name = info.name if info else method_id
                    status_text.text(f"⏳ 执行中: {name} ({current}/{total})")

                with st.spinner("正在执行分析..."):
                    report = runner.run(
                        survey_def,
                        method_ids=selected,
                        progress_callback=progress_callback,
                        target=target,
                    )
                    st.session_state.execution_report = report

                progress_bar.progress(1.0)
                status_text.text("✅ 分析完成！")

            # ── Show execution results (persists across reruns) ──
            if st.session_state.execution_report is not None:
                report = st.session_state.execution_report

                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("✅ 成功", report.n_success)
                with col2:
                    st.metric("❌ 失败", report.n_failed)
                with col3:
                    st.metric("⏱️ 总耗时", f"{report.total_duration:.1f}s")

                with st.expander("📋 查看执行详情"):
                    for result in report.results:
                        icon = {"success": "✅", "failed": "❌", "skipped": "⏭️", "not_applicable": "⊘"}.get(result.status, "❓")
                        if result.status == "success":
                            st.success(f"{icon} {result.method_name} ({result.duration_seconds:.1f}s)")
                        else:
                            st.error(f"{icon} {result.method_name}: {result.error_message}")

                # ── Report generation ──
                st.divider()
                st.markdown("### 📄 第四步：生成报告")

                if st.button("📥 生成完整报告", type="primary", width='stretch'):
                    with st.spinner("正在生成报告..."):
                        html = generate_full_report(
                            survey_def,
                            report,
                            st.session_state.recommendations,
                            {},
                        )
                        save_report(html, f"完整报告 · {report.n_success}/{len(report.results)} 项成功")
                if st.session_state.report_html:
                    st.download_button(
                        label="⬇️ 下载 HTML 报告",
                        data=st.session_state.report_html,
                        file_name=f"survey_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html",
                        mime="text/html",
                        width='stretch',
                    )
                    with st.expander("👁️ 报告预览"):
                        import urllib.parse
                        encoded = urllib.parse.quote(st.session_state.report_html.encode("utf-8"))
                        data_uri = f"data:text/html;charset=utf-8,{encoded}"
                        st.iframe(src=data_uri, height=600, width='stretch')
        if not is_full_mode:
            st.divider()
            st.markdown("### 📄 生成草稿报告")

            if st.button("📝 生成草稿报告", type="primary", width='stretch'):
                hypotheses = None
                if st.session_state.llm_result:
                    hypotheses = st.session_state.llm_result.get("hypotheses", [])

                with st.spinner("正在生成草稿报告..."):
                    html = generate_draft_report(
                        survey_def,
                        st.session_state.recommendations,
                        hypotheses,
                    )
                    save_report(html, "草稿")

            if st.session_state.report_html:
                st.download_button(
                    label="⬇️ 下载草稿报告",
                    data=st.session_state.report_html,
                    file_name=f"survey_draft_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html",
                    mime="text/html",
                    width='stretch',
                )
                with st.expander("👁️ 预览草稿报告"):
                    import urllib.parse
                    encoded = urllib.parse.quote(st.session_state.report_html.encode("utf-8"))
                    data_uri = f"data:text/html;charset=utf-8,{encoded}"
                    st.iframe(src=data_uri, height=600, width='stretch')

# ─── Footer ──────────────────────────────────────────────────────────

st.divider()
st.markdown(
    "<p style='text-align:center; color:#999; font-size:0.8rem;'>"
    "Survey Auto Analyzer v1.0 | Powered by Python + Streamlit + DeepSeek AI | "
    "仅本地运行，数据不会上传到任何服务器"
    "</p>",
    unsafe_allow_html=True,
)
