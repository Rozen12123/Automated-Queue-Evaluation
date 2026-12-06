# V0.2-batch-extraction: longer-document validation

The original research.py demo remains unchanged. batch_research.py adds page-aware
overlapping chunks, indicator batches, bounded model calls and candidate evidence
aggregation across PDFs and UTF-8 text files. It does not search the web or assess
quality. Qwen runs via the existing local Ollama endpoint. Use authorized input.

## Windows

After pulling main, install requirements and run offline unit tests:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Place the original framework and a private JSON rule mapping in inputs/. For each
selected ID the mapping must include a nonempty extraction instruction. Use a
new output name. Example (replace file names and cohort name with real inputs):

```powershell
.\.venv\Scripts\python.exe batch_research.py --framework inputs/framework.xlsx --rules inputs/rules.json --document inputs/paper.pdf inputs/supplement.pdf --cohort "Known cohort" --ids B1 C1 C5 D3 E4 F1 --batch-size 4 --max-calls 80 --out outputs/real_validation.json
```

Use --ids all to select the entire framework. The program refuses to start model
calls if the number of planned calls exceeds the budget. Blank pages or failed
calls are recorded as incomplete coverage; they cannot be treated as verified
absence. Distinct candidate values are preserved as needs_review rather than
silently selecting a winner. Consult JSON for candidate quotes, document hash,
page, character offsets, failures, and per-call timing. The Excel output is a
summary and needs manual review alongside JSON.

## Independent benchmark

Before running on a real paper, manually record facts and their exact page or
section for a fixed indicator set, without seeing model output. Record unknown
and non-applicable separately, then compare against the generated candidates.
Track correct facts, omissions, unsupported values, evidence entailment, source
coverage, call count and time. Do not count an incomplete run as a correct
unknown. Keep the benchmark outside model inputs and outside the public repo.
No raw MS data analysis, scientific thresholds, or cohort quality scores have
been validated in this release.
