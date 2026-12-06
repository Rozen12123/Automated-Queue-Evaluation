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
