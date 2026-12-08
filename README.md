# Automated Cohort Evaluation / AutoResearch

面向暴露组学研究的单队列自动化评价。当前版本 **V0.1-bootstrap**，是 V1.0 的第一步，并非完整 Agent。

## 第一阶段：固定输入输出契约

输入：队列名称、指标 ID 和指标问题、可访问的本地资料路径。
输出：结构化 JSON（资料访问记录、SHA-256、逐项提取值、评价状态和证据槽位）。

当前程序只验证输入、登记本地资料和生成待评价报告，不执行 LLM 提取、网页检索、MS 解析或科学质量判断。未知/待评价绝不能冒充不满足。

## Windows Quick Start

需要 Python 3.11 或兼容版本和 Git。无需第三方依赖或 API key。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe main.py --config examples/task.json --out outputs/demo.json
```

示例仅使用虚构队列和虚构文本。真实任务配置放入 inputs/，真实资料放入 data/，可相对于配置文件填写路径。输出和人工基准分别放入 outputs/ 和 benchmark/。

## Roadmap

1. V0.1-bootstrap：输入输出契约和资料登记（当前）。
2. V0.1：读取评价指标 Excel、PDF/文本，LLM 结构化提取并核验原文证据。
3. V0.2：自动检索文献和数据仓库。
4. V0.3：mzML 数据解析及范围记录。
5. V0.4：确定性规则与语义评价，区分数据特征和质量。
6. V1.0：单队列闭环、人工基准对照、运行成本及报告。

## Privacy

本仓库为公开仓库。只提交代码、公开文档和合成测试数据；不提交 API 密钥、真实队列资料、原始质谱文件或人工基准。gitignore 不是完整的隐私控制，提交前务必检查 git status 和 git diff --cached。未经授权不要将内部资料发送至外部模型服务。

## V0.1-local-extraction: local LLM proof of concept

Install the tested dependencies inside the project virtual environment:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Run Ollama locally with the installed model `qwen3.5:9b` (default endpoint http://127.0.0.1:11434). No cloud model or key is needed.

```powershell
.\.venv\Scripts\python.exe research.py --framework inputs/framework.xlsx --document inputs/methods.pdf --cohort "Example" --ids A1 --rules inputs/rules.json --out outputs/run01.json
```

The workbook must have a Sheet2 with indicator ID, dimension and name in columns A-C; numbered rows are read, unnumbered notes are logged. The optional rules JSON maps indicator IDs to explicit extraction instructions (e.g. {"A1":"Extract only explicitly stated facts about the study question."}). Use a new output name each time. This command also writes an .xlsx evidence report.

Current scope: up to 8 selected indicators and a text-based PDF/TXT excerpt of at most 10,000 characters, one local model request per run. The program validates indicator IDs and checks that evidence quotes occur verbatim on the referenced page; it distinguishes unknown, invalid/missing and reported evidence. Quote matching is not a semantic entailment test. All quality assessments remain not_evaluated. No OCR, automatic web search, mass spectrometry raw-file parsing, final quality scoring or external cohort benchmark yet. Real research inputs, rules and generated reports remain untracked. Model tests require a running local Ollama; unit tests do not.

## Online Metabolomics Workbench screening

Run without local papers, raw files or a model API key:

```powershell
.\.venv\Scripts\python.exe online_workbench.py --studies ST002773 ST001430 ST002351 --out outputs/workbench_run.json
```

The program queries public summary, analysis, source REST endpoints and the study metadata HTML page in memory. It writes a JSON assessment only. It does not download raw spectra or abundance matrices. Study ID identifies a deposited study, not necessarily the entire parent cohort. The repository sample count is distinct from the number of participants.

The preliminary equal-weight rubric uses three eligibility gates (human, blood, LC-MS) and nine checks (C1, C2, C5, D1, D2, D3, D6, E4, F1). Each scored check has 0/1/2 points; unknown is null, not 0. Report both coverage and the possible score interval under unknown checks; do not rank solely by lower bound. D3 remains unknown because this implementation does not measure QC precision. E4 checks suitability for absolute-concentration mapping, not scientific validity of relative-intensity studies. F1 gives only partial credit for a repository listing, not verified access or permission. C5 gives only partial credit for reported fragmentation/MS/MS evidence, never proof of actual scans. The provisional screening rubric has not been scientifically calibrated; it is not a validated quality score. Keyword rules are intentionally conservative and still require review. No LLM is necessary for the first online screening; the previous local Qwen extraction module remains separate.

## V1 online pipeline

See [the V1 online prototype instructions](docs/v1_online.md).

## Local dashboard

Double-click start_dashboard.bat or see [dashboard instructions](docs/dashboard.md).

## V1.1 accuracy optimization

See [V1.1 accuracy and online matrix audit](docs/v11_accuracy.md).

## V1.2 availability-first screening

The local dashboard now defaults to [dataset screening](docs/screening.md); detailed evaluation remains available.

## V2 cross-repository discovery preview

Launch start_v2.bat (port 8766). See [V2 discovery, evaluation and report](docs/v2_discovery.md). V1 is preserved at release v1.0.0.

## V2.1 dimension-specific evaluation

See [V2.1 dimension methodology and validation](docs/v21_dimensions.md).

## V2.2 scoped evidence and simplified reports

See [V2.2 methodology and validation](docs/v22_evidence.md).

## V1.3 / V2.3 binary presence screening

See [binary indicator presence method](docs/presence_screening.md).

## V1.4 accession-linked literature screening

See [V1.4 method and ST002151 case](docs/v14_presence.md).

## V1.5 basic information presence

See [V1.5 screening policy](docs/v15_basic_presence.md).

## V1.6.0 LC-MS entry requirement

See [V1.6.0 screening policy](docs/v160_lcms.md).
