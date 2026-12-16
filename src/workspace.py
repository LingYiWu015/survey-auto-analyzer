"""Interactive views for inspecting source data and model output."""

import pandas as pd
import streamlit as st


def show_distribution(survey):
    if not survey.questions:
        st.info("未识别到可分析的题目。")
        return
    name = st.selectbox("查看题目", [q.col_name for q in survey.questions])
    q = survey.get_question(name)
    values = survey.df[name].dropna()
    st.caption(f"有效 {len(values)} 份 · 缺失 {q.n_missing} 份 · {q.n_unique} 种取值")
    if values.empty:
        return
    if q.var_type == "text":
        st.dataframe(values.to_frame(), hide_index=True)
        return
    if q.var_type == "continuous" and q.n_unique > 15:
        numbers = pd.to_numeric(values, errors="coerce").dropna()
        if not numbers.empty:
            values = pd.cut(numbers, bins=10)
            st.caption("数值按等宽区间汇总，无法转换的文本不计入区间。")
    if q.var_type == "multi_choice":
        st.caption("按整组答案统计，显示选项组合。")
    counts = values.value_counts(sort=False)
    counts.index = counts.index.astype(str)
    if q.var_type != "continuous":
        counts = counts.sort_values(ascending=False)
    data = counts.rename_axis("答案").reset_index(name="份数")
    data["占比"] = data["份数"] / counts.sum()
    st.dataframe(data, hide_index=True, height=min(355, 36 * len(data) + 40),
                 column_config={"占比": st.column_config.ProgressColumn(
                     "占比", min_value=0, max_value=1, format="percent")})


def show_results(report):
    if not report.results:
        return
    st.subheader("分析结果")
    labels = {"success": "完成", "failed": "失败", "skipped": "跳过",
              "not_applicable": "不适用"}
    options = {r.method_id: r for r in report.results}
    selected = st.selectbox("查看方法", list(options),
                            format_func=lambda k: f"{options[k].method_name} · {labels.get(options[k].status, '未知')}")
    result = options[selected]
    if result.error_message:
        st.warning(result.error_message)
    for message in result.warnings:
        st.warning(message)
    if result.interpretation:
        st.markdown(result.interpretation)
    for i, table in enumerate(result.tables, 1):
        raw = table.get("data")
        if isinstance(raw, dict):
            raw = [{"指标": str(k), "值": str(v)} for k, v in raw.items()]
        frame = pd.DataFrame(raw)
        if frame.empty:
            continue
        with st.container(border=True):
            st.write(table.get("title", f"表 {i}"))
            st.dataframe(frame, hide_index=True)
            st.download_button("下载此表", frame.to_csv(index=False).encode("utf-8-sig"),
                               f"{selected}_{i}.csv", "text/csv", key=f"table_{selected}_{i}")
