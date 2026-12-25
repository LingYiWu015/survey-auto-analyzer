## 本机版问卷研究室

在仓库根目录使用 Python 3.11+ 和 Node.js 22.12+。建议单独创建虚拟环境。

```sh
python -m pip install -r requirements-web.txt
npm --prefix web ci
npm --prefix web run build
python -m uvicorn src.api:app --host 127.0.0.1 --port 8764
```

打开 http://127.0.0.1:8764 。可以先体验示例，再导入自己的 CSV 或 Excel。数据概览支持修改题型，答卷明细支持增删、编辑、搜索及 CSV 导出。保存修改后重新运行分析会生成新报告。历史报告记录运行时的结果和样本量，不保留每版原始数据。删除项目会同时删除其报告。

### 功能导览

首页提供 7 个分类、35 个分析入口。可按中英文名称搜索，按星标收藏，或从最近使用进入。选中方法后可以导入问卷、使用示例或在当前项目中设置变量。模型分析页可按推荐筛选，也支持多选批量执行。不同方法有不同输入要求，例如 Welch 检验需要一个数值变量和一个二分类变量。

外观菜单提供海松、靛蓝、陶土、夜航四套主题，可调整字号、圆角和紧凑布局。偏好、收藏和最近使用保存在当前浏览器，项目与报告保存在本机数据库。主题仅影响网页。

新增方法时在 src/tools_catalog.py 中注册分类和参数。满意度 SEM 是单因子测量模型，fsQCA 是简化分析。探索性因子分析采用标准化数据和 scikit-learn 极大似然估计、Varimax 旋转。LDA 使用 jieba 分词及 scikit-learn。

### K-means 聚类专题

在「模型分析」展开「选择题项与维度」，为每个维度添加同向数值题或量表题。反向题请在导入前完成反向计分。题组按均值合成，任一入选题缺失的记录不参与聚类。请选择数据来源。示例按钮仅用于检查流程。

可指定 K 或按平均轮廓系数从 2 至 8 类中选择，候选上限随有效数据量调整。BIC 来自独立拟合的球形高斯混合模型，不能替代 K-means 的轮廓系数。组间 F 值用于描述，不作独立显著性检验。

运行后从历史报告切换查看九张统计图。完整资料包含 PNG、可编辑 Word、结果与配置 JSON、类别比较、分组明细、方差分解、主成分及中心 CSV。明细中的行号对应运行时数据顺序，从 1 开始，不包括表头。分享前请留意资料包内含逐条分组和投影坐标。上传同题名新文件后，用「复用配置」选择旧包中的 JSON，核对题组和来源后重新运行。Linux 需要安装中文字体，例如 Noto Sans CJK。

项目默认保存在用户目录的 `.survey-workspace.sqlite3`，可用环境变量 `SURVEY_DB` 指定路径。此版本供单人本机使用，无账号隔离，不要直接开放公网。文本方法依赖另见 requirements.txt。旧版 Streamlit 入口保留。

安装 Chrome 后可在仓库根目录运行 `python -m tests.browser_check` 或设置 PYTHONPATH 为仓库根目录后运行 `python tests/browser_check.py`。测试使用临时数据库，需要端口 8764 空闲。

---

# Survey Auto Analyzer — 智能问卷分析系统

上传问卷数据 → 自动识别题型 → AI 匹配分析方法 → 自动生成报告

## 安装

### 从 GitHub 安装（推荐）

```bash
# 基础安装（核心统计方法，~50MB）
pip install git+https://github.com/LingYiWu015/survey-auto-analyzer.git

# 含文本分析支持（jieba, snownlp, gensim）
pip install "survey-auto-analyzer[nlp] @ git+https://github.com/LingYiWu015/survey-auto-analyzer.git"

# 含结构方程模型支持（semopy, prince）
pip install "survey-auto-analyzer[sem] @ git+https://github.com/LingYiWu015/survey-auto-analyzer.git"

# 含可视化增强（plotly, seaborn, wordcloud）
pip install "survey-auto-analyzer[viz] @ git+https://github.com/LingYiWu015/survey-auto-analyzer.git"

# 全量安装（包含所有可选依赖）
pip install "survey-auto-analyzer[all] @ git+https://github.com/LingYiWu015/survey-auto-analyzer.git"
```

### 本地开发安装

```bash
git clone https://github.com/LingYiWu015/survey-auto-analyzer.git
cd survey-auto-analyzer
pip install -e ".[all]"
```

## 快速开始

### Web 界面

```bash
streamlit run app.py
```

或安装后：
```bash
survey-auto --help
```

### 命令行

```bash
# 草稿模式：仅方法推荐 + AI 假设
survey-auto analyze survey_data.xlsx --draft

# 完整分析
survey-auto analyze survey_data.xlsx -o report.html

# 指定运行哪些方法
survey-auto analyze survey_data.csv --methods reliability,descriptive,nps

# 带 AI 语义分析
survey-auto analyze survey_data.xlsx --api-key sk-your-deepseek-key

# 列出所有可用方法
survey-auto --list-methods
```

## 支持的问卷平台

- 问卷星 (wjx.cn)
- 腾讯问卷 (wj.qq.com)
- Google Forms
- 通用 CSV / Excel

## 分析方法

### 定量分析
- 信效度检验（Cronbach's α + KMO + Bartlett）
- 描述统计与列联表
- T检验与方差分析（ANOVA + 事后比较）
- 相关分析（Pearson / Spearman）
- 回归分析（线性 / Logistic / Lasso）
- 因子分析（主成分法 + Varimax 旋转）
- 聚类分析（K-Means + 肘部法）
- 卡方检验（独立性检验 + Cramer's V）
- 对应分析（CA / MCA 感知图）
- 游程检验（随机性检验）
- NPS 净推荐值

### 文本分析
- 情感分析（SnowNLP）
- LDA 主题模型
- TF-IDF 关键词提取
- SO-PMI 情感词典构建
- SDGs 目标映射

### 综合评价
- 模糊综合评判
- CCSI / ACSI 满意度指数（SEM）
- fsQCA 定性比较分析

## 配置

通过环境变量或 `~/.streamlit/secrets.toml` 配置 DeepSeek API Key：

```toml
[deepseek]
api_key = "sk-your-api-key"
```

## 开发

```bash
git clone <repo>
pip install -e ".[all]"
streamlit run app.py
```

## License

MIT

## 分析表格

在「历史报告」的「表格样式」中选择内置预设或展开「自定义表格」。调整会立即应用于预览、Word 和聚类包中的 Word 表格。当前设置和命名预设保存在当前浏览器的本站存储中，跨报告共用。可另存、更新、重命名、删除或重置。复制表格使用浏览器剪贴板，需 HTTPS 或 localhost。CSV 保留原数据。小数位只调整非整数，百分比精度适用于百分数文本。已汇总的结果不能恢复计算时舍去的精度。
